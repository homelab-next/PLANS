"""The independent checker of a PLANS data folder, of an answer and of a printed plan.

Written from the design (docs/design.md, its invariants N01 to N48, the family rulings and docs/decisions.md) alone. It imports
the standard library only and shares no code with the library it checks: the canonical JSON, the hashes, the one-line reading of
text, the IDs, the derived states and the whole ranking are stated again here.

    check_folder(path, catalogues=(), as_of=None, view=None) -> (problems, notes)   (view: the folder as a dict of place -> text)
    derive_states(path, as_of=None)               -> {item id: {"state", "overdue", "approved-stated"}}
    derive_plan(path, criteria=None, as_of=None, catalogues=(), version=None) -> the plan re-derived from the records alone
    check_answer(document, path, as_of=None, catalogues=()) -> problems
    check_plan(document, path, criteria=None, as_of=None, catalogues=()) -> problems
    python3 -m planslib.lint --data DIR [--catalogue FILE]... [--as-of D] [--json]

A problem is a break of something the decisions, the design or a family ruling say plainly. A note is a point the design leaves
open, an unknown word (read as the cautious default), a gap, or a stale reference: nothing a person must fix. Each line starts
with the invariant it concerns (`N05`) or with `FILE`, `SCHEMA`, `NOTE`, `STALE`, `RANK`, `CRIT`, `REF`, `OUTC`.
Exit: 0 clean, 1 a problem, 3 only notes, 2 the folder cannot be read (or a bad argument).
"""
import argparse
import datetime
import getpass
import hashlib
import json
import os
import re
import platform
import sys
import tempfile
import unicodedata

# ---- the design's words, stated again -------------------------------------------------------------------------------------

KNOWN_KINDS = ("work", "collection")
OUTCOME_WORDS = ("done", "dropped", "blocked")
DECISION_WORDS = ("approve", "reject")
STATE_WORDS = ("planned", "blocked", "done-stated", "dropped-stated", "superseded")
FLAG_WORDS = ("approved-stated", "overdue")
TRUST_WORDS = ("skeleton", "drafted", "reviewed", "tested")
DANGER_CLASSES = ("fetch-and-run", "obscured", "instruction", "weakens-defence", "grants-access", "wipe", "command-shape")
COMPUTED_KEYS = ("state", "trust_status", "stale", "score", "rank", "blocked", "overdue")
SHIPPED = {"w_impact": 3, "w_urgency": 2, "w_effort": 1, "default_impact": 3, "default_urgency": 3, "default_effort": 3}
TEXT_CAP = 1000
LIST_CAP = 100
GAP_CAP = 20
LINKS_CAP, ALIGNS_CAP, WAITS_CAP, EVIDENCE_CAP = 50, 20, 20, 20
FILE_BYTES = 1 << 20
SNAPSHOT_ITEMS_CAP = 20000

ITEM_KEYS = ("schema", "id", "kind", "title", "links", "aligns", "owner", "due", "waits_for", "impact", "urgency", "effort",
             "impact_reason", "urgency_reason", "effort_reason", "by_model", "question", "source", "collector", "collect_by",
             "replaces", "defaults", "gap_notes", "reference_checks", "created", "content_hash")
CRITERIA_KEYS = ("schema", "id", "w_impact", "w_urgency", "w_effort", "default_impact", "default_urgency", "default_effort",
                 "replaces", "defaults", "gap_notes", "reference_checks", "created", "content_hash")
OUTCOME_KEYS = ("schema", "id", "item", "item_sha256", "outcome", "by", "date", "evidence", "replaces", "defaults",
                "gap_notes", "reference_checks", "created", "content_hash")
DECISION_KEYS = ("schema", "id", "target", "target_sha256", "decision", "by", "date", "reason")
PLAN_KEYS = ("schema", "library", "version", "as_of", "criteria_id", "criteria_weights", "criteria_defaults", "ranked_items",
             "collection_plan", "alignment_map", "next_steps", "gaps", "plan_sha256", "decisions")
PLAN_HASHED = PLAN_KEYS[:-2]       # the keys the plan's hash is over: all but the hash itself and the decisions bound to it
DECISION_ROW_KEYS = ("id", "decision", "by", "date", "counts", "reason")
ROW_KEYS = ("id", "title", "kind", "score", "arithmetic", "state", "flags", "owner", "due", "waits_for", "by_model", "label",
            "blocked_reason")
COLLECTION_KEYS = ("id", "question", "source", "collector", "collect_by", "state", "flags")
STEP_KEYS = ("id", "owner", "due", "waits_for", "state")

KINDS = (("item", "items", "PLN", "plans-item/1"), ("criteria", "criteria", "CRT", "plans-criteria/1"),
         ("outcome", "outcomes", "OUT", "plans-outcome/1"), ("decision", "decisions", "DEC", "plans-decision/1"))
KEYS = {"item": ITEM_KEYS, "criteria": CRITERIA_KEYS, "outcome": OUTCOME_KEYS, "decision": DECISION_KEYS}
IDCODE = {"item": "N01", "criteria": "N02", "outcome": "N03", "decision": "N04"}
STALE_DECISION_NOTE = "stale: the decision was written against a different version of the record"

HEX64 = re.compile(r"[0-9a-f]{64}\Z")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
TOKEN = re.compile(r"[a-z][a-z0-9]{1,15}\Z")
PLACEHOLDER = re.compile(r"\[withheld: ([^\]]*)\]\Z")


class FolderUnreadable(Exception):
    """The data folder itself cannot be read (exit 2)."""


# ---- canonical JSON, hashes, the one-line reading -------------------------------------------------------------------------

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def fold_line(text, cap=TEXT_CAP):
    """Family ruling 2: NFKC; format characters out; white space folded; other control characters out; folded again; cut."""
    t = unicodedata.normalize("NFKC", text)
    t = "".join(c for c in t if unicodedata.category(c) != "Cf")
    t = " ".join(t.split())
    t = "".join(c for c in t if unicodedata.category(c) not in ("Cc", "Cs"))
    t = " ".join(t.split())
    return t[:cap]


def _hidden(text, allow_newline=False):
    return any(unicodedata.category(c) in ("Cc", "Cf", "Cs") and not (allow_newline and c == "\n") for c in text)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _isstr(x):
    return isinstance(x, str)


def _date(x):
    if not (_isstr(x) and DATE.match(x)):
        return False
    try:
        datetime.date.fromisoformat(x)
    except ValueError:
        return False
    return True


def _number(rid):
    m = re.search(r"(\d+)\Z", rid) if _isstr(rid) else None
    return int(m.group(1)) if m else -1


def _strs(x):
    return [i for i in x if _isstr(i)] if isinstance(x, list) else []


def _asof(x):
    if x is None:
        return None
    if isinstance(x, datetime.date) and not isinstance(x, datetime.datetime):
        return x.isoformat()
    if _date(x):
        return x
    raise ValueError("as_of is not a date of the form YYYY-MM-DD")


def _record_hash(rec, kind):
    """Family ruling 1: every key the schema defines except content_hash."""
    try:
        return sha({k: rec[k] for k in KEYS[kind] if k in rec and k != "content_hash"})
    except (ValueError, TypeError, RecursionError):
        return None


record_hash = _record_hash


def _bound_hash(rec, kind):
    """What a decision (and an outcome's item_sha256) binds to: every defined key, content_hash included."""
    try:
        return sha({k: rec[k] for k in KEYS[kind] if k in rec})
    except (ValueError, TypeError, RecursionError):
        return None


def plan_hash(document):
    """The hash a decision on a printed plan binds to: every key `plans-plan/1` defines that the document holds, except
    `plan_sha256` itself and `decisions` (the decisions bound to a hash cannot be inside it)."""
    return sha({k: document[k] for k in PLAN_HASHED if k in document})


# ---- reading the folder ---------------------------------------------------------------------------------------------------

class _Report:
    def __init__(self):
        self.problems = set()
        self.notes = set()

    def hard(self, code, where, message):
        self.problems.add(f"{code} {where}: {message}")

    def soft(self, where, message, code="NOTE"):
        self.notes.add(f"{code} {where}: {message}")


