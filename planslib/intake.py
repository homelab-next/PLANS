"""Intake (design 2): `plans add item|criteria|outcome FILE...` reads TOML (or JSON) files read as HOSTILE input and stores each
as a record.

Nothing in a file is trusted. Each field is read by its own closed rule: a field of the wrong type, missing, odd or too long is
a gap note or a default (design 2.4), never a refusal and never a traceback. A file is left out only when it cannot be read as
a record of its kind: it is not valid TOML or JSON, it is not a table, or it says a `schema` that is not the kind's (design
2.3); and when it cannot be read at all: it is too large, is a link or not a regular file, or is not there. Each such file is
named with its reason. The same content is not stored twice. IDs are the highest number plus one, in the order of the sorted
file names. A record is written once, whole, never over another (planslib.write). The one thing a write refuses is a cycle (in
`waits_for` or `replaces`): exit 1, the reason shown, nothing stored.

The library reads the files it is given and writes its own records under the data folder, and nothing else.
"""

import datetime
import json
import os
import tomllib

from . import contract, snapshot, state, text, write
from .canon import dumps, sha256
from .files import Unreadable, read_file
from .model import (ALIGNS_CAP, CONTENT_FIELDS, DEFAULT_CRITERIA, DEFAULT_ROWS, EVIDENCE_CAP, GAP, GAP_FIELD, GAP_NOTES_CAP,
                    INPUT_KEYS, INTAKE_FILES_CAP, ITEM_KINDS, KINDS, LINKS_CAP, NOTE_CAP, OUTCOME_WORDS, ROWS_CAP, TEXT_CAP,
                    WAITS_CAP)
from .store import hashes

UNKNOWN_SHOWN = 5


def parse(raw, kind):
    """The table of an input file, or Unreadable (the three unreadable cases of design 2.3)."""
    try:
        said = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Unreadable("is not valid TOML or JSON") from None
    try:
        document = tomllib.loads(said)
    except (ValueError, RecursionError, OverflowError):
        try:
            document = json.loads(said)
        except (ValueError, RecursionError):
            raise Unreadable("is not valid TOML or JSON") from None
    if not isinstance(document, dict):
        raise Unreadable("is not a table")
    schema = document.get("schema")
    if "schema" in document and schema != KINDS[kind][1]:
        raise Unreadable(f"does not say schema = \"{KINDS[kind][1]}\"")
    return document


def _absolute(entry):
    return entry.startswith(("/", "\\", "~")) or (len(entry) > 2 and entry[1] == ":" and entry[2] in "\\/" and entry[0].isalpha())


