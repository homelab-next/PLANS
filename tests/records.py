"""Stored records for the tests, made as the library would store them: every field of the schema, the hashes that recompute.
Built here (not by `plans add`) so a test can make exactly the folder it needs, odd or damaged ones too."""

import json
from pathlib import Path

from planslib.model import KINDS
from planslib.store import hashes

FOLDER = {kind: folder for kind, (folder, _, _) in KINDS.items()}


def make(of, number, seal=True, **over):
    kind = of
    schema, prefix = KINDS[kind][1], KINDS[kind][2]
    base = {
        "item": {"kind": "work", "title": f"Item {number}", "links": [], "aligns": ["goals:OBJ-0001"], "owner": "Analyst",
                 "due": None, "waits_for": [], "impact": None, "urgency": None, "effort": None, "impact_reason": None,
                 "urgency_reason": None, "effort_reason": None, "by_model": False, "question": None, "source": None,
                 "collector": None, "collect_by": None, "replaces": None, "reference_checks": [], "defaults": [],
                 "gap_notes": [], "created": "2026-01-02", "content_hash": ""},
        "criteria": {"w_impact": 3, "w_urgency": 2, "w_effort": 1, "default_impact": 3, "default_urgency": 3,
                     "default_effort": 3, "replaces": None, "defaults": [], "gap_notes": [], "created": "2026-01-02",
                     "content_hash": ""},
        "outcome": {"item": "PLN-0001", "item_sha256": None, "outcome": "done", "by": "Analyst", "date": "2026-02-01",
                    "evidence": [], "replaces": None, "defaults": [], "gap_notes": [], "created": "2026-02-02",
                    "content_hash": ""},
        "decision": {"target": "PLN-0001", "target_sha256": "0" * 64, "decision": "approve", "by": "Reviewer One",
                     "date": "2026-02-03", "reason": None},
    }[kind]
    record = {"schema": schema, "id": f"{prefix}-{number:04d}", **base, **over}
    if kind != "decision" and seal and "content_hash" not in over:
        record["content_hash"] = hashes(kind, record)[0]
    return record


def item(number, **over):
    return make("item", number, **over)


def criteria(number, **over):
    return make("criteria", number, **over)


def outcome(number, **over):
    return make("outcome", number, **over)


def decision(number, **over):
    return make("decision", number, **over)


def put(root, record):
    """Write a record into its folder under root (a Path); returns its path."""
    kind = next(k for k, (_, _, prefix) in KINDS.items() if record["id"].startswith(prefix + "-"))
    path = Path(root) / FOLDER[kind] / f"{record['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
    return path


def sha(kind, record):
    """The hash a decision or an outcome binds to: every key the schema defines."""
    return hashes(kind, record)[1]
