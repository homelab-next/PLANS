"""Deliberate breaks, each of which the independent checker (lint.py) must refuse.

A STORED break is one change made by hand to a COPY of a data folder (a record edited, a field added, a file made): the library
never makes one, a person with an editor can. `apply(root, name)` makes it and returns the codes of the problems the checker is
expected to give (any one of them), or None when the folder has nothing the break needs (it is not counted). A NOTED break is one
the design leaves to a note (a stale outcome, a gap): the checker must give a new note and no new problem.

A PLAN break is one change made to a printed `plans-plan/1`: a score, a line of arithmetic, the order, a row, a gap, the hash.
`apply_plan(plan, name, states)` makes it in place and returns the codes expected (any one of them), or None when the plan has
nothing the break needs. `lint.check_plan` must refuse each one.
"""

import copy
import json
import os

from . import lint


def _files(root, folder):
    base = os.path.join(root, folder)
    if not os.path.isdir(base):
        return []
    return [os.path.join(base, n) for n in sorted(os.listdir(base)) if n.endswith(".json")]


def _load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _save(path, rec):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(rec, handle, indent=1, sort_keys=True, ensure_ascii=False)


def _seal(rec, kind):
    rec.pop("content_hash", None)
    rec["content_hash"] = lint.record_hash(rec, kind)


def _records(root, folder):
    return [(path, _load(path)) for path in _files(root, folder)]


def _edit(root, folder, kind, change, codes, reseal=True, need=None):
    """Apply `change` to the first record of the folder `need` accepts; its codes, or None."""
    for path, rec in _records(root, folder):
        if need is None or need(rec):
            change(rec)
            if reseal and kind:
                _seal(rec, kind)
            _save(path, rec)
            return codes
    return None


def _new_decision(root, **fields):
    """A decision file under the next DEC number: on the first item, with the fields given (None removes one)."""
    items = _records(root, "items")
    if not items:
        return False
    number = max([int(os.path.basename(p)[4:-5]) for p in _files(root, "decisions")] or [0]) + 1
    ident = f"DEC-{number:04d}"
    rec = {"schema": "plans-decision/1", "id": ident, "target": items[0][1]["id"],
           "target_sha256": lint.sha({k: v for k, v in items[0][1].items() if k in lint.ITEM_KEYS}),
           "decision": "approve", "by": "Reviewer One", "date": "2026-01-05", "reason": None}
    rec.update(fields)
    rec = {k: v for k, v in rec.items() if v is not None or k == "reason"}
    os.makedirs(os.path.join(root, "decisions"), exist_ok=True)
    _save(os.path.join(root, "decisions", ident + ".json"), rec)
    return True


def _item(change, codes, need=None):
    return lambda root: _edit(root, "items", "item", change, codes, need=need)


def _put(key, value):
    return lambda rec: rec.__setitem__(key, value)


def _hash_flipped(rec):
    h = rec["content_hash"]
    rec["content_hash"] = ("0" if h[0] != "0" else "1") + h[1:]


def _decision_naming_a_missing_item(root):
    return ("N10",) if _new_decision(root, target="PLN-9999") else None


def _decision_without_who(root):
    return ("N12",) if _new_decision(root, by=None) else None


def _reject_without_a_reason(root):
    return ("N12",) if _new_decision(root, decision="reject", reason=None) else None


def _id_not_the_file_name(root):
    return _edit(root, "items", None, _put("id", "PLN-9876"), ("N01",))


def _a_second_file_with_one_id(root):
    items = _records(root, "items")
    if not items:
        return None
    _save(os.path.join(root, "items", "PLN-9000.json"), items[0][1])
    return ("N01", "N36")


def _not_json(root):
    os.makedirs(os.path.join(root, "items"), exist_ok=True)
    with open(os.path.join(root, "items", "PLN-9001.json"), "w", encoding="utf-8") as handle:
        handle.write("{")
    return ("FILE",)


def _weight_out_of_range(root):
    if _edit(root, "criteria", "criteria", _put("w_impact", 99), ("CRIT",)):
        return ("CRIT",)
    rec = {"schema": "plans-criteria/1", "id": "CRT-9000", "w_impact": 99, "w_urgency": 2, "w_effort": 1, "default_impact": 3,
           "default_urgency": 3, "default_effort": 3, "replaces": None, "defaults": [], "gap_notes": [],
           "reference_checks": [], "created": "2026-01-01"}
    _seal(rec, "criteria")
    os.makedirs(os.path.join(root, "criteria"), exist_ok=True)
    _save(os.path.join(root, "criteria", "CRT-9000.json"), rec)
    return ("CRIT",)


