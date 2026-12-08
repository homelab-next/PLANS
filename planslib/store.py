"""The store: the four kinds of record read from a data folder.

Nothing computed is stored and nothing in a file is trusted: a record is read field by field from a closed list, each field
with its type; a field that is missing or of the wrong type is read as its default and counted; a key that is not in the
list (a `state`, say) is reported and ignored. A file that cannot be read as a record of its kind, and every file of an ID
that two files hold, is left out and counted. A folder is read, never changed; no note holds a path, only a name inside the
data folder. A record has two hashes (family ruling 1): `content_hash` over every key its schema defines except itself, and
`sha256`, which a decision or an outcome binds to, over every key its schema defines. A key added by hand changes neither
and no state.
"""

import json
import os
import re

from . import text
from .canon import sha256
from .model import (DECISION_WORDS, DEFAULT_CRITERIA, FILE_BYTES, FILES_CAP, ITEM_KINDS, KIND_ORDER, KINDS, OUTCOME_WORDS)

HEX = re.compile(r"[0-9a-f]{64}")
UNKNOWN_SHOWN = 5

W = {key: value for key, value in DEFAULT_CRITERIA.items()}
# kind -> [(field, how it is read, default)]; every field is held by a record PLANS wrote
SPECS = {
    "item": [
        ("kind", ("word", ITEM_KINDS), "work"), ("title", "text", ""), ("links", "list", []), ("aligns", "list", []),
        ("owner", "text?", None), ("due", "date?", None), ("waits_for", ("ids", "PLN"), []), ("impact", "in?", None),
        ("urgency", "in?", None), ("effort", "in?", None), ("impact_reason", "text?", None), ("urgency_reason", "text?", None),
        ("effort_reason", "text?", None), ("by_model", "bool", False), ("question", "text?", None), ("source", "text?", None),
        ("collector", "text?", None), ("collect_by", "date?", None), ("replaces", ("id?", "PLN"), None),
        ("reference_checks", "checks", []), ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""),
        ("content_hash", "hex", "")],
    "criteria": [
        ("w_impact", ("int", 0, 10), W["w_impact"]), ("w_urgency", ("int", 0, 10), W["w_urgency"]),
        ("w_effort", ("int", 0, 10), W["w_effort"]), ("default_impact", ("int", 1, 5), W["default_impact"]),
        ("default_urgency", ("int", 1, 5), W["default_urgency"]), ("default_effort", ("int", 1, 5), W["default_effort"]),
        ("replaces", ("id?", "CRT"), None), ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""),
        ("content_hash", "hex", "")],
    "outcome": [
        ("item", ("id?", "PLN"), None), ("item_sha256", "hex?", None), ("outcome", ("word", OUTCOME_WORDS), "blocked"),
        ("by", "text", ""), ("date", "date?", None), ("evidence", "list", []), ("replaces", ("id?", "OUT"), None),
        ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""), ("content_hash", "hex", "")],
    "decision": [
        ("target", "text", ""), ("target_sha256", "hex", ""), ("decision", ("word", DECISION_WORDS), ""),
        ("by", "text", ""), ("date", "date", ""), ("reason", "text?", None)],
}
RESERVED = ("schema", "id")
# a field a record may lack with no note; the others are noted when missing
REQUIRED = {"created", "content_hash"}


class DataFolderError(Exception):
    """The data folder itself cannot be read."""


class _Bad(Exception):
    """A file that cannot be read as a record; the message is the reason that is said."""


def _no_constant(name):
    raise _Bad("not JSON")


