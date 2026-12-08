"""The `phase` verb of the command line (contract 17.2): the arguments, the exit codes and what is printed; and the two forms."""

import json
import os
import sys
from pathlib import Path

from . import context, phase, phasereg
from .spine import inputs, phasedoc, records
from .spine.canon import canonical, sha256
from .spine.text import is_time

MAX_OBJECTS = 100
CATALOGUE_BYTES = 16 << 20


def say(message):
    print(f"plans: {message}", file=sys.stderr)


def _catalogue_input(path):
    """A `--catalogue` file: a catalogue snapshot may be larger than a record (the spine reads a record at most 200,000 bytes), so
    one is read here up to 16 MB; anything else is read as any input is."""
    path = Path(path)
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= CATALOGUE_BYTES:
            raw = path.read_bytes()
            value = phasedoc.loads(raw.decode("utf-8"))
            if isinstance(value, dict) and value.get("schema") == inputs.CATALOGUE:
                return inputs.Input(path.name, "catalogue", sha256(value), value)
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):
        pass
    return inputs.read_input(path, phasereg.default())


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
            found.append(_catalogue_input(path))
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
    opts = phase.Options(have=args.have or [], ask=command, save_answers=getattr(args, "save_answers", None), incorporate=hashes,
                         supersede=supersede, criteria=args.criteria)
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
    if opts.save_answers and getattr(builder, "saved", None):
        folder = Path(opts.save_answers)
        if not folder.is_dir():
            say("the folder for the answers does not exist")
            return 2
        for name, env in sorted(builder.saved.items()):
            try:
                with open(folder / (name + ".json"), "xb") as handle:
                    handle.write(canonical(env) + b"\n")
            except FileExistsError:
                pass
    if args.out is not None:
        try:
            name = phasedoc.write(args.out, phase.TOKEN, args.made_at, text)
        except FileExistsError:
            say("the file exists and is never written over")
            return 1
        except (FileNotFoundError, NotADirectoryError):
            say("the folder to write into does not exist")
            return 2
        if not args.json:
            print(name)
    if args.json:
        sys.stdout.write(canonical(data).decode("utf-8") + "\n")
    elif args.out is None:
        sys.stdout.write(text)
    return code


def form(kind, args):
    """`plans outcome new` and `plans issue new`: the blank form of the record, in TOML, with what is known filled in. The form is
    the spine's (HUB's `records.form`); nothing is written."""
    if (args.library is None) != (args.item is None):
        say("name both the library and the item, or neither")
        return 2
    library = phase.library_of(args.library) if args.library else ""
    if args.library is not None and library is None:
        say("the library is not a module of the registry")
        return 2
    try:
        text = records.form(kind, library=library, id=args.item or "", sha256=args.sha256, document=args.document, phase=args.phase)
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