def _no_constant(text):
    raise ValueError("NaN or Infinity (not JSON)")


def _pairs(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("a key twice: " + fold_line(str(key))[:40])
        seen[key] = value
    return seen


class _Folder:
    """The records of a data folder, read as data. `recs[kind]` maps an ID to (file, record) for the first file by name."""

    def __init__(self, path, rep=None, view=None):
        """`view`, when given, is the folder as a mapping of `items/PLN-0001.json` (a place inside it) to the text of that file:
        nothing is read from the disk then (the write hook asks about a folder as it would be after a write)."""
        self.path = path
        self.rep = rep or _Report()
        self.view = view
        self.recs = {k[0]: {} for k in KINDS}
        files = {k[0]: [] for k in KINDS}
        if view is None:
            try:
                if not os.path.isdir(path):
                    raise FolderUnreadable("not a folder")
                os.listdir(path)
            except OSError as e:
                raise FolderUnreadable(e.__class__.__name__)
        found = False
        for kind, sub, prefix, schema in KINDS:
            base = os.path.join(path, sub)
            if view is not None:
                names = sorted(k.split("/", 1)[1] for k in view if k.startswith(sub + "/") and "/" not in k.split("/", 1)[1])
                if not names:
                    continue
            else:
                if os.path.islink(base) or (os.path.exists(base) and not os.path.isdir(base)):
                    self.rep.hard("FILE", sub, "not a folder of records")
                    continue
                if not os.path.isdir(base):
                    continue
                try:
                    names = sorted(os.listdir(base))
                except OSError:
                    raise FolderUnreadable(sub)
            found = True
            for name in names:
                self._file(kind, sub, prefix, schema, base, name, files[kind])
        if not found:
            self.rep.soft(".", "no record folder (items, criteria, outcomes, decisions) is there")
        for kind in self.recs:
            for file, rid, rec in files[kind]:
                key = rec.get("id") if _isstr(rec.get("id")) else rid
                if key in self.recs[kind]:
                    first = self.recs[kind][key][0]
                    self.rep.hard(IDCODE[kind], file, f"duplicate id: {key} appears in two files ({first})")
                else:
                    self.recs[kind][key] = (file, rec)

    def _file(self, kind, sub, prefix, schema, base, name, out):
        file = f"{sub}/{name}"
        full = os.path.join(base, name)
        if not re.match(rf"{prefix}-\d{{4,}}\.json\Z", name):
            self.rep.soft(file, "a file that is not a record name of this folder, not read")
            return
        if self.view is None and (os.path.islink(full) or not os.path.isfile(full)):
            self.rep.hard("FILE", file, "not a regular file")
            return
        try:
            if self.view is not None:
                raw = self.view[file].encode("utf-8", "surrogatepass")
            else:
                if os.path.getsize(full) > FILE_BYTES:
                    self.rep.hard("FILE", file, "larger than 1 MiB")
                    return
                with open(full, "rb") as fh:
                    raw = fh.read()
            if len(raw) > FILE_BYTES:
                self.rep.hard("FILE", file, "larger than 1 MiB")
                return
            text = raw.decode("utf-8")
            if text.startswith("﻿"):
                text = text[1:]
            rec = json.loads(text, object_pairs_hook=_pairs, parse_constant=_no_constant)
        except (OSError, ValueError, RecursionError) as e:
            self.rep.hard("FILE", file, "unreadable: " + fold_line(e.__class__.__name__ + " " + str(e))[:120])
            return
        if not isinstance(rec, dict):
            self.rep.hard("FILE", file, "not a JSON object")
            return
        out.append((file, name[:-5], rec))
        if rec.get("schema") != schema:
            self.rep.hard("SCHEMA", file, f"schema is not {schema}")
        rid = rec.get("id")
        if rid != name[:-5]:
            self.rep.hard(IDCODE[kind], file, "id does not match the file name")
        elif not re.match(rf"{prefix}-\d{{4,}}\Z", str(rid)):
            self.rep.hard(IDCODE[kind], file, "id has the wrong shape")

    def ids(self, kind):
        return sorted(self.recs[kind], key=lambda i: (_number(i), i))

    def get(self, kind, rid):
        hit = self.recs[kind].get(rid) if _isstr(rid) else None
        return hit[1] if hit else None


# ---- what the records say: states, flags, winners (decisions.md; design 5) -----------------------------------------------

def _valid_input(x):
    return _isint(x) and 1 <= x <= 5


def _key(rec, rid):
    d = rec.get("date")
    return (d if _date(d) else "", _number(rid))


class _Model:
    def __init__(self, fold, as_of=None):
        self.fold = fold
        self.as_of = _asof(as_of)
        self.items = {i: fold.get("item", i) for i in fold.ids("item")}
        self.replaced = set()
        for i, rec in self.items.items():
            target = rec.get("replaces")
            if _isstr(target) and target != i and target in self.items:
                self.replaced.add(target)
        self.hash = {i: _bound_hash(rec, "item") for i, rec in self.items.items()}
        self.outcome = {}      # item id -> winning outcome record (non-stale, later date, higher number)
        outcomes = fold.ids("outcome")
        replaced = set()       # an outcome another outcome replaces counts for nothing
        for oid in outcomes:
            old = fold.get("outcome", oid).get("replaces")
            if _isstr(old) and old != oid and old in fold.recs["outcome"]:
                replaced.add(old)
        for oid in outcomes:
            rec = fold.get("outcome", oid)
            target = rec.get("item")
            if oid in replaced:
                continue
            if target in self.items and rec.get("item_sha256") == self.hash[target]:
                best = self.outcome.get(target)
                if best is None or _key(rec, oid) > _key(best[1], best[0]):
                    self.outcome[target] = (oid, rec)
        self.decision = {}
        for did in fold.ids("decision"):
            rec = fold.get("decision", did)
            target = rec.get("target")
            if target in self.items and rec.get("target_sha256") == self.hash[target]:
                best = self.decision.get(target)
                if best is None or _key(rec, did) > _key(best[1], best[0]):
                    self.decision[target] = (did, rec)
        self.state, self.flags = {}, {}
        for i, rec in self.items.items():
            self.state[i] = self._state(i, rec)
        for i, rec in self.items.items():
            due = rec.get("due")
            live = self.state[i] in ("planned", "blocked")
            over = bool(self.as_of and _date(due) and due < self.as_of and live)
            won = self.decision.get(i)
            self.flags[i] = {"overdue": over, "approved-stated": bool(won and won[1].get("decision") == "approve")}

    def won_word(self, i):
        got = self.outcome.get(i)
        return got[1].get("outcome") if got else None

    def done(self, i):
        return i in self.items and i not in self.replaced and self.won_word(i) == "done"

    def pending(self, i):
        out = []
        for w in _strs(self.items[i].get("waits_for")):
            if w not in out and not self.done(w):
                out.append(w)
        return out

    def _state(self, i, rec):
        if i in self.replaced:
            return "superseded"
        word = self.won_word(i)
        if word == "done":
            return "done-stated"
        if word == "dropped":
            return "dropped-stated"
        return "blocked" if (word is not None or self.pending(i)) else "planned"

    def blocked_reason(self, i):
        got = self.outcome.get(i)
        if got is not None and self.state[i] == "blocked" and got[1].get("outcome") not in ("done", "dropped"):
            return f"{got[0]} says blocked (stated: a claim written in a file)"
        return None


def derive_states(path, as_of=None):
    """{item id: {"state": ..., "overdue": bool, "approved-stated": bool}} derived from the records alone. A folder that
    cannot be read raises FolderUnreadable; a bad as_of raises ValueError."""
    model = _Model(_Folder(path), as_of)
    return {i: {"state": model.state[i], **model.flags[i]} for i in model.items}


# ---- the plan, re-derived (design 3, 4, 5; decisions.md) ------------------------------------------------------------------

def _clamp(value, lo, hi, default):
    return min(hi, max(lo, value)) if _isint(value) else default


def _criteria(fold, criteria):
    if criteria is None:
        cid, rec = "default", dict(SHIPPED)
    elif _isstr(criteria):
        found = fold.get("criteria", criteria)
        if found is None:
            raise ValueError("criteria " + fold_line(criteria)[:20] + " is not stored")
        cid, rec = criteria, found
    elif isinstance(criteria, dict):
        cid, rec = (criteria.get("id") if _isstr(criteria.get("id")) else "custom"), criteria
    else:
        raise ValueError("criteria is neither an ID nor a table")
    out = {k: _clamp(rec.get(k), 0, 10, SHIPPED[k]) for k in ("w_impact", "w_urgency", "w_effort")}
    out.update({k: _clamp(rec.get(k), 1, 5, SHIPPED[k]) for k in ("default_impact", "default_urgency", "default_effort")})
    return cid, out


def _ref(entry):
    token, colon, rid = entry.partition(":")
    return (token, rid) if colon and TOKEN.match(token) and rid else None


def _objectives(rec):
    out = []
    for entry in _strs(rec.get("aligns")):
        ref = _ref(entry)
        if ref and ref[0] == "goals" and re.fullmatch(r"OBJ-\d{4,}", ref[1]) and ref[1] not in out:
            out.append(ref[1])
    return out


def _order(model, i, score):
    due = model.items[i].get("due")
    return (-score, not _date(due), due if _date(due) else "", _number(i), i)


def _text(rec, field):
    return rec.get(field) if _isstr(rec.get(field)) else None


def _row_due(rec, field="due"):
    return rec.get(field) if _date(rec.get(field)) else None


def derive_plan(path, criteria=None, as_of=None, catalogues=(), version=None):
    """The plan from the records alone: for every live (planned or blocked) item the ranking inputs as used, the score, the
    order (ready first, then blocked), the collection plan, the alignment map, the next steps and every gap, each with the
    design's exact wording. Returns the `plans-plan/1` keys (`version` only when given: the library's own is not known here, and the
    plan's hash is over it) and, beside them, `inputs`, `ready`, `blocked`.
    A folder that cannot be read raises FolderUnreadable; a criteria that is not stored or a bad as_of raises ValueError."""
    fold = _Folder(path)
    model = _Model(fold, as_of)
    cid, crit = _criteria(fold, criteria)
    snaps = _snapshots(list(catalogues), _Report())
    live = [i for i in model.items if model.state[i] in ("planned", "blocked")]
    inputs, scores, arith, defaulted = {}, {}, {}, {}
    for i in live:
        rec = model.items[i]
        used, dflt = {}, []
        for name in ("impact", "urgency", "effort"):
            own = rec.get(name)
            if _valid_input(own) and rec.get("by_model") is not True:
                used[name] = own
            else:
                used[name] = crit["default_" + name]
                dflt.append(name)
        inputs[i], defaulted[i] = used, dflt
        scores[i] = crit["w_impact"] * used["impact"] + crit["w_urgency"] * used["urgency"] - crit["w_effort"] * used["effort"]
        arith[i] = (f"{crit['w_impact']}×{used['impact']} + {crit['w_urgency']}×{used['urgency']} − "
                    f"{crit['w_effort']}×{used['effort']} = {scores[i]}")
    live.sort(key=lambda i: _order(model, i, scores[i]))
    ready = [i for i in live if model.state[i] == "planned"]
    blocked = [i for i in live if model.state[i] == "blocked"]
    ranked = ready + blocked

    def label(i):
        rec = model.items[i]
        return "suggested" if rec.get("by_model") is True else ("stated" if model.flags[i]["approved-stated"] else "draft")

    def flags(i):
        return sorted(k for k in FLAG_WORDS if model.flags[i][k])

    rows = []
    for i in ranked:
        rec = model.items[i]
        rows.append({"id": i, "title": _text(rec, "title") or "(no title)", "kind": "collection" if rec.get("kind") == "collection" else "work",
                     "score": scores[i], "arithmetic": arith[i], "state": model.state[i], "flags": flags(i),
                     "owner": _text(rec, "owner"), "due": _row_due(rec), "waits_for": model.pending(i),
                     "by_model": rec.get("by_model") is True, "label": label(i),
                     "blocked_reason": model.blocked_reason(i)})
    collection = sorted((i for i in live if model.items[i].get("kind") == "collection"),
                        key=lambda i: (not _date(model.items[i].get("collect_by")),
                                       model.items[i].get("collect_by") if _date(model.items[i].get("collect_by")) else "",
                                       _number(i), i))
    collection_rows = [{"id": i, "question": _text(model.items[i], "question"), "source": _text(model.items[i], "source"),
                        "collector": _text(model.items[i], "collector"), "collect_by": _row_due(model.items[i], "collect_by"),
                        "state": model.state[i], "flags": flags(i)} for i in collection]
    by_objective = {}
    for i in sorted(live, key=lambda i: (_number(i), i)):
        for obj in _objectives(model.items[i]):
            by_objective.setdefault(obj, []).append(i)
    alignment = [{"objective": o, "items": by_objective[o]} for o in sorted(by_objective, key=lambda o: (_number(o), o))]
    steps = [{"id": i, "owner": _text(model.items[i], "owner"), "due": _row_due(model.items[i]), "waits_for": model.pending(i),
              "state": model.state[i]} for i in ready]
    gaps = []
    for i in sorted(live, key=lambda i: (_number(i), i)):
        rec = model.items[i]
        mine = []
        if not _objectives(rec):
            mine.append("item aligns to no objective")
        if not (_isstr(rec.get("owner")) and rec["owner"].strip()):
            mine.append("item has no owner")
        if not _date(rec.get("due")):
            mine.append("item has no due date")
        if rec.get("kind") == "collection":
            for field, words in (("question", "question"), ("source", "source"), ("collector", "collector")):
                if not (_isstr(rec.get(field)) and rec[field].strip()):
                    mine.append(f"collection item has no {words}")
            if not _date(rec.get("collect_by")):
                mine.append("collection item has no collect_by date")
        mine += [g for g in dict.fromkeys(fold_line(n) for n in _strs(rec.get("gap_notes"))) if g not in mine]
        mine += [f"{n}: {inputs[i][n]} (default from criteria)" for n in defaulted[i]]
        mine += [f"waits_for names missing item {w}" for w in _strs(rec.get("waits_for")) if w not in model.items]
        gaps += [f"{i}: {m}" for m in dict.fromkeys(mine)]
        if model.as_of and model.flags[i]["overdue"]:
            gaps.append(f"item {i} is overdue (due {rec['due']} before as-of {model.as_of})")
    aligned = set(by_objective)
    asked = {_ref(model.items[i]["question"])[1] for i in live if model.items[i].get("kind") == "collection"
             and _isstr(model.items[i].get("question")) and _ref(model.items[i]["question"])
             and _ref(model.items[i]["question"])[0] == "asq"}
    for wanted, pattern, have, words in (("goals", r"OBJ-\d{4,}", aligned, "objective {} has no planned work"),
                                         ("asq", r"ASQ-\d{4,}", asked, "question {} has no collection item")):
        snap = snaps.get(wanted)
        if snap:
            gaps += [words.format(x) for x in sorted(snap["items"], key=lambda s: (_number(s), s))
                     if re.fullmatch(pattern, x) and x not in have]
    plan = {"schema": "plans-plan/1", "library": "plans", "as_of": model.as_of, "criteria_id": cid,
            "criteria_weights": {k: crit[k] for k in ("w_impact", "w_urgency", "w_effort")},
            "criteria_defaults": {k: crit[k] for k in ("default_impact", "default_urgency", "default_effort")},
            "ranked_items": rows, "collection_plan": collection_rows, "alignment_map": alignment, "next_steps": steps,
            "gaps": gaps}
    if version is not None:
        plan["version"] = version
    plan["plan_sha256"] = plan_hash(plan)
    plan["decisions"] = _plan_decisions(fold, plan["plan_sha256"])
    plan.update({"inputs": inputs, "ready": ready, "blocked": blocked})
    return plan


# ---- the checks over records ----------------------------------------------------------------------------------------------

def _walk(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, value


def _keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


def _generic(rep, file, rec, kind):
    for key in _keys(rec):
        if key in COMPUTED_KEYS:
            rep.hard("N13" if key == "trust_status" else "N08", file, f"holds a computed field `{key}`")
    for path, value in _walk(rec):
        if _isstr(value):
            if _hidden(value):
                rep.hard("N32", file, f"{path} holds a tab, a line feed, a control or a format character")
            elif fold_line(value, 10 ** 9) != value:
                rep.soft(file, f"{path} is not one folded line (family ruling 2)", "N17")
            if len(value) > TEXT_CAP:
                rep.hard("N16", file, f"{path} is longer than {TEXT_CAP} characters")
            if "[withheld:" in value:
                m = PLACEHOLDER.match(value)
                if not (m and m.group(1) in DANGER_CLASSES):
                    rep.soft(file, f"{path} imitates the placeholder of a withheld text (family ruling 3)", "N18")
        elif isinstance(value, float) and not (kind == "item" and path in ("impact", "urgency", "effort")):
            rep.hard("N37", file, f"{path} is a floating-point number (family ruling 1)")
    for key in rec:
        if key not in KEYS[kind] and key not in COMPUTED_KEYS:
            rep.soft(file, f"unknown key `{key}` (it changes no hash)")


def _shape(rep, file, rec, spec, required):
    for field, ok in spec.items():
        if field not in rec:
            if field in required:
                rep.soft(file, f"required field missing: {field}")
        elif not ok(rec[field]):
            rep.soft(file, f"`{field}` has the wrong type or shape: read as missing")


def _liststr(x):
    return isinstance(x, list) and all(_isstr(i) for i in x)


def _optstr(x):
    return x is None or _isstr(x)


def _hex(x):
    return _isstr(x) and bool(HEX64.match(x))


def _optdate(x):
    return x is None or _isstr(x)


def _catalogue_ok(x):
    return x is None or (isinstance(x, dict) and _isstr(x.get("library")) and _isstr(x.get("version"))
                         and _hex(x.get("content_sha256")))


def _rows_ok(x):
    """The one shape of a `reference_checks` row (design 2.6): {ref, checked, catalogue, item_sha256, reason}; a checked row
    holds the catalogue it was checked against and the item's hash."""
    return isinstance(x, list) and all(
        isinstance(r, dict) and _isstr(r.get("ref")) and isinstance(r.get("checked"), bool) and _catalogue_ok(r.get("catalogue"))
        and (r.get("item_sha256") is None or _hex(r["item_sha256"])) and (r.get("reason") is None or _isstr(r["reason"]))
        and (not r["checked"] or (r.get("catalogue") is not None and r.get("item_sha256") is not None)) for r in x)


def _check_hash(rep, file, rec, kind, code):
    if "content_hash" in rec and _record_hash(rec, kind) != rec["content_hash"]:
        rep.hard(code, file, "content_hash does not recompute from the stored keys (family ruling 1)")


def _dates(rep, file, rec, fields):
    for f in fields:
        v = rec.get(f)
        if _isstr(v) and not _date(v):
            rep.soft(file, f"`{f}` is not a date YYYY-MM-DD: read as missing", "N21")


def _caps(rep, file, rec, caps):
    for field, cap in caps:
        v = rec.get(field)
        if isinstance(v, list) and len(v) > cap:
            rep.soft(file, f"`{field}` holds more than {cap} entries: the design cuts and counts those", "N35")


ITEM_GAPS = {"kind not in the known list, kept as work", "title not stated", "item has no owner", "item aligns to no objective",
             "item has no due date", "collection item has no question", "collection item has no source",
             "collection item has no collector", "collection item has no collect_by date"}
GAP_PATTERNS = (r"(impact|urgency|effort) (out of range|is not an integer), treated as missing\Z", r"required field missing: [a-z_]+\Z",
                r"names no item of the [a-z0-9]+ catalogue\Z", r"\d+ unknown keys? ignored: ", r"names \d+ items of the [a-z0-9]+ catalogue: a person must choose\Z",
                r"stale: the item is no longer in the [a-z0-9]+ catalogue\Z", r"w_(impact|urgency|effort) out of range, clamped to \d+\Z")
DEFAULT_PATTERNS = (r"(impact|urgency|effort): [1-5] \(default from criteria\)\Z", r"references: not checked \(no catalogue for [a-z0-9]+\)\Z",
                    r"w_(impact|urgency|effort): \d+ \(default\)\Z", r"default_(impact|urgency|effort): [1-5] \(default\)\Z")


def _expected_item_gaps(rec):
    """The gap notes intake writes (design 2.4) that the stored record itself shows it needs."""
    out = set()
    if _isstr(rec.get("kind")) and rec["kind"] not in KNOWN_KINDS:
        out.add("kind not in the known list, kept as work")
    if not (_isstr(rec.get("title")) and rec["title"].strip()):
        out.add("title not stated")
    if not (_isstr(rec.get("owner")) and rec["owner"].strip()):
        out.add("item has no owner")
    if isinstance(rec.get("aligns"), list) and not rec["aligns"]:
        out.add("item aligns to no objective")
    for f in ("impact", "urgency", "effort"):
        if f in rec and rec[f] is not None and not _valid_input(rec[f]) and not isinstance(rec[f], float) and _isint(rec[f]):
            out.add(f"{f} out of range, treated as missing")
    if rec.get("kind") == "collection":
        for f, words in (("question", "question"), ("source", "source"), ("collector", "collector"), ("collect_by", "collect_by date")):
            if f in rec and not (_isstr(rec[f]) and rec[f].strip()):
                out.add(f"collection item has no {words}")
    for row in rec.get("reference_checks") if _rows_ok(rec.get("reference_checks")) else []:
        if not row["checked"] and _ref(row["ref"]) and _isstr(row.get("reason")) and row["reason"].startswith("names no item"):
            out.add(f"names no item of the {_ref(row['ref'])[0]} catalogue")
    return out


def _note_wording(rep, file, rec, expect_gaps, patterns_g, patterns_d, expect_defaults):
    notes = rec.get("gap_notes") if _liststr(rec.get("gap_notes")) else []
    defaults = rec.get("defaults") if _liststr(rec.get("defaults")) else []
    full = len(notes) >= GAP_CAP
    for n in notes:
        if n not in ITEM_GAPS and not any(re.match(p, n) for p in patterns_g):
            rep.soft(file, "a gap note whose wording the design does not give", "N31")
        elif n in ITEM_GAPS and n != "item has no due date" and n not in expect_gaps and file.startswith("items/"):
            rep.soft(file, f"gap note says something the record does not show: {n}", "N31")
    for n in sorted(expect_gaps):
        if n not in notes and not full:
            rep.soft(file, f"expected the gap note: {n}", "N31")
    for row in defaults:
        if not any(re.match(p, row) for p in patterns_d):
            rep.soft(file, "a defaults row in a wording the design does not give", "N31")
    seen = {}
    for row in defaults:
        m = re.match(r"(impact|urgency|effort|w_impact|w_urgency|w_effort|default_impact|default_urgency|default_effort): ", row)
        if m:
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
    for name, count in seen.items():
        if count > 1:
            rep.soft(file, f"two default rows for {name}", "N31")
    for name in expect_defaults:
        if name not in seen:
            rep.soft(file, f"expected a defaults row for {name}", "N31")
    for name in seen:
        if f"{name}: {rec.get(name)} (default)" in defaults:
            continue                  # a criteria value that is the default, said so (design 2.4)
        if name not in expect_defaults and name in ("impact", "urgency", "effort", "w_impact", "w_urgency", "w_effort",
                                                    "default_impact", "default_urgency", "default_effort"):
            rep.soft(file, f"a defaults row for {name}, which the record states", "N31")


def _check_items(fold, rep, snaps):
    for iid in fold.ids("item"):
        file, rec = fold.recs["item"][iid]
        _generic(rep, file, rec, "item")
        num = lambda x: x is None or (isinstance(x, (int, float)) and not isinstance(x, bool))
        _shape(rep, file, rec, {
            "kind": _isstr, "title": _isstr, "links": _liststr, "aligns": _liststr, "owner": _optstr, "due": _optdate,
            "waits_for": _liststr, "impact": num, "urgency": num, "effort": num, "impact_reason": _optstr,
            "urgency_reason": _optstr, "effort_reason": _optstr, "by_model": lambda x: isinstance(x, bool), "question": _optstr,
            "source": _optstr, "collector": _optstr, "collect_by": _optdate, "replaces": _optstr, "defaults": _liststr,
            "gap_notes": _liststr, "reference_checks": _rows_ok, "created": _isstr, "content_hash": _hex},
            {"kind", "title", "created", "content_hash"})
        _check_hash(rep, file, rec, "item", "N05")
        if _isstr(rec.get("kind")) and rec["kind"] not in KNOWN_KINDS:
            rep.soft(file, "kind is not work or collection: it is read as work", "N31")
        _dates(rep, file, rec, ("due", "collect_by", "created"))
        for f in ("impact", "urgency", "effort"):
            v = rec.get(f)
            if v is not None and f in rec and not _valid_input(v):
                rep.soft(file, f"`{f}` is out of range or not an integer: it is read as missing", "RANK")
        _caps(rep, file, rec, (("links", LINKS_CAP), ("aligns", ALIGNS_CAP), ("waits_for", WAITS_CAP), ("gap_notes", GAP_CAP)))
        for field in ("links", "aligns"):
            for entry in _strs(rec.get(field)):
                if not _ref(entry):
                    rep.soft(file, f"`{field}` entry `{fold_line(entry)[:30]}` is not <token>:<id>", "REF")
        for entry in _strs(rec.get("aligns")):
            ref = _ref(entry)
            if ref and not (ref[0] == "goals" and re.fullmatch(r"(OBJ|AUT)-\d{4,}", ref[1])):
                rep.soft(file, f"`aligns` entry `{fold_line(entry)[:30]}` is not goals:OBJ-NNNN or goals:AUT-NNNN", "REF")
        q = rec.get("question")
        if _isstr(q) and not re.fullmatch(r"asq:ASQ-\d{4,}", q):
            rep.soft(file, "question is not shaped asq:ASQ-NNNN", "REF")
        for entry in _strs(rec.get("waits_for")):
            if not re.fullmatch(r"PLN-\d{4,}", entry):
                rep.soft(file, f"`waits_for` entry `{fold_line(entry)[:30]}` is not a PLN id", "N42")
            elif entry not in fold.recs["item"]:
                rep.soft(file, f"waits_for names missing item {entry}", "N42")
        rep_ = rec.get("replaces")
        if _isstr(rep_):
            if rep_ == iid:
                rep.hard("N34", file, "replaces itself")
            elif rep_ not in fold.recs["item"]:
                rep.soft(file, f"replaces {fold_line(rep_)[:20]}, which is not a stored item", "N34")
        expect_defaults = [f for f in ("impact", "urgency", "effort") if f in rec and (rec[f] is None or not _valid_input(rec[f]))]
        _note_wording(rep, file, rec, _expected_item_gaps(rec), GAP_PATTERNS, DEFAULT_PATTERNS, expect_defaults)
        _reference_rows(rep, file, rec, snaps)
    _cycles(fold, rep, "item", "waits_for", "N41", "waits_for makes a cycle")
    _cycles(fold, rep, "item", "replaces", "N34", "replaces makes a cycle")


def _cycles(fold, rep, kind, field, code, message):
    graph = {}
    for rid in fold.ids(kind):
        value = fold.get(kind, rid).get(field)
        graph[rid] = [x for x in ([value] if _isstr(value) else _strs(value)) if x in fold.recs[kind]]
    for start in graph:
        seen, stack = set(), list(graph[start])
        while stack:
            cur = stack.pop()
            if cur == start:
                rep.hard(code, fold.recs[kind][start][0], message)
                break
            if cur not in seen:
                seen.add(cur)
                stack.extend(graph[cur])


def _snapshots(catalogues, rep):
    out = {}
    for n, c in enumerate(catalogues, 1):
        label = f"catalogue {n}"
        doc = c
        if not isinstance(c, dict):
            try:
                with open(c, "rb") as fh:
                    raw = fh.read(FILE_BYTES + 1)
                if len(raw) > FILE_BYTES:
                    raise ValueError
                doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_no_constant)
            except (OSError, ValueError, TypeError, RecursionError):
                rep.soft(label, "a snapshot that is not readable: counted as not supplied")
                continue
        if (not isinstance(doc, dict) or doc.get("schema") != "library-catalogue/1" or not _isstr(doc.get("library"))
                or not TOKEN.match(doc["library"]) or not isinstance(doc.get("items"), list)):
            rep.soft(label, "a snapshot that is not a library-catalogue/1 document: counted as not supplied")
            continue
        try:
            body = {k: v for k, v in doc.items() if k not in ("content_sha256", "taken")}
            if not (_isstr(doc.get("version")) and fold_line(doc["version"], 100) == doc["version"] and doc["version"].strip()
                    and _hex(doc.get("content_sha256")) and sha(body) == doc["content_sha256"]):
                raise ValueError
        except (ValueError, TypeError, RecursionError):
            rep.soft(label, "a snapshot that holds no one-line version or whose content_sha256 is not the hash of its content: "
                     "counted as not supplied")
            continue
        items, twice, skipped = {}, set(), 0
        for it in doc["items"][:SNAPSHOT_ITEMS_CAP]:
            ident = it.get("id") if isinstance(it, dict) else None
            if not (_isstr(ident) and re.fullmatch(r"[A-Za-z0-9._:@-]{1,100}", ident) and _hex(it.get("sha256"))):
                skipped += 1
            elif ident in items:
                twice.add(ident)
                skipped += 1
            else:
                items[ident] = it["sha256"]
        for ident in twice:           # an ID two items hold cannot be matched to one of them: neither is used
            del items[ident]
            skipped += 1
        if skipped:
            rep.soft(label, f"{skipped} items of a snapshot are not usable and were left out")
        if len(doc["items"]) > SNAPSHOT_ITEMS_CAP:
            rep.soft(label, "a snapshot longer than 20,000 items was cut")
        out.setdefault(doc["library"], {"version": doc.get("version"), "content_sha256": doc.get("content_sha256"), "items": items})
    return out


def _references(rec):
    refs = _strs(rec.get("links")) + _strs(rec.get("aligns"))
    if _isstr(rec.get("question")):
        refs.append(rec["question"])
    if _isstr(rec.get("source")) and rec["source"].startswith("path:"):
        refs.append(rec["source"])
    return [r for r in refs if _ref(r)]


def _reference_rows(rep, file, rec, snaps):
    rows = rec.get("reference_checks") if _rows_ok(rec.get("reference_checks")) else []
    refs = _references(rec)
    for row in rows:
        if row["ref"] not in refs:
            rep.soft(file, f"a reference row for `{fold_line(row['ref'])[:30]}`, which the record does not hold", "REF")
    for ref in refs:
        token, rid = _ref(ref)
        snap = snaps.get(token)
        if not snap:
            continue
        mine = [r for r in rows if r["ref"] == ref]
        if not mine:
            rep.soft(file, f"`{ref}` is not recorded as checked, but a {token} snapshot is supplied", "REF")
            continue
        row, hit = mine[0], rid in snap["items"]
        same = row.get("catalogue") is not None and row["catalogue"]["content_sha256"] == snap["content_sha256"]
        if hit and not row["checked"]:
            rep.soft(file, f"`{ref}` is recorded as unmatched, but the supplied {token} snapshot holds it", "REF")
        elif hit and row.get("item_sha256") is not None and row["item_sha256"] != snap["items"][rid]:
            if same:
                rep.hard("REF", file, f"`{ref}`: the sha256 recorded is not the item's in the snapshot it names")
            else:
                rep.soft(file, f"stale: the target content has changed since `{ref}` was checked", "STALE")
        elif not hit and row["checked"]:
            if same:
                rep.hard("REF", file, f"`{ref}` is recorded as checked, but the snapshot it names holds no such item")
            else:
                rep.soft(file, f"stale: the item is no longer in the {token} catalogue", "STALE")


def _check_criteria(fold, rep):
    for cid in fold.ids("criteria"):
        file, rec = fold.recs["criteria"][cid]
        _generic(rep, file, rec, "criteria")
        _shape(rep, file, rec, {"replaces": _optstr, "defaults": _liststr, "gap_notes": _liststr, "reference_checks": _rows_ok,
                                "created": _isstr, "content_hash": _hex}, {"created", "content_hash"})
        _check_hash(rep, file, rec, "criteria", "N06")
        _dates(rep, file, rec, ("created",))
        missing = []
        for f, lo, hi, default in (("w_impact", 0, 10, 3), ("w_urgency", 0, 10, 2), ("w_effort", 0, 10, 1),
                                   ("default_impact", 1, 5, 3), ("default_urgency", 1, 5, 3), ("default_effort", 1, 5, 3)):
            if f not in rec:
                missing.append(f)
            elif not (_isint(rec[f]) and lo <= rec[f] <= hi):
                rep.hard("CRIT", file, f"`{f}` is not an integer from {lo} to {hi}")
        _caps(rep, file, rec, (("gap_notes", GAP_CAP),))
        _replaces(fold, rep, "criteria", cid, file, rec)
        _note_wording(rep, file, rec, set(), GAP_PATTERNS, DEFAULT_PATTERNS, missing)
    _cycles(fold, rep, "criteria", "replaces", "N34", "replaces makes a cycle")


def _replaces(fold, rep, kind, rid, file, rec):
    target = rec.get("replaces")
    if _isstr(target):
        if target == rid:
            rep.hard("N34", file, "replaces itself")
        elif target not in fold.recs[kind]:
            rep.soft(file, f"replaces {fold_line(target)[:20]}, which is not a stored record", "N34")


def _absolute(text):
    return bool(re.match(r"(/|~|[A-Za-z]:[\\/]|file:|\\\\)", text))


def _check_outcomes(fold, rep, model):
    for oid in fold.ids("outcome"):
        file, rec = fold.recs["outcome"][oid]
        _generic(rep, file, rec, "outcome")
        _shape(rep, file, rec, {"item": _isstr, "item_sha256": lambda x: x is None or _hex(x), "outcome": _isstr, "by": _isstr, "date": _isstr,
                                "evidence": _liststr, "replaces": _optstr, "defaults": _liststr, "gap_notes": _liststr,
                                "reference_checks": _rows_ok, "created": _isstr, "content_hash": _hex},
               {"item", "outcome", "by", "date", "created", "content_hash"})
        _check_hash(rep, file, rec, "outcome", "N07")
        _dates(rep, file, rec, ("date", "created"))
        target = rec.get("item")
        if target not in model.items:
            rep.soft(file, f"outcome names missing item {fold_line(str(target))[:20]}: a gap, the record is kept (family ruling 4)", "OUTC")
        elif rec.get("item_sha256") != model.hash[target]:
            rep.soft(file, "stale: the outcome was written against a different version of the item", "STALE")
        if _isstr(rec.get("outcome")) and rec["outcome"] not in OUTCOME_WORDS:
            rep.soft(file, "outcome is not done, dropped or blocked: it is read as blocked", "N31")
        if not (_isstr(rec.get("by")) and rec["by"].strip()):
            rep.soft(file, "`by` is empty: nobody is named", "OUTC")
        for e in _strs(rec.get("evidence")):
            if _absolute(e):
                rep.hard("N33", file, "evidence holds an absolute path (hashes and locators only)")
        _caps(rep, file, rec, (("evidence", EVIDENCE_CAP), ("gap_notes", GAP_CAP)))
        _replaces(fold, rep, "outcome", oid, file, rec)
        _note_wording(rep, file, rec, set(), GAP_PATTERNS, DEFAULT_PATTERNS, [])
    _cycles(fold, rep, "outcome", "replaces", "N34", "replaces makes a cycle")


def _check_decisions(fold, rep, model):
    for did in fold.ids("decision"):
        file, rec = fold.recs["decision"][did]
        _generic(rep, file, rec, "decision")
        _shape(rep, file, rec, {"target": _isstr, "target_sha256": _hex, "decision": _isstr, "by": _isstr, "date": _isstr,
                                "reason": _optstr}, {"target", "target_sha256", "decision"})
        for f in ("by", "date"):
            if not (_isstr(rec.get(f)) and rec[f].strip()):
                rep.hard("N12", file, f"`{f}` is missing or empty: a decision names who decided and when")
        _dates(rep, file, rec, ("date",))
        target = rec.get("target")
        if not _isstr(target):
            rep.hard("N10", file, "names no record")
        elif re.fullmatch(r"PLN-\d{4,}", target):
            if target not in model.items:
                rep.hard("N10", file, f"names {target}, which is not a stored item")
            elif rec.get("target_sha256") != model.hash[target]:
                rep.soft(file, STALE_DECISION_NOTE, "N10")
        elif HEX64.match(target):
            if rec.get("target_sha256") != target:
                rep.soft(file, STALE_DECISION_NOTE, "N10")
        else:
            rep.hard("N10", file, "the target is neither one item (PLN-NNNN) nor a plan's hash")
        word = rec.get("decision")
        if _isstr(word) and word not in DECISION_WORDS:
            rep.soft(file, "decision is not approve or reject: it changes no state", "N31")
        if word == "reject" and not (_isstr(rec.get("reason")) and rec["reason"].strip()):
            rep.hard("N12", file, "a rejection without a reason")
        if word == "approve" and rec.get("reason") is not None:
            rep.soft(file, "an approval holds a reason (null for approve)", "N12")


def check_folder(path, catalogues=(), as_of=None, view=None):
    """Check a data folder: returns (problems, notes), each a sorted list of one-line texts. `catalogues` are
    library-catalogue/1 files (or parsed documents); with them a reference a record checked is compared with the snapshot.
    `view` (a mapping of `items/PLN-0001.json` to the text of that file) is the folder as it would be after a write: the disk is
    not read then. A folder that cannot be read raises FolderUnreadable; a bad as_of raises ValueError."""
    _asof(as_of)
    rep = _Report()
    fold = _Folder(path, rep, view)
    model = _Model(fold)
    snaps = _snapshots(list(catalogues), rep)
    _check_items(fold, rep, snaps)
    _check_criteria(fold, rep)
    _check_outcomes(fold, rep, model)
    _check_decisions(fold, rep, model)
    return sorted(rep.problems), sorted(rep.notes)


# ---- the checks over an answer --------------------------------------------------------------------------------------------

_CLOCK = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}|\b\d{1,2}:\d{2}:\d{2}\b")
_HOME = re.compile(r"(?<![\w.])/(?:hom" + r"e|Users|root)/\w")
_ERROR_CODES = ("unknown-id", "unknown-section", "unknown-kind", "bad-input", "unknown-argument", "rejected", "incomplete",
                "not-built", "too-large", "rate-limited", "internal", "duplicate-id", "hard-problem", "unreadable")


