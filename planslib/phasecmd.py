"""The `phase` verb of the command line (contract 17.2): the arguments, the exit codes and what is printed; and the two forms."""

import json
import os
import sys
from pathlib import Path

from . import context, phase, phasereg
from .spine import inputs, phasedoc, records
from .spine.canon import canonical
from .spine.text import is_time

MAX_OBJECTS = 100


def say(message):
    print(f"plans: {message}", file=sys.stderr)


def read_all(paths, catalogues=()):
    """The inputs, each read on its own so that no one input can stop the others: an input that cannot be read is an unused row
    with a fault, never an exception."""
    found = []
    for path in paths:
        try:
            found.append(inputs.read_input(path, phasereg.default()))
        except Exception:
            found.append(inputs._unused(os.path.basename(os.fspath(path)) or "input", "cannot be read"))
    for path in catalogues:
        try:
            found.append(inputs.read_input(path, phasereg.default()))
        except Exception:
            found.append(inputs._unused(os.path.basename(os.fspath(path)) or "input", "cannot be read"))
    return found


def document(paths, case, made_at, opts, catalogues=(), extra=()):
    """(the sealed data, the Markdown text, the builder) for some inputs. `extra` are inputs already read."""
    found = read_all(paths, catalogues) + list(extra)
    loaded = inputs.Loaded(found, phasereg.default())
    data, builder = phase.build(loaded, case, made_at, opts)
    data, cuts = phasedoc.prepare(data)
    if cuts:                                         # a text was cut at 400 characters: said, as a fault (17.12.1)
        row = {"name": "the plan", "why": "a text of it was cut at 400 characters", "fault": True}
        data, _ = phasedoc.prepare({**data, "unused": sorted([*data["unused"], row], key=lambda r: (r["name"], r["why"], r.get("role", "")))})
    return data, phasedoc.render(data), builder


def _plan_input(path, what):
    inp = inputs.read_input(path, phasereg.default())
    found = phasereg.default().find(inp.value.get("library")) if inp.kind == "document" and isinstance(inp.value, dict) else None
    if inp.kind != "document" or found is None or found["token"] != phase.TOKEN or inp.is_view():
        raise phase.PhaseError(f"{what} names a file that is not a plan document of this module")
    return inp


def resolve(args, environ):
    """(the paths, the catalogues, the options, the extra inputs, the overlay) of a call, or PhaseError."""
    overlay = context.load(context.resolve(args.context, environ))
    ask = {}
    for word in args.ask or []:
        name, sep, command = word.partition("=")
        if name != "path" or not sep or not command.strip():
            raise phase.PhaseError("--ask takes path=COMMAND: the one sibling PLANS may ask is path")
        ask[name] = command
    command = ask.get("path") or getattr(overlay, "ask", None)
    for t in args.have or []:
        if not phase.askmod.is_type(t):
            raise phase.PhaseError("--have takes a plain type token: lower-case letters, digits, `_` and `-`")
    extra, hashes = [], []
    for path in args.incorporate or []:
        inp = _plan_input(path, "--incorporate")
        extra.append(inp)
        hashes.append(inp.sha256)
    supersede = None
    if args.supersede is True:
        supersede = True
    elif args.supersede:
        inp = _plan_input(args.supersede, "--supersede")
        extra.append(inp)
        supersede = inp.sha256
    if supersede and supersede is not True and supersede in hashes:
        raise phase.PhaseError("a plan revises one earlier plan or supersedes one, never both, and does not also incorporate it")
    opts = phase.Options(have=args.have or [], ask=command, incorporate=hashes, supersede=supersede, criteria=args.criteria)
    return overlay, opts, extra


