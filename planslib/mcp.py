"""The read-only MCP server of the PLANS library: stdio, JSON-RPC 2.0, one JSON object per line.

    python3 -m planslib.mcp [--data DIR]

stdout holds protocol only; everything else goes to stderr. No input makes it crash; it exits 0 when stdin closes.
"""

import argparse
import json
import os
import sys
import time
import traceback
from collections import deque

from . import __version__, context, contract, describe, plan, serve, snapshot, text as text_mod
from .canon import dumps
from .model import TOKEN

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "examples")

MESSAGE_CAP = 1_000_000
TEXT_CAP = 60_000
ERROR_CAP = 600
RATE_CALLS = 600      # design 13.5: tool calls in any one minute; the next is refused as rate-limited until the minute has passed
RATE_SECONDS = 60

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
NO_METHOD = -32601
INVALID_PARAMS = -32602
INTERNAL = -32603

SERVER = {"name": "plans", "version": __version__}
PROTOCOL = "2025-11-25"


def log(text):
    print(f"plans-mcp: {text}", file=sys.stderr, flush=True)


def clean(text, cap):
    """Text as it may be sent: printable, no control characters, no longer than cap."""
    said = "".join(c if c.isprintable() and c not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069" else " " for c in text[:cap + 1])
    if len(text) <= cap:
        return said
    return said[:cap]


def _one_line(text):
    """Collapse text to a single line, replacing newlines and other control chars with spaces."""
    return "".join(c if c.isprintable() and c not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069" else " " for c in text)


class ToolError(Exception):
    def __init__(self, code, message, nearest=()):
        super().__init__(message)
        self.code = code
        self.nearest = list(nearest)


class ProtocolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _tool(name, description, properties, required=None):
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return {
        "name": name,
        "description": description,
        "inputSchema": schema,
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    }


AS_OF = {"type": "string", "description": "YYYY-MM-DD: overdue is checked against it"}
TOOL_LIST = [
    _tool(
        "plans_describe",
        "What this library emits: its schemas, tools, status words and sections, as library-describe/1.",
        {},
    ),
    _tool(
        "plans_find",
        "Records matching a free-text query, ranked by keyword match.",
        {
            "query": {"type": "string", "description": "words to look for", "maxLength": 200},
            "limit": {"type": "integer", "description": "at most this many results", "minimum": 1, "maximum": 200},
        },
        required=["query"],
    ),
    _tool(
        "plans_gaps",
        "Every gap: items with no owner, due date, objective or ranking input, collection items with no source, collector or "
        "date, waits_for naming a missing item, overdue items, objectives and questions of a supplied snapshot with no work.",
        {"as_of": AS_OF},
    ),
    _tool(
        "plans_get",
        "One record by ID, or one section of it.",
        {
            "id": {"type": "string", "description": "a record ID, for example PLN-0001"},
            "section": {"type": "string", "description": "one section of the record"},
            "as_of": AS_OF,
        },
        required=["id"],
    ),
    _tool(
        "plans_list",
        "Records matching every filter given.",
        {
            "kind": {"type": "string", "description": "filter by kind: item, criteria, outcome, decision, work, collection"},
            "state": {"type": "string", "description": "filter by state"},
            "limit": {"type": "integer", "description": "at most this many results", "minimum": 1, "maximum": 200},
            "as_of": AS_OF,
        },
    ),
    _tool(
        "plans_plan",
        "The plan: the ranked list with each score and its arithmetic, the collection plan, the alignment map, the next steps, "
        "every gap and the plan's own hash, as plans-plan/1. Prints only; nothing is recorded or run.",
        {"as_of": AS_OF, "criteria": {"type": "string", "description": "a stored CRT-NNNN to rank with; else the shipped default",
                                      "maxLength": 100}},
    ),
]
TOOL_LIST.append(_tool(
    "plans_phase",
    "The phase document (contract 17): the documents handed in as objects (a GOALS document as its data, catalogue snapshots, records) "
    "turned into ONE course of action; the data of the document comes back. Read-only: it never runs a command and never asks PATH "
    "(an answer of PATH may be handed in as an object).",
    {"documents": {"type": "array", "items": {"type": "object"}, "maxItems": 100,
                   "description": "phase documents (their data), records and catalogue snapshots, as objects"},
     "case": {"type": "string", "maxLength": 100}, "made_at": {"type": "string", "description": "YYYY-MM-DDTHH:MM:SSZ"},
     "have": {"type": "array", "items": {"type": "string", "maxLength": 64}, "maxItems": 50, "description": "kinds of data on hand"},
     "criteria": {"type": "string", "maxLength": 100}},
))
TOOL_LIST.sort(key=lambda t: t["name"])
TOOL_NAMES = {t["name"] for t in TOOL_LIST}
TOOL_ARGS = {t["name"]: set(t["inputSchema"]["properties"]) for t in TOOL_LIST}


def _validate_string(arguments, name, required=False, max_len=200):
    value = arguments.get(name)
    if value is None:
        if required:
            raise ToolError("bad-input", f"{name} is required")
        return None
    if not isinstance(value, str):
        raise ToolError("bad-input", f"{name} must be a string")
    if not value:
        raise ToolError("bad-input", f"{name} must not be empty")
    if len(value) > max_len:
        raise ToolError("bad-input", f"{name} must be at most {max_len} characters")
    return value


def _validate_date(arguments):
    value = _validate_string(arguments, "as_of", max_len=10)
    if value is not None and not text_mod.is_date(value):
        raise ToolError("bad-input", "as_of must be a real calendar date written YYYY-MM-DD")
    return value


def _validate_limit(arguments):
    value = arguments.get("limit")
    if value is None:
        return None
    if type(value) is not int or not 1 <= value <= 200:
        raise ToolError("bad-input", "limit must be a whole number from 1 to 200")
    return value


def _check_unknown_args(name, arguments):
    unknown = set(arguments) - TOOL_ARGS[name]
    if unknown:
        raise ToolError("unknown-argument", f"unknown argument: {sorted(unknown)[0]}")


def _text_of(document):
    """The text form of an answer: the trust line first, then notes, then content."""
    if not document.get("ok", True):
        err = document.get("error", {})
        return clean(err.get("message", "error"), ERROR_CAP)
    data = document.get("data", {})
    head = document["trust"]["line"] if document.get("trust") else "status: none"
    out = [head]
    for note in document.get("notes", []):
        out.append(f"note: {note}")
    if "text" in data:
        out.append(data["text"])
    elif data.get("schema") == "plans-plan/1":
        out.append(plan.text_form(data))
    elif "items" in data:
        if document.get("command") == "gaps":
            for row in data["items"]:
                out.append(f"{row['id']}  {row['title']}: {'; '.join(row['gaps'])}")
        else:
            for row in data["items"]:
                out.append(f"{row['id']}  {row['kind']}  {row['state'] or row['standing']}  {row['status']}  {row['title']}")
        more = data.get("more", 0)
        out.append(f"total: {data['total']}" + (f", {more} more not shown" if more else ""))
    return "\n".join(clean(line, TEXT_CAP) for line in out)


class Server:
    def __init__(self, data_dir=None, clock=time.monotonic, rate=RATE_CALLS):
        # the one place a clock is read: the rate of calls (never a date a record or an answer holds)
        self.clock, self.rate, self._calls = clock, rate, deque()
        self.data_dir = data_dir
        # the private folder comes from the server's environment, never from a tool's argument (design 11.2)
        self.overlay = context.load(context.resolve(None, os.environ))
        self.private = data_dir is not None or self.overlay.used
        self._library_error = None

    def _get_library(self, as_of=None):
        if self._library_error is not None:
            raise self._library_error
        try:
            return serve.Library(self.data_dir or DATA, self.private, as_of)
        except Exception as e:
            self._library_error = e
            raise

    def answer(self, line):
        """The reply to one line, or None for what gets none."""
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError, UnicodeDecodeError):
            return _error(None, PARSE_ERROR, "the line is not valid JSON")
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(None, INVALID_REQUEST, "not a JSON-RPC 2.0 message")
        if "method" not in message:
            return None  # a response to something we did not ask
        number = message.get("id")
        method = message.get("method")
        if not isinstance(method, str):
            return _error(number, INVALID_REQUEST, "method must be a string")
        if "id" not in message:
            return None  # a notification is never answered
        try:
            params = message.get("params", {})
            if not isinstance(params, dict):
                raise ProtocolError(INVALID_PARAMS, "params must be an object")
            return {"jsonrpc": "2.0", "id": number, "result": self._dispatch(method, params)}
        except ProtocolError as e:
            return _error(number, e.code, str(e))
        except Exception:
            log(traceback.format_exc())
            return _error(number, INTERNAL, "internal error")

    def _dispatch(self, method, params):
        if method == "initialize":
            return self._initialize(params)
        if method == "tools/list":
            return {"tools": TOOL_LIST}
        if method == "tools/call":
            return self._call(params)
        raise ProtocolError(NO_METHOD, f"unknown method: {method}")

    def _initialize(self, params):
        return {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER,
        }

    def _call(self, params):
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or name not in TOOL_NAMES:
            raise ProtocolError(INVALID_PARAMS, f"unknown tool: {_one_line(str(name))}")
        if not isinstance(arguments, dict):
            raise ProtocolError(INVALID_PARAMS, "arguments must be an object")
        now = self.clock()
        while self._calls and now - self._calls[0] >= RATE_SECONDS:
            self._calls.popleft()
        if len(self._calls) >= self.rate:
            said = f"rate-limited: more than {self.rate} tool calls in a minute; try again later"
            return {"content": [{"type": "text", "text": said}], "isError": True,
                    "structuredContent": contract.failure(_command_for(name), "rate-limited", said, private=self.private)}
        self._calls.append(now)
        try:
            _check_unknown_args(name, arguments)
            structured = self._run_tool(name, arguments)
            text = clean(structured["headline"], TEXT_CAP) if name == "plans_phase" else _text_of(structured)
            is_error = not structured.get("ok", True)
            return {
                "content": [{"type": "text", "text": text}],
                "structuredContent": structured,
                "isError": is_error,
            }
        except ToolError as e:
            structured = contract.failure(
                _command_for(name), e.code, clean(str(e), ERROR_CAP), nearest=e.nearest, private=self.private
            )
            return {
                "content": [{"type": "text", "text": clean(str(e), ERROR_CAP)}],
                "structuredContent": structured,
                "isError": True,
            }
        except Exception as e:
            if self._library_error is not e:
                log(traceback.format_exc())
            if self._library_error is e:
                structured = contract.failure(
                    _command_for(name), "bad-input", clean(str(e), ERROR_CAP), private=self.private
                )
                return {
                    "content": [{"type": "text", "text": clean(str(e), ERROR_CAP)}],
                    "structuredContent": structured,
                    "isError": True,
                }
            structured = contract.failure(
                _command_for(name), "internal", "an internal fault", private=self.private
            )
            return {
                "content": [{"type": "text", "text": "an internal fault"}],
                "structuredContent": structured,
                "isError": True,
            }

    def _serve(self, lib, command, /, **arguments):
        """An answer of the library, with the snapshots and the notes of the private folder when the environment names one."""
        snaps = snapshot.load([])
        self.overlay.add_snapshots(snaps)
        document, _ = serve.run(lib, command, snaps=snaps, overlay=self.overlay, **arguments)
        return contract.add_notes(document, self.overlay.notes)

    def _phase(self, arguments):
        """The phase document of objects handed in. Nothing is run: no command is ever given, so PATH is never asked."""
        from . import phasecmd
        documents = arguments.get("documents", [])
        if not isinstance(documents, list) or not all(isinstance(d, dict) for d in documents) or len(documents) > phasecmd.MAX_OBJECTS:
            raise ToolError("bad-input", "documents is a list of objects, at most 100")
        case = _validate_string(arguments, "case", max_len=100)
        made_at = _validate_string(arguments, "made_at", max_len=30)
        if made_at is not None and not phasecmd.is_time(made_at):
            raise ToolError("bad-input", "made_at is a UTC time, YYYY-MM-DDTHH:MM:SSZ")
        have = arguments.get("have", [])
        if not isinstance(have, list) or not all(isinstance(t, str) for t in have) or len(have) > 50:
            raise ToolError("bad-input", "have is a list of kinds of data")
        data, _ = phasecmd.from_objects(documents, case=case, made_at=made_at, have=have,
                                        criteria=_validate_string(arguments, "criteria", max_len=100))
        return data

    def _run_tool(self, name, arguments):
        if name == "plans_describe":
            return describe.build()
        if name == "plans_phase":
            return self._phase(arguments)
        as_of = _validate_date(arguments) if "as_of" in TOOL_ARGS[name] else None
        library = self._get_library(as_of)
        if name == "plans_plan":
            criteria = _validate_string(arguments, "criteria", max_len=100)
            return self._serve(library, "plan", criteria=criteria)
        if name == "plans_get":
            ident = _validate_string(arguments, "id", required=True, max_len=100)
            section = _validate_string(arguments, "section")
            return self._serve(library, "get", id=ident, section=section)
        if name == "plans_list":
            kind = _validate_string(arguments, "kind")
            state = _validate_string(arguments, "state")
            limit = _validate_limit(arguments)
            return self._serve(library, "list", kind=kind, state=state, limit=limit)
        if name == "plans_find":
            query = _validate_string(arguments, "query", required=True, max_len=200)
            limit = _validate_limit(arguments)
            return self._serve(library, "list", query=query, limit=limit)
        if name == "plans_gaps":
            return self._serve(library, "gaps")
        raise ToolError("internal", "unknown tool")


def _command_for(name):
    mapping = {
        "plans_describe": "describe",
        "plans_get": "get",
        "plans_list": "list",
        "plans_find": "list",
        "plans_gaps": "gaps",
        "plans_plan": "plan",
        "plans_phase": "phase",
    }
    return mapping.get(name, "unknown")


def _error(number, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": number, "error": error}


def serve_loop(server, source, sink):
    """Answer each line of source on sink until source ends."""
    while True:
        line = source.readline(MESSAGE_CAP + 1)
        if not line:
            return
        if len(line) > MESSAGE_CAP:
            while not line.endswith(b"\n"):
                chunk = source.readline(1)
                if not chunk or chunk == b"\n":
                    break
            reply = _error(None, INVALID_REQUEST, f"the message is longer than {MESSAGE_CAP} bytes")
        elif not line.strip():
            continue
        else:
            reply = server.answer(line)
        if reply is not None:
            sink.write(json.dumps(reply, separators=(",", ":")).encode("ascii") + b"\n")
            sink.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="plans-mcp", description="The PLANS library as an MCP server over stdio.")
    parser.add_argument("--data", help="a data folder other than the package's")
    args = parser.parse_args(argv)
    sys.stdout.flush()
    sink = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
    server = Server(args.data)
    try:
        serve_loop(server, sys.stdin.buffer, sink)
        sink.close()
    except (BrokenPipeError, KeyboardInterrupt):
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