def _strings(value, skip=()):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in skip:
                yield from _strings(v, skip)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v, skip)


def _dicts(value):
    if isinstance(value, dict):
        yield value
        for v in value.values():
            yield from _dicts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _dicts(v)


def _load(document, what):
    if isinstance(document, (str, bytes)):
        try:
            return json.loads(document, object_pairs_hook=_pairs, parse_constant=_no_constant), None
        except (ValueError, RecursionError) as e:
            return None, f"N27 the {what} is not JSON: {fold_line(str(e))[:80]}"
    return document, None


def check_answer(document, path, as_of=None, catalogues=()):
    """Problems in one `library-answer/1` document (a parsed object or its JSON text) against the folder it was made from.
    `as_of` is the date the answer was made with (None: without one). A folder that cannot be read raises FolderUnreadable."""
    document, err = _load(document, "answer")
    if err:
        return [err]
    if not isinstance(document, dict):
        return ["N27 the answer is not an object"]
    problems = []
    add = problems.append
    as_of = _asof(as_of)
    for key, ok in (("schema", lambda x: x == "library-answer/1"), ("library", lambda x: _isstr(x) and bool(x)),
                    ("version", lambda x: _isstr(x) and bool(x)), ("command", lambda x: _isstr(x) and bool(x)),
                    ("ok", lambda x: isinstance(x, bool)), ("private", lambda x: isinstance(x, bool)),
                    ("notes", lambda x: isinstance(x, list) and all(_isstr(i) for i in x)),
                    ("cut", lambda x: isinstance(x, bool))):
        if key not in document:
            add(f"N27 the envelope lacks `{key}`")
        elif not ok(document[key]):
            add(f"N27 `{key}` has the wrong type or value")
    notes = [n for n in document["notes"] if _isstr(n)] if isinstance(document.get("notes"), list) else []
    data = document.get("data")
    if document.get("ok") is True:
        if not isinstance(data, dict):
            add("N27 an answer with ok true has no `data` object")
        if "error" in document:
            add("N27 an answer with ok true holds an `error`")
    elif document.get("ok") is False:
        err = document.get("error")
        if not isinstance(err, dict) or not _isstr(err.get("code")) or not _isstr(err.get("message")):
            add("N28 an answer with ok false has no `error` with a code and a message")
        elif err["code"] not in _ERROR_CODES:
            add(f"N28 the error code `{fold_line(err['code'])[:30]}` is not one of the contract's")
        if "data" in document:
            add("N27 an answer with ok false holds `data`")
    more = data.get("more") if isinstance(data, dict) else None
    if document.get("cut") is True and document.get("ok") is True and not (_isint(more) and more >= 1):
        add("N29 cut is true but data.more does not count what was left out")
    if document.get("cut") is False and _isint(more) and more > 0:
        add("N35 data.more counts left-out entries but cut is false")
    if document.get("cut") is False and any(n.lower().startswith("cut:") for n in notes):
        add("N35 a note says something was cut but cut is false")
    fold = _Folder(path)
    model = _Model(fold, as_of)
    stated = False
    for d in _dicts(document if document.get("ok") is not False else {}):
        did = d.get("id")
        val = d.get("state")
        if _isstr(val) and (_isstr(did) and did in model.items or val in ("approved", "rejected", "done", "dropped")):
            if val in ("approved", "rejected", "done", "dropped"):
                add(f"N11 the reserved word `{val}` is shown as a state (only the -stated words are built)")
            elif val not in STATE_WORDS:
                add(f"N09 {did} is shown with the state `{fold_line(val)[:30]}`, which is not one the design gives")
            elif model.state[did] != val:
                add(f"N09 {did} is shown as {val}, derived {model.state[did]}")
            if val in ("done-stated", "dropped-stated"):
                stated = True
        if _isstr(did) and did in model.items:
            shown = d.get("flags")
            if isinstance(shown, dict):
                shown = [k for k, v in shown.items() if v is True]
            for flag in FLAG_WORDS:
                direct = d.get(flag)
                has = (flag in shown) if isinstance(shown, list) else (direct if isinstance(direct, bool) else None)
                if has is not None and has != model.flags[did][flag]:
                    add(f"N09 {did} shows the flag {flag} as {has}, derived {model.flags[did][flag]}")
                if has and flag == "approved-stated":
                    stated = True
            if isinstance(shown, list):
                for flag in shown:
                    if flag not in FLAG_WORDS:
                        add(f"N09 {did} shows a flag `{fold_line(str(flag))[:30]}`, which is not one the design gives")
        for key in ("trust_status", "trust"):
            tv = d.get(key)
            word = tv.get("status") if isinstance(tv, dict) else tv
            if _isstr(word) and word in ("reviewed", "tested"):
                add(f"N13 trust is shown as {word}, which no data file can make")
            elif _isstr(word) and key == "trust_status" and word not in TRUST_WORDS:
                add("N13 a trust word that is not one of skeleton, drafted, reviewed, tested")
        if _isstr(d.get("decision")) and "target_sha256" in d:
            stated = True
            target = d.get("target")
            if target in model.items and d.get("target_sha256") != model.hash[target]:
                if not any("stale" in n.lower() for n in notes):
                    add("N25 a decision that does not match its record is shown without a stale note")
        if _isstr(d.get("outcome")) and "item_sha256" in d:
            stated = True
    if stated and not any("stated" in n for n in notes):
        add('N11 a stated outcome or decision is shown without the word "stated" in the notes')
    if (document.get("ok") is True and document.get("command") in ("plan", "gaps", "list", "get") and as_of is None
            and not (document.get("command") == "get" and isinstance(data, dict) and data.get("kind") != "item")
            and not any("as-of" in n.lower() or "as_of" in n.lower() for n in notes)):
        add("N47 without an as-of date the answer does not say in its notes that dates were not judged")
    names = set()
    try:
        names = {x for x in (getpass.getuser(), platform.node()) if len(x) >= 4}
    except (OSError, KeyError, ImportError):
        pass
    where = [os.path.abspath(path), str(path), os.path.dirname(os.path.abspath(path)), os.getcwd(),
             os.path.expanduser("~"), tempfile.gettempdir()]
    body = data.get("text") if isinstance(data, dict) and _isstr(data.get("text")) else None
    for t in _strings(document):
        if _hidden(t, allow_newline=(t is body)):
            add("N32 a text holds a control or format character")
        if "Traceback (most recent call last)" in t:
            add("N19 a traceback is in the answer")
        if any(len(w) > 1 and w in t for w in where) or _HOME.search(t):
            add("N33 a text names a path")
        if _CLOCK.search(t):
            add("N33 a text names a clock time")
        for n in names:
            if re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", t, re.I):
                add("N33 a text names the user or the host")
        for m in re.finditer(r"\[withheld: ([^\]]*)\]", t):
            if m.group(1) not in DANGER_CLASSES:
                add("N18 a withheld placeholder names no class of the design")
    if any("[withheld:" in t for t in _strings(data) if t not in notes) and not any("withheld" in n for n in notes):
        add("N18 text was withheld but the notes do not say which field")
    return sorted(set(problems))