def run(args, environ=None):
    """The exit code of `plans phase`."""
    environ = os.environ if environ is None else environ
    if args.made_at is not None and not is_time(args.made_at):
        say("--made-at must be a real UTC time, YYYY-MM-DDTHH:MM:SSZ")
        return 2
    if args.out is not None and args.made_at is None:
        say("--out needs --made-at: the file is named for the time it was made")
        return 2
    gone = inputs.missing([*args.inputs, *args.catalogue, *(args.incorporate or []), *([args.supersede] if isinstance(args.supersede, str) else [])])
    if gone:
        say("an input does not exist")
        return 2
    try:
        overlay, opts, extra = resolve(args, environ)
        for note in overlay.notes:
            say(f"note: {note}")
        paths = [*args.inputs, *(path for _, path in overlay.paths)]
        data, text, builder = document(paths, args.case, args.made_at, opts, args.catalogue, extra)
    except phase.PhaseError as bad:
        say(bad.message)
        return 2
    code = phasedoc.exit_code(data)
    if args.out is not None:
        try:
            name = phasedoc.write(args.out, phase.TOKEN, args.made_at, text)
        except FileExistsError:
            say("the file exists and is never written over")
            return 1
        except (FileNotFoundError, NotADirectoryError):
            say("the folder to write into does not exist")
            return 2
        for qid, env in sorted(getattr(builder, "saved", {}).items()):          # D9: each answer obtained is saved beside the document
            try:
                with open(Path(args.out) / f"{name[:-3]}.answer-{qid}.json", "xb") as handle:
                    handle.write(canonical(env) + b"\n")
            except (FileExistsError, OSError):
                pass
        if not args.json:
            print(name)
    if args.json:
        sys.stdout.write(canonical(data).decode("utf-8") + "\n")
    elif args.out is None:
        sys.stdout.write(text)
    return code


def form(kind, args):
    """`plans outcome new` and `plans issue new`: the blank form of the record, in TOML, with what is known filled in. The form is
    the spine's (HUB's `records.form`); nothing is written. `plans outcome new DOCUMENT ITEM` reads the item in the document and fills in
    the library, the item, its own hash, the document's hash and a ready `id` (17.9, E9); `--library --item --sha256` says the same by hand."""
    target = list(getattr(args, "target", None) or [])
    if len(target) > 2 or (kind == "outcome" and target and len(target) != 2):
        say("name a document and an item: `outcome new DOCUMENT ITEM`")
        return 2
    acts, library, ident, sha, document, said_phase = True, "", args.item or "", args.sha256, args.document, args.phase
    if target:
        path = Path(target[0])
        if not path.is_file():
            say("the document does not exist")
            return 2
        data = phasedoc.parse(path)[0]
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            say("the file is not a phase document")
            return 2
        library = phase_lib = phase.library_of(data.get("library")) or ""
        document, said_phase = data.get("sha256", ""), phase_lib
        if len(target) == 2:
            item = next((i for i in data["items"] if isinstance(i, dict) and i.get("id") == target[1]), None)
            if item is None:
                say("the document has no such item")
                return 2
            ident, sha = item["id"], item.get("sha256", "")
            acts = phasereg.default().acts(phase_lib, item.get("kind")) is not False
        else:
            library = ""
    else:
        if (args.library is None) != (args.item is None):
            say("name both the library and the item, or neither")
            return 2
        library = phase.library_of(args.library) if args.library else ""
        if args.library is not None and library is None:
            say("the library is not a module of the registry")
            return 2
    try:
        text = records.form(kind, library=library, id=ident, sha256=sha, document=document, phase=said_phase, acts=acts)
    except (ValueError, TypeError):
        say("the form cannot be made")
        return 1
    sys.stdout.write(text)
    return 0


def from_objects(objects, case=None, made_at=None, have=(), criteria=None):
    """(the sealed data, the text) for documents handed in as objects (the MCP tool): each object is written to a folder of its own,
    as a file, and read exactly as a file would be. It NEVER asks PATH: no command is given. A phase document is an object of the
    data of a document; a record is an object with a `schema`. The folder is removed by its exact path."""
    import shutil
    import tempfile
    folder = Path(tempfile.mkdtemp(prefix="plans-phase-"))
    try:
        paths = []
        for number, value in enumerate(objects[:MAX_OBJECTS], 1):
            if isinstance(value, dict) and value.get("schema") == phasedoc.SCHEMA:
                path = folder / f"document-{number:03d}.md"
                try:
                    path.write_text(phasedoc.render(value), encoding="utf-8")
                except (ValueError, TypeError, KeyError, AttributeError):
                    path = folder / f"document-{number:03d}.json"
                    path.write_text(json.dumps(value, default=str), encoding="utf-8")
            else:
                path = folder / f"record-{number:03d}.json"
                try:
                    path.write_text(json.dumps(value, allow_nan=False), encoding="utf-8")
                except (ValueError, TypeError, RecursionError):
                    path.write_text("null", encoding="utf-8")
            paths.append(path)
        opts = phase.Options(have=list(have), ask=None, criteria=criteria)
        data, text, _ = document(paths, case, made_at, opts)
        return data, text
    finally:
        shutil.rmtree(folder, ignore_errors=True)