class Reading:
    """One input table read field by field into the fields of a record, with the gap notes, defaults and cuts."""

    def __init__(self, kind, document, store, snaps):
        self.kind, self.doc, self.store = kind, document, store
        self.gaps, self.defaults, self.cuts = [], [], []
        f = {}
        if kind == "item":
            self.item(f, snaps)
        elif kind == "criteria":
            for name in ("w_impact", "w_urgency", "w_effort"):
                f[name] = self.number(name, 0, 10, True)
            for name in ("default_impact", "default_urgency", "default_effort"):
                f[name] = self.number(name, 1, 5, False)
            f["replaces"] = self.ref("replaces", "CRT")
        else:
            self.outcome(f)
        self.unknown_keys()
        self.source = f
        self.dedupe = sha256({key: f[key] for key in CONTENT_FIELDS[kind]})

    # ---- the kinds ------------------------------------------------------------------------------------------------------

    def item(self, f, snaps):
        given = self.text("kind")
        word = text.fold(given) if given else None
        if word in ITEM_KINDS:
            f["kind"] = word
        else:
            f["kind"] = "work"
            if given:
                self.gaps.append(GAP["kind"])
        f["title"] = self.text("title") or ""
        if not f["title"]:
            self.gaps.append(GAP["no_title"])
        f["links"] = self.texts("links", LINKS_CAP, "links")
        f["aligns"] = self.texts("aligns", ALIGNS_CAP, "aligns")
        if not f["aligns"]:
            self.gaps.append(GAP["no_aligns"])
        f["owner"] = self.text("owner")
        if not f["owner"]:
            self.gaps.append(GAP["no_owner"])
        f["due"] = self.date("due")
        f["waits_for"] = self.ids("waits_for", "PLN", WAITS_CAP)
        for name in ("impact", "urgency", "effort"):
            f[name] = self.rank_input(name)
        for name in ("impact_reason", "urgency_reason", "effort_reason"):
            f[name] = self.text(name)
        f["by_model"] = self.boolean("by_model")
        for name in ("question", "source", "collector"):
            f[name] = self.text(name)
        f["collect_by"] = self.date("collect_by")
        if f["kind"] == "collection":
            for key, wording in (("question", "no_question"), ("source", "no_source"), ("collector", "no_collector"),
                                 ("collect_by", "no_collect_by")):
                if not f[key]:
                    self.gaps.append(GAP[wording])
        f["replaces"] = self.ref("replaces", "PLN")
        entries = list(f["links"]) + list(f["aligns"]) + ([f["question"]] if f["question"] else []) + \
            ([f["source"]] if f["source"] and f["source"].startswith("path:") else [])
        self.checks, gaps, defaults = snapshot.check(entries, snaps)
        self.gaps += gaps
        self.defaults += defaults

    def outcome(self, f):
        f["item"] = self.ref("item", "PLN")
        if f["item"] is None:
            self.gaps.append(GAP_FIELD["missing"].format(f="item") if "item" not in self.doc else GAP["no_item"])
        given = self.text("outcome")
        word = text.fold(given) if given else None
        if word in OUTCOME_WORDS:
            f["outcome"] = word
        else:
            f["outcome"] = "blocked"        # the word that changes no state: an unknown word is only a note
            self.gaps.append(GAP["outcome"] if given else GAP_FIELD["missing"].format(f="outcome"))
        f["by"] = self.text("by") or ""
        if not f["by"]:
            self.gaps.append(GAP_FIELD["missing"].format(f="by"))
        f["date"] = self.date("date", required=True)
        kept = []
        for entry in self.texts("evidence", EVIDENCE_CAP, "evidence entries", 200):
            if _absolute(entry):
                self.gaps.append(GAP["path"])
            else:
                kept.append(entry)
        f["evidence"] = kept
        f["replaces"] = self.ref("replaces", "OUT")
        target = self.store.records["item"].get(f["item"]) if f["item"] else None
        f["item_sha256"] = target.sha256 if target is not None else None

    # ---- fields -----------------------------------------------------------------------------------------------------

    def text(self, field, cap=TEXT_CAP):
        """One line of a text field; None where it is absent, not a text, or empty after the reading."""
        if field not in self.doc:
            return None
        value = self.doc[field]
        if value is None:
            return None
        if not isinstance(value, str):
            self.gaps.append(GAP_FIELD["not_text"].format(f=field))
            return None
        line, cut = text.one_line(value, cap)
        if text.hides(value):
            self.gaps.append(GAP_FIELD["invisible"].format(f=field))
        if cut:
            self.gaps.append(GAP_FIELD["cut_text"].format(f=field))
            self.cuts.append(f"{field} is longer than {TEXT_CAP} characters")
        return line or None

    def date(self, field, required=False):
        value = self.doc.get(field)
        if type(value) is datetime.date:           # an unquoted TOML date
            value = value.isoformat()
        if field not in self.doc or value is None:
            if required:
                self.gaps.append(GAP_FIELD["missing"].format(f=field))
            return None
        if text.is_date(value):
            return value
        self.gaps.append(GAP_FIELD["not_date"].format(f=field))
        return None

    def boolean(self, field):
        if field not in self.doc:
            return False
        if isinstance(self.doc[field], bool):
            return self.doc[field]
        self.gaps.append(GAP_FIELD["not_bool"].format(f=field))
        return False

    def ref(self, field, prefix):
        value = self.doc.get(field)
        if value is None:
            return None
        if isinstance(value, str) and text.record_id(prefix).fullmatch(value):
            return value
        self.gaps.append(GAP_FIELD["not_id"].format(f=field))
        return None

    def rank_input(self, name):
        """A ranking input: an integer from 1 to 5, else read as missing (the default) with a gap note."""
        value = self.doc.get(name)
        if value is not None and name in self.doc:
            if type(value) is int and 1 <= value <= 5:
                return value
            self.gaps.append(GAP["out_of_range" if type(value) is int else "not_integer"].format(f=name))
        self.defaults.append(DEFAULT_ROWS["input"].format(f=name, n=DEFAULT_CRITERIA["default_" + name]))
        return None

    def number(self, name, low, high, clamp):
        """A weight (clamped into its range) or a default input (read as the default when it is not 1 to 5)."""
        shipped = DEFAULT_CRITERIA[name]
        value = self.doc.get(name)
        if name not in self.doc or value is None:
            self.defaults.append(DEFAULT_ROWS["weight"].format(f=name, n=shipped))
            return shipped
        if type(value) is not int:
            self.gaps.append(GAP["weight_type" if clamp else "default_range"].format(f=name, n=shipped))
            self.defaults.append(DEFAULT_ROWS["weight"].format(f=name, n=shipped))
            return shipped
        if low <= value <= high:
            return value
        if clamp:
            kept = min(max(value, low), high)
            self.gaps.append(GAP["weight_range"].format(f=name, n=kept))
            return kept
        self.gaps.append(GAP["default_range"].format(f=name, n=shipped))
        self.defaults.append(DEFAULT_ROWS["weight"].format(f=name, n=shipped))
        return shipped

    def _rows(self, field):
        """The members of a list field, or [] with a note where it is not a list."""
        if field not in self.doc or self.doc[field] is None:
            return []
        if not isinstance(self.doc[field], list):
            self.gaps.append(GAP_FIELD["not_list"].format(f=field))
            return []
        return self.doc[field]

    def _cap(self, field, kept, dropped, cap, what, hid=False, cut=False):
        if dropped:
            self.gaps.append(f"{field}: {dropped} {'entry was' if dropped == 1 else 'entries were'} not usable and left out")
        if hid:
            self.gaps.append(GAP_FIELD["invisible"].format(f=field))
        if cut:
            self.gaps.append(f"cut: an entry of {field} is longer than {TEXT_CAP} characters")
            self.cuts.append(f"an entry of {field} is longer than {TEXT_CAP} characters")
        if len(kept) > cap:
            self.gaps.append(f"cut: {len(kept) - cap} {what} not stored")
            self.cuts.append(f"{len(kept) - cap} {what} not stored")
            kept = kept[:cap]
        return kept

    def texts(self, field, cap, what, width=TEXT_CAP):
        kept, dropped, hid, cut = [], 0, False, False
        for entry in self._rows(field):
            if not isinstance(entry, str):
                dropped += 1
                continue
            line, was_cut = text.one_line(entry, width)
            hid, cut = hid or text.hides(entry), cut or was_cut
            if line:
                kept.append(line)
            else:
                dropped += 1
        return self._cap(field, kept, dropped, cap, what, hid, cut)

    def ids(self, field, prefix, cap):
        kept, dropped = [], 0
        for entry in self._rows(field):
            line = text.one_line(entry)[0] if isinstance(entry, str) else ""
            if text.record_id(prefix).fullmatch(line):
                if line not in kept:
                    kept.append(line)
            else:
                dropped += 1
        return self._cap(field, kept, dropped, cap, f"{field} entries")

    def unknown_keys(self):
        extra = sorted(key for key in self.doc if key not in INPUT_KEYS[self.kind])
        if extra:
            names = ", ".join(text.one_line(str(key), 40)[0] for key in extra[:UNKNOWN_SHOWN])
            if len(extra) > UNKNOWN_SHOWN:
                names += f" and {len(extra) - UNKNOWN_SHOWN} more"
            self.gaps.append(f"{len(extra)} unknown {'key' if len(extra) == 1 else 'keys'} ignored: {names}")

    def kept_gaps(self):
        """(the gap notes a record holds, how many were dropped by the cap)."""
        found = list(dict.fromkeys(self.gaps))
        return found[:GAP_NOTES_CAP], max(0, len(found) - GAP_NOTES_CAP)