# ---- the checks over a printed plan ---------------------------------------------------------------------------------------

def _same(shown, derived):
    """A text the danger screen withheld is shown as its placeholder: that is not a mismatch."""
    if shown == derived:
        return True
    return _isstr(shown) and bool(PLACEHOLDER.match(shown)) and PLACEHOLDER.match(shown).group(1) in DANGER_CLASSES


def _rowdiff(shown, derived, keys, textual=("title", "owner", "question", "source", "collector")):
    return [k for k in keys if not (_same(shown.get(k), derived.get(k)) if k in textual else shown.get(k) == derived.get(k)
                                    and type(shown.get(k)) is type(derived.get(k)))]


def _plan_decisions(fold, digest):
    """The stored decisions on a printed plan: bound to the hash (target and target_sha256), one counting (later date, then
    higher number)."""
    found = []
    for did in fold.ids("decision"):
        rec = fold.get("decision", did)
        if rec.get("target") == digest == rec.get("target_sha256") and rec.get("decision") in DECISION_WORDS:
            found.append((_key(rec, did), did, rec))
    best = max(found, default=None, key=lambda t: t[0])
    return [{"id": did, "decision": rec["decision"], "by": fold_line(rec["by"]) if _isstr(rec.get("by")) else None,
             "date": rec.get("date"), "counts": best is not None and did == best[1],
             "reason": fold_line(rec["reason"]) if _isstr(rec.get("reason")) and rec["reason"].strip() else None}
            for _, did, rec in found]