def _outcome_naming_a_missing_item(root):
    rec = {"schema": "plans-outcome/1", "id": "OUT-9000", "item": "PLN-9999", "item_sha256": None, "outcome": "done",
           "by": "Analyst", "date": "2026-01-05", "evidence": [], "replaces": None, "defaults": [], "gap_notes": [],
           "reference_checks": [], "created": "2026-01-05"}
    _seal(rec, "outcome")
    os.makedirs(os.path.join(root, "outcomes"), exist_ok=True)
    _save(os.path.join(root, "outcomes", "OUT-9000.json"), rec)
    return ("outcome names missing item",)


def _has_outcome(root):
    return lambda rec: any(o.get("item") == rec["id"] for _, o in _records(root, "outcomes"))


def _has_decision(root):
    return lambda rec: any(d.get("target") == rec["id"] for _, d in _records(root, "decisions"))


def _changed_after_an_outcome(root):
    return _edit(root, "items", "item", _put("title", "Changed after the outcome was written"), ("stale",),
                 need=_has_outcome(root))


def _changed_after_a_decision(root):
    return _edit(root, "items", "item", _put("title", "Changed after the decision was written"), ("stale",),
                 need=_has_decision(root))


STORED = {
    "an item hash that does not recompute": lambda root: _edit(root, "items", None, _hash_flipped, ("N05",)),
    "an outcome hash that does not recompute": lambda root: _edit(root, "outcomes", None, _hash_flipped, ("N07",)),
    "a criteria hash that does not recompute": lambda root: _edit(root, "criteria", None, _hash_flipped, ("N06",)),
    "a stored state": _item(_put("state", "done-stated"), ("N08",)),
    "a stored score": _item(_put("score", 99), ("N08",)),
    "a stored rank": _item(_put("rank", 1), ("N08",)),
    "a stored blocked": _item(_put("blocked", False), ("N08",)),
    "a stored overdue": _item(_put("overdue", True), ("N08",)),
    "a stored trust_status": _item(_put("trust_status", "tested"), ("N13",)),
    "a decision naming a missing item": _decision_naming_a_missing_item,
    "a decision without who": _decision_without_who,
    "a reject without a reason": _reject_without_a_reason,
    "an item that waits for itself": lambda root: _edit(root, "items", "item", lambda r: r.__setitem__("waits_for", [r["id"]]), ("N41",)),
    "an item that replaces itself": lambda root: _edit(root, "items", "item", lambda r: r.__setitem__("replaces", r["id"]), ("N34",)),
    "a floating-point number": _item(_put("impact_reason", 1.5), ("N37",)),
    "a control character in a title": _item(_put("title", "a\x07b"), ("N32",)),
    "a text over 1000 characters": _item(_put("title", "x" * 1001), ("N16",)),
    "an id that is not the file name": _id_not_the_file_name,
    "a second file with one id": _a_second_file_with_one_id,
    "a schema that is not the kind's": _item(_put("schema", "plans-item/2"), ("SCHEMA",), None),
    "a file that is not JSON": _not_json,
    "a weight out of range": _weight_out_of_range,
    "an absolute path in evidence": lambda root: _edit(root, "outcomes", "outcome", _put("evidence", ["/etc/passwd"]), ("N33",)),
}


def _noted_item(change, text, need=None):
    return lambda root: _edit(root, "items", "item", change, (text,), need=need)


NOTED = {
    "an outcome naming a missing item": _outcome_naming_a_missing_item,
    "an item changed after its outcome": _changed_after_an_outcome,
    "an item changed after its decision": _changed_after_a_decision,
    "a waits_for naming a missing item": _noted_item(lambda r: r.__setitem__("waits_for", ["PLN-9999"]), "waits_for names missing item"),
    "a key the schema does not define": _noted_item(lambda r: r.__setitem__("colour", "red"), "unknown key"),
    "a gap note the design does not word": _noted_item(lambda r: r["gap_notes"].append("something is off"), "wording the design"),
}


def apply(root, name):
    """Make the stored or noted break `name` in the folder `root`; the codes (or words of the note) expected, or None."""
    return (STORED.get(name) or NOTED[name])(root)


# ---- breaks of a printed plan -------------------------------------------------------------------------------------------

def _rows(plan):
    return plan.get("ranked_items") or []