def build(reading, ident, date):
    """The record: the fields as read, the notes, the hashes."""
    gaps, _ = reading.kept_gaps()
    record = {"schema": KINDS[reading.kind][1], "id": ident, **reading.source}
    if reading.kind == "item":
        record["reference_checks"] = reading.checks
    record.update({"defaults": list(dict.fromkeys(reading.defaults)), "gap_notes": gaps, "created": date})
    record["content_hash"] = hashes(reading.kind, record)[0]
    return record


def _name(path):
    base = os.path.basename(os.fspath(path).rstrip("/")) or "?"
    return text.shown_class(base, 100)


def _more(notes):
    if len(notes) <= NOTE_CAP:
        return notes
    return notes[:NOTE_CAP] + [f"and {len(notes) - NOTE_CAP} more notes"]


def _name_key(path):
    return os.path.basename(os.fspath(path).rstrip("/"))


def _cycles(store, kind, staged):
    """The cycles of waits_for (items) or replaces (any kind) among the stored records and the staged ones {id: fields}."""
    edges = {}
    for record in store.ordered(kind):
        edges[record.id] = record
    graph = {ident: r.fields for ident, r in edges.items()}
    graph.update(staged)
    found = []
    for field in (("waits_for", "replaces") if kind == "item" else ("replaces",)):
        edge = {}
        for ident, fields in graph.items():
            value = fields[field]
            targets = [value] if isinstance(value, str) else list(value or [])
            edge[ident] = [t for t in targets if t in graph or t == ident]
        found += [(field, group) for group in state.cycles(edge) if any(i in staged for i in group)]
    return found