def check_plan(document, path, criteria=None, as_of=None, catalogues=()):
    """Problems in one `plans-plan/1` document (or an answer holding it as `data`) against the records: every score and its
    arithmetic, the order, the ready before the blocked, the suggested inputs, the live items only, every gap, the collection
    plan, the alignment map, the next steps and the plan's own hash. A folder that cannot be read raises FolderUnreadable;
    a criteria that is not stored raises ValueError."""
    document, err = _load(document, "plan")
    if err:
        return [err.replace("N27", "N43")]
    if isinstance(document, dict) and document.get("schema") == "library-answer/1" and isinstance(document.get("data"), dict):
        document = document["data"]
    if not isinstance(document, dict):
        return ["N43 the plan is not an object"]
    problems = []
    add = problems.append
    want = derive_plan(path, criteria, as_of, catalogues)
    fold = _Folder(path)
    model = _Model(fold, as_of)
    if document.get("schema") != "plans-plan/1":
        add("N43 the schema is not plans-plan/1")
    if document.get("library") != "plans":
        add("N27 the library is not plans")
    for key in PLAN_KEYS:
        if key not in document:
            add(f"N27 the plan lacks `{key}`")
    if document.get("criteria_defaults") != want["criteria_defaults"]:
        add("N43 criteria_defaults are not the defaults of the criteria used")
    if document.get("as_of") != want["as_of"]:
        add(f"N47 as_of is {document.get('as_of')!r}, derived {want['as_of']!r}")
    if document.get("criteria_id") != want["criteria_id"]:
        add(f"N43 criteria_id is {document.get('criteria_id')!r}, derived {want['criteria_id']!r}")
    if document.get("criteria_weights") != want["criteria_weights"]:
        add("N43 criteria_weights are not the weights of the criteria used")
    shown = document.get("ranked_items")
    if not isinstance(shown, list) or not all(isinstance(r, dict) for r in shown):
        add("N44 ranked_items is not a list of tables")
        shown = []
    derived = {r["id"]: r for r in want["ranked_items"]}
    shown_ids = [r.get("id") for r in shown]
    if len(set(map(str, shown_ids))) != len(shown_ids):
        add("N44 an item is ranked twice")
    for r in shown:
        i = r.get("id")
        if i not in derived:
            if i in model.items:
                add(f"N09 {i} is {model.state[i]} and is not ranked")
            else:
                add(f"N09 {fold_line(str(i))[:20]} is ranked but is no stored item")
            continue
        d = derived[i]
        for k in ROW_KEYS:
            if k not in r:
                add(f"N27 the row of {i} lacks `{k}`")
        for k in _rowdiff(r, d, ROW_KEYS):
            if k == "arithmetic" and d["by_model"]:
                add(f"N48 {i} has suggested inputs and is not ranked with the defaults of the criteria")
            elif k == "arithmetic":
                add(f"N43 the arithmetic of {i} is not its derived arithmetic ({d['arithmetic']})")
            elif k == "score":
                add(f"N43 the score of {i} is {r.get('score')!r}, derived {d['score']}")
            elif k == "state":
                add(f"N09 {i} is shown as {r.get('state')!r}, derived {d['state']}")
            elif k == "label":
                add(f"N38 {i} is labelled {r.get('label')!r}, derived {d['label']}")
            elif k == "waits_for":
                add(f"N45 {i} shows what it waits for as {r.get('waits_for')!r}, derived {d['waits_for']}")
            else:
                add(f"N09 `{k}` of {i} is {r.get(k)!r}, derived {d[k]!r}")
    for i in derived:
        if i not in shown_ids:
            add(f"N44 {i} is live but not ranked")
    if set(shown_ids) == set(derived) and len(shown_ids) == len(derived):
        if shown_ids != list(derived):
            if want["blocked"] and any(shown_ids.index(b) < shown_ids.index(r) for b in want["blocked"] for r in want["ready"]):
                add("N45 a blocked item is listed before a ready one")
            elif [i for i in shown_ids if i in want["ready"]] != want["ready"] or [i for i in shown_ids if i in want["blocked"]] != want["blocked"]:
                add("N44 the order is not score descending, then earlier due (null last), then lower ID")
    for field, keys in (("collection_plan", COLLECTION_KEYS), ("next_steps", STEP_KEYS)):
        got = document.get(field)
        ref = want[field]
        if not isinstance(got, list) or not all(isinstance(r, dict) for r in got):
            add(f"N43 {field} is not a list of tables")
        elif [r.get("id") for r in got] != [r["id"] for r in ref]:
            add(f"N43 {field} does not list the derived items in the derived order")
        else:
            for r, d in zip(got, ref):
                for k in _rowdiff(r, d, keys):
                    add(f"N43 `{k}` of {d['id']} in {field} is {r.get(k)!r}, derived {d[k]!r}")
    if document.get("alignment_map") != want["alignment_map"]:
        add("N43 the alignment map is not the derived one (objectives by ID, their live items by ID)")
    gaps = document.get("gaps")
    if not isinstance(gaps, list) or not all(_isstr(g) for g in gaps):
        add("N16 gaps is not a list of texts")
    else:
        for g in gaps:
            if _hidden(g) or len(g) > TEXT_CAP:
                add("N16 a gap is not a single printable line")
        def alike(g, w):             # a note a person wrote may be shown as its placeholder, under the same item
            pre = re.match(r"(PLN-\d+: )?", g).group(0)
            return g == w or (w.startswith(pre) and _same(g[len(pre):], w[len(pre):]))
        if not (len(gaps) == len(want["gaps"]) and all(alike(g, w) for g, w in zip(gaps, want["gaps"]))):
            for g in want["gaps"]:
                if not any(alike(x, g) for x in gaps):
                    add(f"N43 a gap is not listed: {g}")
            for g in gaps:
                if not any(alike(g, x) for x in want["gaps"]):
                    add(f"N43 a gap is listed that the records do not give: {fold_line(g)[:80]}")
            if not any(p.startswith("N43 a gap") for p in problems):
                add("N43 the gaps are not in the derived order")
    try:
        digest = plan_hash(document)
    except (ValueError, TypeError, RecursionError):
        digest = None
        add("N37 the plan cannot be hashed")
    if digest is not None and document.get("plan_sha256") != digest:
        add("N37 plan_sha256 does not recompute from the keys of the plan (every defined key but plan_sha256 and decisions)")
    got = document.get("decisions")
    if not isinstance(got, list) or not all(isinstance(r, dict) for r in got):
        add("N10 decisions is not a list of tables")
    elif digest is not None:
        wanted = _plan_decisions(fold, document.get("plan_sha256"))
        if [r.get("id") for r in got] != [r["id"] for r in wanted]:
            add("N10 the decisions shown are not the stored decisions bound to this plan's hash")
        else:
            for r, d in zip(got, wanted):
                for k in _rowdiff(r, d, DECISION_ROW_KEYS, textual=("by", "reason")):
                    add(f"N10 `{k}` of {d['id']} in decisions is {r.get(k)!r}, derived {d[k]!r}")
    for t in _strings(document):
        if _hidden(t) or _CLOCK.search(t) or _HOME.search(t):
            add("N33 a text of the plan holds a control or format character, a clock time or a path")
    return sorted(set(problems))


# ---- the command line -----------------------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m planslib.lint", add_help=True,
                                     description="Check a PLANS data folder against the design's invariants.")
    parser.add_argument("--data", required=True, metavar="DIR")
    parser.add_argument("--catalogue", action="append", default=[], metavar="FILE")
    parser.add_argument("--as-of", dest="as_of", default=None, metavar="D")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    try:
        problems, notes = check_folder(args.data, args.catalogue, args.as_of)
    except (FolderUnreadable, ValueError) as e:
        out = {"ok": False, "error": "the data folder cannot be read: " + str(e), "problems": [], "notes": []}
        print(json.dumps(out, sort_keys=True) if args.json else "cannot read the data folder: " + str(e))
        return 2
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, "notes": notes}, sort_keys=True, indent=1))
    else:
        for line in problems:
            print("problem: " + line)
        for line in notes:
            print("note: " + line)
        print(f"{len(problems)} problems, {len(notes)} notes")
    return 1 if problems else (3 if notes else 0)


if __name__ == "__main__":
    sys.exit(main())
