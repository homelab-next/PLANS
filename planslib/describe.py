"""What PLANS emits, as library-describe/1: its schemas, commands, tools and words. It reads no data folder, so it is public and
the same wherever it is asked.

Only the commands that are built are listed: the contract test runs every example. `tools` lists the six tools of the
read-only MCP server.
"""

from . import __version__, contract
from .answer import SECTIONS
from .model import (CONTRACT, DECISION_WORDS, FLAGS, ITEM_KINDS, KIND_ORDER, LABELS, LIBRARIES, LIST_CAP, OUTCOME_WORDS,
                    ROWS_CAP, STANDINGS, STATES, TEXT_CAP, TOKEN)

STATUS = (
    ("skeleton", "none", "a record that holds none of its content: nothing beyond an ID and a date"),
    ("drafted", "draft", "a person or a model wrote content; nobody else has confirmed it"),
    ("reviewed", "checked", "a person other than the author confirmed it, in an authenticated record from the host"),
    ("tested", "proven", "run against the real thing and recorded in an authenticated record from the host"),
)

SCHEMAS = {
    contract.CATALOGUE: {"private": True, "hash": {"field": "content_sha256", "without": ["content_sha256", "taken"]}},
    contract.DESCRIBE: {"private": False, "hash": None},
    contract.ANSWER: {"private": False, "hash": None, "maps": ["trust.status", "data.items[].status"]},
    "plans-item/1": {"private": True, "form": "json", "hash": None},
    "plans-criteria/1": {"private": True, "form": "json", "hash": None},
    "plans-outcome/1": {"private": True, "form": "json", "hash": None},
    "plans-decision/1": {"private": True, "form": "json", "hash": None},
    "plans-limits/1": {"private": True, "form": "toml", "hash": None},
    "phase-document/1": {"private": True, "form": "markdown", "hash": {"field": "sha256", "without": ["sha256"]}},
    "plans-plan/1": {"private": True, "form": "json", "hash": None, "carried_in": "data of library-answer/1"},
}

COMMANDS = (
    {"name": "describe", "emits": contract.DESCRIBE, "arguments": [], "action_effect": "read-only",
     "example": ["describe", "--json"]},
    {"name": "catalogue", "emits": contract.CATALOGUE, "arguments": [], "action_effect": "read-only",
     "example": ["catalogue", "--json"]},
    {"name": "get", "emits": contract.ANSWER, "arguments": ["id", "section", "as-of", "catalogue"],
     "action_effect": "read-only", "example": ["get", "PLN-0001", "--as-of", "2026-06-01", "--json"],
     "unknown": ["get", "PLN-9999", "--json"]},
    {"name": "list", "emits": contract.ANSWER, "arguments": ["kind", "state", "query", "limit", "as-of", "catalogue"],
     "action_effect": "read-only", "example": ["list", "--state", "blocked", "--json"]},
    {"name": "gaps", "emits": contract.ANSWER, "arguments": ["limit", "as-of", "catalogue"], "action_effect": "read-only",
     "example": ["gaps", "--as-of", "2026-06-01", "--json"]},
    {"name": "plan", "emits": contract.ANSWER, "arguments": ["as-of", "criteria", "catalogue", "document"],
     "action_effect": "read-only", "example": ["plan", "--as-of", "2026-06-01", "--json"]},
    {"name": "phase", "emits": "phase-document/1",
     "arguments": ["inputs", "case", "made-at", "out", "context", "json", "catalogue", "have", "ask", "incorporate", "supersede", "criteria"], "action_effect": "read-only", "example": ["phase", "--json"]},
    {"name": "template", "emits": contract.ANSWER, "arguments": ["kind"], "action_effect": "read-only",
     "example": ["template", "item", "--json"]},
    {"name": "check", "emits": contract.ANSWER, "arguments": ["as-of", "catalogue"], "action_effect": "read-only",
     "example": ["check", "--as-of", "2026-06-01", "--json"]},
    {"name": "scenarios", "emits": contract.ANSWER, "arguments": [], "action_effect": "read-only",
     "example": ["scenarios", "--json"]},
    # without --data these write nothing: they say what they would do (the example reads the shipped examples)
    {"name": "add", "emits": contract.ANSWER, "arguments": ["kind", "files", "date", "catalogue"],
     "action_effect": "changes", "example": ["add", "item", "--date", "2026-01-02", "--json"]},
    # a decision is a claim written in a file: `approved-stated` / `rejected-stated`; no MCP tool writes one
    {"name": "approve", "emits": contract.ANSWER, "arguments": ["id", "by", "date", "as-of", "criteria", "catalogue"],
     "action_effect": "changes", "example": ["approve", "PLN-0002", "--by", "Reviewer Two", "--date", "2026-03-12", "--json"]},
    {"name": "reject", "emits": contract.ANSWER, "arguments": ["id", "by", "date", "reason", "as-of", "criteria", "catalogue"],
     "action_effect": "changes", "example": ["reject", "PLN-0002", "--by", "Reviewer Two", "--date", "2026-03-12", "--reason",
                                              "Not now.", "--json"]},
)