def _pairs(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _Bad("a key appears twice")
    return found


def _texts(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def read_checks(value):
    """(rows, good): the reference_checks of a record, read by a closed rule; a claim of a check with nothing to show fails."""
    if value is None:
        return [], True
    if not isinstance(value, list) or len(value) > 1000:
        return [], False
    rows = []
    for row in value:
        if not (isinstance(row, dict) and isinstance(row.get("ref"), str) and isinstance(row.get("checked"), bool)):
            return [], False
        held, item, reason = row.get("catalogue"), row.get("item_sha256"), row.get("reason")
        if held is not None:
            ok = (isinstance(held, dict) and isinstance(held.get("library"), str) and isinstance(held.get("version"), str)
                  and isinstance(held.get("content_sha256"), str) and HEX.fullmatch(held["content_sha256"]))
            if not ok:
                return [], False
            held = {"library": held["library"], "version": held["version"], "content_sha256": held["content_sha256"]}
        if not ((item is None or (isinstance(item, str) and HEX.fullmatch(item))) and (reason is None or isinstance(reason, str))):
            return [], False
        if row["checked"] and (held is None or item is None):
            return [], False
        rows.append({"ref": row["ref"], "checked": row["checked"], "catalogue": held, "item_sha256": item, "reason": reason})
    return rows, True


def _read(how, value):
    """(the value as read, whether it was a good one)."""
    if isinstance(how, tuple):
        kind, *arg = how
        if kind == "word":
            return (value, True) if isinstance(value, str) and value in arg[0] else (None, False)
        if kind == "int":
            return (value, True) if type(value) is int and arg[0] <= value <= arg[1] else (None, False)
        pattern = text.record_id(arg[0])
        if kind == "id?":
            return (value, True) if value is None or (isinstance(value, str) and pattern.fullmatch(value)) else (None, False)
        if kind == "ids":
            ok = isinstance(value, list) and all(isinstance(v, str) and pattern.fullmatch(v) for v in value)
            return (list(value), True) if ok else (None, False)
        raise ValueError(how)
    if how == "text":
        return (value, True) if isinstance(value, str) else (None, False)
    if how == "text?":
        return (value, True) if value is None or isinstance(value, str) else (None, False)
    if how == "hex":
        return (value, True) if isinstance(value, str) and HEX.fullmatch(value) else (None, False)
    if how == "hex?":
        return (value, True) if value is None or (isinstance(value, str) and HEX.fullmatch(value)) else (None, False)
    if how == "date":
        return (value, True) if text.is_date(value) else (None, False)
    if how == "date?":
        return (value, True) if value is None or text.is_date(value) else (None, False)
    if how == "bool":
        return (value, True) if isinstance(value, bool) else (None, False)
    if how == "in?":
        return (value, True) if value is None or (type(value) is int and 1 <= value <= 5) else (None, False)
    if how == "list":
        return (list(value), True) if _texts(value) else (None, False)
    if how == "checks":
        rows, good = read_checks(value)
        return (rows, True) if good else (None, False)
    raise ValueError(how)


class Record:
    """One stored record: the fields it is read as (never `state`, never anything unknown) and its hash."""

    def __init__(self, kind, id, fields, sha256, file):
        self.kind, self.id, self.fields, self.sha256, self.file = kind, id, fields, sha256, file

    @property
    def number(self):
        return int(self.id.rsplit("-", 1)[1])


class Store:
    def __init__(self, root=None):
        self.root = root
        self.records = {kind: {} for kind in KIND_ORDER}
        self.notes = []
        self.left_out = 0       # files left out: unreadable, or of an ID that two files hold, or cut
        self.duplicates = {kind: set() for kind in KIND_ORDER}
        self.numbers = {kind: 0 for kind in KIND_ORDER}

    def ordered(self, kind):
        return sorted(self.records[kind].values(), key=lambda record: record.number)

    def get(self, kind, id):
        return self.records[kind].get(id)

    def find(self, id):
        """The record whose ID this is, whatever its kind, or None."""
        for kind in KIND_ORDER:
            if id in self.records[kind]:
                return self.records[kind][id]
        return None

    def ids(self):
        return [record.id for kind in KIND_ORDER for record in self.ordered(kind)]

    def _left_out(self, name, why, count=1):
        self.notes.append(f"left out: {name}: {why}")
        self.left_out += count


def _name(name):
    return text.shown(name, 100)[0]


def _load(path):
    """The parsed document of a file, or _Bad."""
    try:
        if os.path.getsize(path) > FILE_BYTES:
            raise _Bad("too large")
        with open(path, "rb") as handle:
            raw = handle.read(FILE_BYTES + 1)
    except OSError:
        raise _Bad("not readable") from None
    if len(raw) > FILE_BYTES:
        raise _Bad("too large")
    try:
        said = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise _Bad("not UTF-8") from None
    try:
        document = json.loads(said, object_pairs_hook=_pairs, parse_constant=_no_constant)
    except _Bad:
        raise
    except (ValueError, RecursionError):
        raise _Bad("not JSON") from None
    if not isinstance(document, dict):
        raise _Bad("not an object")
    return document


def known_keys(kind):
    return [field for field, _, _ in SPECS[kind]] + list(RESERVED)


def body_of(kind, document):
    """The keys the schema defines that a document holds: what both hashes are over."""
    return {key: document[key] for key in known_keys(kind) if key in document}


def hashes(kind, document):
    """(content_hash, sha256) of a document: over every defined key but `content_hash`, and over every defined key."""
    body = body_of(kind, document)
    return sha256({k: v for k, v in body.items() if k != "content_hash"}), sha256(body)


def _record(kind, document):
    """(the ID, the hash of the keys the schema defines) of a document, or _Bad."""
    _, schema, prefix = KINDS[kind]
    if document.get("schema") != schema:
        raise _Bad(f"its schema is not {schema}")
    ident = document.get("id")
    if not isinstance(ident, str) or not text.record_id(prefix).fullmatch(ident):
        raise _Bad(f"its id is not a {prefix} id")
    try:
        return ident, hashes(kind, document)
    except (ValueError, RecursionError):
        raise _Bad("it cannot be hashed") from None


def _fields(store, kind, ident, document, digests):
    fields = {}
    for field, how, default in SPECS[kind]:
        if field not in document:
            if field in REQUIRED or kind == "decision":
                store.notes.append(f"missing field: {field} of {ident}, read as its default")
            fields[field] = default
            continue
        value, good = _read(how, document[field])
        if good:
            fields[field] = value
        else:
            store.notes.append(f"bad value: {field} of {ident}, read as its default")
            fields[field] = default
    if "content_hash" in document and kind != "decision" and digests[0] != document["content_hash"]:
        store.notes.append(f"content_hash of {ident} is not the hash of its content")
    extra = sorted(key for key in document if key not in known_keys(kind))
    if extra:
        names = ", ".join(_name(key)[:40] for key in extra[:UNKNOWN_SHOWN])
        if len(extra) > UNKNOWN_SHOWN:
            names += f" and {len(extra) - UNKNOWN_SHOWN} more"
        store.notes.append(f"{len(extra)} unknown {'key' if len(extra) == 1 else 'keys'} in {ident} ignored: {names}")
    return fields


def read(root):
    """The Store of a data folder. DataFolderError where the folder itself cannot be read."""
    if not os.path.isdir(root):
        raise DataFolderError("the data folder cannot be read")
    store = Store(root)
    for kind in KIND_ORDER:
        folder, _, prefix = KINDS[kind]
        path = os.path.join(root, folder)
        if not os.path.lexists(path):
            continue
        if not os.path.isdir(path) or os.path.islink(path):
            store._left_out(folder, "not a folder")
            continue
        try:
            entries = sorted(os.scandir(path), key=lambda entry: entry.name)
        except OSError:
            store._left_out(folder, "not readable")
            continue
        found = {}
        for number, entry in enumerate(entries):
            if number >= FILES_CAP:
                store.notes.append(f"cut: {len(entries) - FILES_CAP} files not read in {folder}")
                store.left_out += len(entries) - FILES_CAP
                break
            label = f"{folder}/{_name(entry.name)}"
            stem = re.fullmatch(prefix + r"-([0-9]+)(?:\..*)?", entry.name)
            if stem:
                store.numbers[kind] = max(store.numbers[kind], int(stem.group(1)))
            if not entry.is_file(follow_symlinks=False):
                store._left_out(label, "not a regular file")
                continue
            if not entry.name.endswith(".json"):
                store._left_out(label, "not a .json file")
                continue
            try:
                document = _load(entry.path)
                ident, digests = _record(kind, document)
            except _Bad as bad:
                store._left_out(label, str(bad))
                continue
            store.numbers[kind] = max(store.numbers[kind], int(ident.rsplit("-", 1)[1]))
            found.setdefault(ident, []).append((entry.name, document, digests))
        for ident in sorted(found, key=lambda i: (int(i.rsplit("-", 1)[1]), i)):
            files = found[ident]
            if len(files) > 1:
                count = "two" if len(files) == 2 else str(len(files))
                store.notes.append(f"duplicate id: {ident} appears in {count} files")
                store.left_out += len(files)
                store.duplicates[kind].add(ident)
                continue
            name, document, digests = files[0]
            if name != f"{ident}.json":
                store.notes.append(f"file name differs from its id: {ident} in {folder}/{_name(name)}")
            store.records[kind][ident] = Record(kind, ident, _fields(store, kind, ident, document, digests), digests[1],
                                                f"{folder}/{name}")
    return store