def _row(change, codes, need=lambda plan: bool(_rows(plan))):
    def make(plan, states):
        if not need(plan):
            return None
        change(_rows(plan)[0])
        return codes
    return make


def _swapped(plan, states):
    rows = _rows(plan)
    if len(rows) < 2:
        return None
    rows[0], rows[1] = rows[1], rows[0]
    return ("N44", "N45")


def _blocked_among_the_ready(plan, states):
    rows = _rows(plan)
    blocked = [r for r in rows if r.get("state") == "blocked"]
    ready = [r for r in rows if r.get("state") == "planned"]
    if not blocked or not ready:
        return None
    rows.remove(blocked[0])
    rows.insert(0, blocked[0])
    return ("N45", "N44")


def _a_dead_item_ranked(plan, states):
    dead = [i for i, s in states.items() if s["state"] in ("done-stated", "dropped-stated", "superseded")]
    if not dead or not _rows(plan):
        return None
    row = copy.deepcopy(_rows(plan)[0])
    row["id"] = dead[0]
    _rows(plan).append(row)
    return ("N09",)


def _a_row_for_no_item(plan, states):
    if not _rows(plan):
        return None
    row = copy.deepcopy(_rows(plan)[0])
    row["id"] = "PLN-9999"
    _rows(plan).append(row)
    return ("N09",)


def _suggested_ranked_with_its_inputs(plan, states):
    rows = [r for r in _rows(plan) if r.get("by_model")]
    if not rows:
        return None
    rows[0]["score"] = rows[0]["score"] + 7
    rows[0]["arithmetic"] = rows[0]["arithmetic"].replace("3×3", "3×5", 1)
    return ("N48", "N43")


def _suggested_label_removed(plan, states):
    rows = [r for r in _rows(plan) if r.get("by_model")]
    if not rows:
        return None
    rows[0]["label"] = "draft"
    return ("N38",)


def _a_gap_removed(plan, states):
    if not plan.get("gaps"):
        return None
    plan["gaps"].pop(0)
    return ("N43",)


def _a_gap_invented(plan, states):
    plan["gaps"].append("PLN-0001: item has no friends")
    return ("N43",)


def _a_list_row_removed(field):
    def make(plan, states):
        if not plan.get(field):
            return None
        plan[field].pop(0)
        return ("N43",)
    return make


def _key(key, value, codes):
    def make(plan, states):
        plan[key] = value(plan) if callable(value) else value
        return codes
    return make


PLAN = {
    "one score changed": _row(lambda r: r.__setitem__("score", r["score"] + 1), ("N43",)),
    "the arithmetic text changed": _row(lambda r: r.__setitem__("arithmetic", r["arithmetic"] + " (rounded)"), ("N43", "N48")),
    "two items swapped": _swapped,
    "a blocked item moved among the ready ones": _blocked_among_the_ready,
    "a done, dropped or superseded item ranked": _a_dead_item_ranked,
    "a row for an item that is not stored": _a_row_for_no_item,
    "a suggested item ranked with its own inputs": _suggested_ranked_with_its_inputs,
    "the suggested label removed": _suggested_label_removed,
    "a state changed": _row(lambda r: r.__setitem__("state", "done-stated"), ("N09",)),
    "a flag invented": _row(lambda r: r.__setitem__("flags", ["overdue", "approved-stated"]), ("N09",)),
    "a title changed": _row(lambda r: r.__setitem__("title", "an invented different title"), ("N09",)),
    "what an item waits for changed": _row(lambda r: r.__setitem__("waits_for", ["PLN-9999"]), ("N45",)),
    "a gap removed": _a_gap_removed,
    "a gap invented": _a_gap_invented,
    "a collection row removed": _a_list_row_removed("collection_plan"),
    "an alignment row removed": _a_list_row_removed("alignment_map"),
    "a next step removed": _a_list_row_removed("next_steps"),
    "the plan hash changed": _key("plan_sha256", "7" * 64, ("N37",)),
    "the criteria weights changed": _key("criteria_weights", {"w_impact": 9, "w_urgency": 9, "w_effort": 9}, ("N43",)),
    "the as-of date changed": _key("as_of", "1999-01-01", ("N47",)),
    "the ranked list emptied": _key("ranked_items", [], ("N44",)),
}


def apply_plan(plan, name, states):
    """Make the plan break `name` in `plan` (in place); the codes expected, or None when the plan has nothing it needs."""
    return PLAN[name](plan, states)