# the MCP server's tools, each with the command it answers as (a find is a list with a query)
TOOLS = (("describe", "describe"), ("find", "list"), ("gaps", "gaps"), ("get", "get"), ("list", "list"), ("phase", "phase"), ("plan", "plan"))


PHASE = {
    "inputs": ["phase-document", "record", "folder", "catalogue", "answer", "text"],
    "decisions": "delegable",
    "item_kinds": ["step", "collection", "limit"],
    # whether an operator can do an item of the kind and write an outcome against it (17.9, E2): the registry's own flags
    "kinds": [{"kind": "step", "acts": True}, {"kind": "collection", "acts": True}, {"kind": "limit", "acts": False}],
    "id_shape": {"step": "STEP-[0-9]{4,}", "collection": "COL-[0-9]{4,}", "limit": "LIM-[0-9]{4,}"},
    "same_thing": {
        "step": "the same goal served by the same library item (or the same measure to record): the ID is kept across cycles and never reused",
        "collection": "the same goal and the same kind of data PATH is asked about",
        "limit": "the same statement of a limit (a cap, a kind of data on hand, an exclusion, a wait, an order, a ranking of a goal)",
    },
    "catalogues": ["hunt", "clear", "harden", "assess", "detect", "dissect", "asq", "publish"],
    "siblings": ["path"],
    "asks": {"path": {"option": "--ask", "form": "path=COMMAND", "overlay": "plans/ask.toml", "read_only": True,
                      "arguments": ["routes", "--start", "--goal"], "answer_input": "library-answer/1 holding PATH's explore"}},
    "reference_content": ["plans-criteria/1"],
    "case_work": ["plans-limits/1", "plans-item/1", "plans-outcome/1", "plans-decision/1", "phase-outcome/1", "phase-issue/1",
                  "phase-proposal/1", "phase-decision/1"],
    "complete_input": "a GOALS document whose goals say what they concern, the catalogue snapshots of the libraries those concerns name, "
                      "and PATH's answers (or its command) for each kind of data a goal names",
    "supersede": {"option": "--supersede"},
    "arguments": ["have", "criteria", "incorporate", "supersede"],
}


def build():
    return {
        "schema": contract.DESCRIBE, "contract": CONTRACT, "part17_revision": 6, "part17_patch": 2, "phase": dict(PHASE),
        "library": TOKEN, "version": __version__,
        "title": "Rank and link planned work and print a plan: records, gaps and a plan document",
        "schemas": {name: dict(rule) for name, rule in SCHEMAS.items()},
        "commands": [dict(command) for command in COMMANDS],
        "tools": [{"name": f"{TOKEN}_{name}", "command": command} for name, command in TOOLS],
        "vocab": {
            "status": [{"word": word, "tier": tier, "means": means} for word, tier, means in STATUS],
            "status_scope": None,
            "states": list(STATES),
            "flags": list(FLAGS),
            "standings": list(STANDINGS),
            "labels": list(LABELS),
            "sections": {kind: list(names) for kind, names in SECTIONS.items()},
            "kinds": list(KIND_ORDER),
            "item_kinds": list(ITEM_KINDS),
            "outcome_words": list(OUTCOME_WORDS),
            "decision_words": list(DECISION_WORDS),
            # `changes` writes a record under --data; nothing changes a system
            "action_effect": ["read-only", "changes"],
            "libraries": list(LIBRARIES),
        },
        "common_arguments": ["json", "data", "context"],
        "private_inputs": ["--data", "--context", "FAMILY_PRIVATE_DIR"],
        # the private overlay: only its plans/ folder is read, only to add caution; an answer that read it is private
        "overlay": {"folder": "plans", "files": ["plans/catalogues/<token>.json", "plans/roles.toml", "plans/criteria.toml"],
                    "adds": "caution only: a snapshot to compare with, a list of who holds which role that may be named in "
                            "--by, criteria used only when asked for",
                    "private": True},
        "exit": {"0": "done", "1": "refused or a failed check", "2": "input it does not know or cannot read",
                 "3": "served, incomplete"},
        "limits": {"text": TEXT_CAP, "list": LIST_CAP, "rows": ROWS_CAP, "mcp_text": 60_000, "files_per_add": 100,
                   "gap_notes": 20, "snapshot_items": 20_000, "record_bytes": 1 << 20, "links": 50, "aligns": 20,
                   "waits_for": 20, "evidence": 20},
    }