def run(library, root, kind, files, date, snaps):
    """(the answer, the exit code). root is the data folder to write to, or None: then nothing is written and the IDs are those
    it would take."""
    command = "add"
    if kind not in INPUT_KEYS:
        return _refuse("bad-input", f"kind must be one of: {', '.join(INPUT_KEYS)}", library)
    if not text.is_date(date):
        return _refuse("bad-input", "date must be a real calendar date written YYYY-MM-DD", library)
    store = library.store
    if root is not None and store.duplicates[kind]:
        return _refuse("rejected", f"two files hold one {kind} ID: nothing is stored until a person removes one of them", library)
    ordered = sorted(files, key=lambda path: (_name_key(path), os.fspath(path)))
    left = max(0, len(ordered) - INTAKE_FILES_CAP)
    ordered = ordered[:INTAKE_FILES_CAP]
    seen = {}
    for record in store.ordered(kind):
        seen.setdefault(sha256({key: record.fields[key] for key in CONTENT_FIELDS[kind]}), record.id)
    number = store.numbers[kind]
    rows, notes, stored, cut_count, plan = [], [], [], 0, []
    for position, path in enumerate(ordered, 1):
        name, _, withheld = _name(path)
        if withheld:
            notes.append(f"withheld: the name of file {position} ({withheld})")
        row = {"n": position, "file": name, "result": None, "id": None, "of": None, "reason": None, "gaps": []}
        rows.append(row)
        try:
            reading = Reading(kind, parse(read_file(path), kind), store, snaps)
        except Unreadable as bad:
            row.update(result="unreadable", reason=str(bad))
            notes.append(f"file {position} ({name}): {bad}")
            continue
        gaps, dropped = reading.kept_gaps()
        row["gaps"] = []
        for gap in gaps:
            line, _, held = text.shown_class(gap)
            row["gaps"].append(line)
            if held:
                notes.append(f"withheld: a gap note of file {position} ({held})")
        if reading.cuts or dropped:
            cut_count += len(set(reading.cuts)) + bool(dropped)
            what = list(dict.fromkeys(reading.cuts)) + ([f"{dropped} gap notes not stored"] if dropped else [])
            notes.append(f"cut: file {position} ({name}): {', '.join(what)}")
        if reading.dedupe in seen:
            row.update(result="duplicate", of=seen[reading.dedupe])
            notes.append(f"file {position} ({name}): duplicate: content matches {seen[reading.dedupe]}, not stored")
            continue
        number += 1
        ident = f"{KINDS[kind][2]}-{number:04d}"
        plan.append((row, reading))
        seen[reading.dedupe] = ident
        stored.append(ident)
        row.update(result="stored" if root is not None else "would-store", id=ident)
    # a cycle is the one thing refused: a waits_for chain that returns to itself, a replaces chain, a record that replaces itself
    staged = {row["id"]: reading.source for row, reading in plan if kind in ("item", "criteria", "outcome")}
    cycles = _cycles(store, kind, staged) if staged else []
    if cycles:
        problems = [f"{field} would make a cycle: {', '.join(group)}" for field, group in cycles[:20]]
        return _refuse("rejected", "a cycle is refused, so nothing was stored", library, problems)
    if root is not None and plan:
        built = [build(reading, row["id"], date) for row, reading in plan]
        planned = [(KINDS[kind][0], f"{record['id']}.json", dumps(record)) for record in built]
        try:
            write.guard(root, planned)
        except write.Refused as refused:
            return _refuse("rejected", "the checker refuses what would be stored, so nothing was stored", library,
                           refused.problems)
        top, folder, kept = number, None, []
        for row, reading in plan:
            while True:
                try:
                    if folder is None:
                        folder = write.folder(root, KINDS[kind][0])
                    record = build(reading, row["id"], date)
                    write.once(folder, f"{record['id']}.json", dumps(record))
                    break
                except FileExistsError:
                    top += 1       # the number was taken since the folder was read: the next one is highest plus one
                    row["id"] = f"{KINDS[kind][2]}-{top:04d}"
                    stored[len(kept)] = row["id"]
                except (OSError, write.FolderError):
                    return _refuse("rejected", f"{row['id']} could not be written, so nothing more was stored; records "
                                   f"stored before it are kept: {', '.join(kept) or 'none'}", library)
            kept.append(row["id"])
    readable = len([row for row in rows if row["result"] != "unreadable"])
    unreadable = len(rows) - readable
    if rows and not readable:
        problems = _more([f"file {row['n']} ({row['file']}): {row['reason']}" for row in rows])
        document = contract.failure(command, "bad-input", f"no file could be read as a {KINDS[kind][1]} record",
                                    problems=problems, private=library.private,
                                    notes=[n for n in notes if n.startswith("withheld:")])
        return document, contract.exit_of(document)
    if left:
        notes.append(f"cut: {left} files not processed")
    if root is None:
        notes.append("nothing was stored: no --data folder was given; the IDs shown are those it would take")
    if not rows:
        notes.append("no file was given: nothing stored")
    duplicates = len([row for row in rows if row["result"] == "duplicate"])
    data = {"written": root is not None, "kind": kind, "stored": len(stored), "duplicates": duplicates,
            "unreadable": unreadable, "total": len(rows), "files": rows[:ROWS_CAP], "more": left + cut_count}
    data["text"] = _text_form(data)
    cut = bool(left) or cut_count > 0 or snaps.cut
    document = contract.answer(command, data, notes=_more(snaps.notes + notes), cut=cut, private=library.private)
    return document, contract.exit_of(document, bool(unreadable) or cut or snaps.problem)


def _text_form(data):
    lines = []
    for row in data["files"]:
        lines.append(f"{row['n']}  {row['file']}  {row['result']}" + (f"  {row['id']}" if row["id"] else "")
                     + (f"  of {row['of']}" if row["of"] else "") + (f"  {row['reason']}" if row["reason"] else ""))
        lines += [f"    gap: {text.one_line(g)[0]}" for g in row["gaps"]]
    verb = "stored" if data["written"] else "would store"
    lines.append(f"{verb}: {data['stored']}; duplicates: {data['duplicates']}; unreadable: {data['unreadable']}")
    return "\n".join(lines)


def _refuse(code, message, library, problems=()):
    document = contract.failure("add", code, message, problems=list(problems)[:20], private=library.private)
    return document, contract.exit_of(document)
