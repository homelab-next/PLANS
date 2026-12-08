"""A clean data folder built by hand from the design, for the checker's tests. It calls no planslib module: the hashes, the
gap wording and the expected plan are stated again here, so it and the checker are two readings of the design. Everything is
plainly invented; roles are roles, never persons.

`records()` returns {"items": {id: record}, "criteria": ..., "outcomes": ..., "decisions": ...}; `write(folder, recs)` stores
them where the design says; `snapshots()` are two small library-catalogue/1 documents (goals, asq); `tmp(case)` is the one
place a temporary folder is made, and it registers its own removal."""
import copy
import hashlib
import json
import os

from .support import tmp as support_tmp


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


ITEM_KEYS = ("schema", "id", "kind", "title", "links", "aligns", "owner", "due", "waits_for", "impact", "urgency", "effort",
             "impact_reason", "urgency_reason", "effort_reason", "by_model", "question", "source", "collector", "collect_by",
             "replaces", "defaults", "gap_notes", "reference_checks", "created", "content_hash")
CRITERIA_KEYS = ("schema", "id", "w_impact", "w_urgency", "w_effort", "default_impact", "default_urgency", "default_effort",
                 "replaces", "defaults", "gap_notes", "reference_checks", "created", "content_hash")
OUTCOME_KEYS = ("schema", "id", "item", "item_sha256", "outcome", "by", "date", "evidence", "replaces", "defaults",
                "gap_notes", "reference_checks", "created", "content_hash")
DECISION_KEYS = ("schema", "id", "target", "target_sha256", "decision", "by", "date", "reason")


def seal(rec, keys):
    """content_hash: every key the schema defines except content_hash (family ruling 1)."""
    rec["content_hash"] = sha({k: rec[k] for k in keys if k in rec and k != "content_hash"})
    return rec


def bound(rec, keys):
    """What a decision or an outcome binds to: every defined key, content_hash included."""
    return sha({k: rec[k] for k in keys if k in rec})


def tmp(case):
    """The suite's one temporary-folder helper (tests.support.tmp), as a string."""
    return str(support_tmp(case))


# ---- two small catalogue snapshots ------------------------------------------------------------------------------------

def snapshot(library, ids):
    doc = {"schema": "library-catalogue/1", "library": library, "version": "0.1.0",
           "vocab": {}, "items": [{"id": i, "kind": "entry", "title": "Invented " + i, "sections": [], "status": None,
                                   "sha256": sha("entry " + i)} for i in ids]}
    doc["content_sha256"] = sha(doc)          # the family rule: the hash of every other key
    return doc


def snapshots():
    return {"goals": snapshot("goals", ["OBJ-0001", "OBJ-0002", "OBJ-0003", "AUT-0001"]),
            "asq": snapshot("asq", ["ASQ-0001", "ASQ-0002"])}


SNAPS = snapshots()


def write_snapshots(folder):
    os.makedirs(folder, exist_ok=True)
    paths = []
    for token, doc in SNAPS.items():
        path = os.path.join(folder, token + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, sort_keys=True)
        paths.append(path)
    return paths


# ---- builders ---------------------------------------------------------------------------------------------------------

def _ok_input(v):
    return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 5


def item(n, *, kind="work", title="", links=(), aligns=(), owner="planning role", due=None, waits_for=(), impact=None,
         urgency=None, effort=None, by_model=False, question=None, source=None, collector=None, collect_by=None,
         replaces=None, created="2026-01-05"):
    """A planned item with the defaults, gap notes and reference rows the design's intake says it carries."""
    rec = {"schema": "plans-item/1", "id": f"PLN-{n:04d}", "kind": kind, "title": title or f"Invented work number {n}",
           "links": list(links), "aligns": list(aligns), "owner": owner, "due": due, "waits_for": list(waits_for),
           "impact": impact, "urgency": urgency, "effort": effort, "impact_reason": None, "urgency_reason": None,
           "effort_reason": None, "by_model": by_model, "question": question, "source": source, "collector": collector,
           "collect_by": collect_by, "replaces": replaces, "created": created}
    gaps, defaults, rows, seen = [], [], [], set()
    if not owner:
        gaps.append("item has no owner")
    if not aligns:
        gaps.append("item aligns to no objective")
    for field in ("impact", "urgency", "effort"):
        value = rec[field]
        if value is None:
            defaults.append(f"{field}: 3 (default from criteria)")
        elif not _ok_input(value):
            gaps.append(f"{field} out of range, treated as missing")
            defaults.append(f"{field}: 3 (default from criteria)")
    if kind == "collection":
        for field, words in (("question", "question"), ("source", "source"), ("collector", "collector"),
                             ("collect_by", "collect_by date")):
            if not rec[field]:
                gaps.append(f"collection item has no {words}")
    refs = list(links) + list(aligns) + ([question] if question else []) + ([source] if source and source.startswith("path:") else [])
    for ref in refs:
        token = ref.split(":", 1)[0]
        snap = SNAPS.get(token)
        if snap is None:
            row = f"references: not checked (no catalogue for {token})"
            if row not in seen:
                seen.add(row)
                defaults.append(row)
            continue
        hit = [i for i in snap["items"] if i["id"] == ref.split(":", 1)[1]]
        held = {"library": snap["library"], "version": snap["version"], "content_sha256": snap["content_sha256"]}
        row = {"ref": ref, "checked": bool(hit), "catalogue": held if hit else None,
               "item_sha256": hit[0]["sha256"] if hit else None, "reason": None}
        if not hit:
            row["reason"] = f"names no item of the {token} catalogue"
            gaps.append(row["reason"])
        rows.append(row)
    rec.update({"defaults": defaults, "gap_notes": gaps, "reference_checks": rows})
    return seal(rec, ITEM_KEYS)


def criteria(n, w=(3, 2, 1), d=(3, 3, 3), created="2026-01-04"):
    rec = {"schema": "plans-criteria/1", "id": f"CRT-{n:04d}", "w_impact": w[0], "w_urgency": w[1], "w_effort": w[2],
           "default_impact": d[0], "default_urgency": d[1], "default_effort": d[2], "replaces": None, "defaults": [],
           "gap_notes": [], "reference_checks": [], "created": created}
    return seal(rec, CRITERIA_KEYS)


def outcome(n, target, word, *, by="executing role", date="2026-02-01", evidence=("sha256:" + "a" * 64, "locator:log-12"),
            created=None):
    rec = {"schema": "plans-outcome/1", "id": f"OUT-{n:04d}", "item": target["id"], "item_sha256": bound(target, ITEM_KEYS),
           "outcome": word, "by": by, "date": date, "evidence": list(evidence), "replaces": None, "defaults": [],
           "gap_notes": [], "reference_checks": [], "created": created or date}
    return seal(rec, OUTCOME_KEYS)


def decision(n, target, word, *, by="B. Decider", date="2026-02-01", reason=None, plan_hash=None):
    """A decision on an item record, or (plan_hash) on a printed plan by its hash."""
    return {"schema": "plans-decision/1", "id": f"DEC-{n:04d}", "target": plan_hash or target["id"],
            "target_sha256": plan_hash or bound(target, ITEM_KEYS), "decision": word, "by": by, "date": date,
            "reason": reason}


def build(items=(), criteria_=(), outcomes=(), decisions=()):
    return {"items": {r["id"]: r for r in items}, "criteria": {r["id"]: r for r in criteria_},
            "outcomes": {r["id"]: r for r in outcomes}, "decisions": {r["id"]: r for r in decisions}}


def write(folder, recs):
    os.makedirs(folder, exist_ok=True)
    for sub, rows in recs.items():
        os.makedirs(os.path.join(folder, sub), exist_ok=True)
        for rid, rec in rows.items():
            with open(os.path.join(folder, sub, rid + ".json"), "w", encoding="utf-8") as fh:
                json.dump(rec, fh, indent=1, sort_keys=True, ensure_ascii=False)


def folder_of(case, recs):
    path = os.path.join(tmp(case), "data")
    write(path, recs)
    return path


def mutated(recs, sub, rid, change):
    out = copy.deepcopy(recs)
    change(out[sub][rid])
    return out


# ---- the clean folder -------------------------------------------------------------------------------------------------

def records():
    G1, G2, G3, A1 = "goals:OBJ-0001", "goals:OBJ-0002", "goals:OBJ-0003", "goals:AUT-0001"
    it = {}

    def add(n, **kw):
        it[n] = item(n, **kw)
        return it[n]

    # the design's worked example (3.6) is items 1 to 4
    add(1, impact=4, urgency=5, effort=2, due="2026-03-01", aligns=[G1], links=["hunt:HNT-0001"])
    add(2, urgency=3, due="2026-02-01", aligns=[G1])
    add(3, impact=5, urgency=2, effort=4, due="2026-04-01", aligns=[G2])
    add(4)
    add(5, impact=5, urgency=5, effort=1, due="2026-05-01", aligns=[G1], waits_for=["PLN-0001"])
    add(6, impact=4, urgency=4, effort=2, aligns=[G2], waits_for=["PLN-0005", "PLN-0099"])
    add(7, impact=5, urgency=5, effort=1, due="2026-02-05", aligns=[G1])
    add(8, impact=3, urgency=3, effort=3, due="2026-02-06", aligns=[G3])
    add(9, impact=5, urgency=5, effort=5, due="2026-03-01", aligns=[G2], waits_for=["PLN-0008"])
    add(10, impact=2, urgency=2, effort=2, aligns=[G1])
    add(11, impact=5, urgency=5, effort=1, due="2026-02-01", aligns=[G2], by_model=True, replaces="PLN-0010")
    add(12, kind="collection", impact=2, urgency=4, effort=2, due="2026-01-15", aligns=[G2, A1], question="asq:ASQ-0001",
        source="path:SRC-0001", collector="collecting role", collect_by="2026-02-15")
    add(13, kind="collection", owner=None)
    add(14, impact=1, urgency=1, effort=1, due="2026-06-01", aligns=[G1], waits_for=["PLN-0007"])
    add(15, due="2026-02-20", aligns=[G1], impact=3, urgency=3, effort=3)
    outs = [outcome(1, it[7], "done", date="2026-01-20"), outcome(2, it[8], "dropped", date="2026-01-21"),
            outcome(3, it[15], "blocked", date="2026-01-22"), outcome(4, it[7], "dropped", date="2026-01-10")]
    decs = [decision(1, it[3], "approve", date="2026-02-01"),
            decision(2, it[3], "reject", date="2026-01-20", reason="Not yet."),
            decision(3, it[1], "reject", date="2026-02-02", reason="Too early."),
            decision(4, None, "approve", plan_hash=sha("an invented printed plan"))]
    return build(list(it.values()), [criteria(1), criteria(2, (1, 4, 2), (2, 4, 5))], outs, decs)


def clean(folder):
    recs = records()
    write(folder, recs)
    return recs


# What the design says the clean folder gives (default criteria; as-of 2026-02-10 only for the flags). By hand.
SCORES = {1: 20, 2: 12, 3: 15, 4: 12, 5: 24, 6: 18, 9: 20, 11: 12, 12: 12, 13: 12, 14: 4, 15: 12}
READY = [1, 3, 12, 2, 11, 4, 13, 14]
BLOCKED = [5, 9, 6, 15]
STATES = {1: "planned", 2: "planned", 3: "planned", 4: "planned", 5: "blocked", 6: "blocked", 7: "done-stated",
          8: "dropped-stated", 9: "blocked", 10: "superseded", 11: "planned", 12: "planned", 13: "planned",
          14: "planned", 15: "blocked"}
OVERDUE_AT_0210 = {2, 11, 12}
APPROVED = {3}
GAPS = [
    "PLN-0002: impact: 3 (default from criteria)", "PLN-0002: effort: 3 (default from criteria)",
    "PLN-0004: item aligns to no objective", "PLN-0004: item has no due date", "PLN-0004: impact: 3 (default from criteria)",
    "PLN-0004: urgency: 3 (default from criteria)", "PLN-0004: effort: 3 (default from criteria)",
    "PLN-0006: item has no due date", "PLN-0006: waits_for names missing item PLN-0099",
    "PLN-0011: impact: 3 (default from criteria)", "PLN-0011: urgency: 3 (default from criteria)",
    "PLN-0011: effort: 3 (default from criteria)",
    "PLN-0013: item aligns to no objective", "PLN-0013: item has no owner", "PLN-0013: item has no due date",
    "PLN-0013: collection item has no question", "PLN-0013: collection item has no source",
    "PLN-0013: collection item has no collector", "PLN-0013: collection item has no collect_by date",
    "PLN-0013: impact: 3 (default from criteria)", "PLN-0013: urgency: 3 (default from criteria)",
    "PLN-0013: effort: 3 (default from criteria)"]
CATALOGUE_GAPS = ["objective OBJ-0003 has no planned work", "question ASQ-0002 has no collection item"]
ALIGNMENT = [{"objective": "OBJ-0001", "items": ["PLN-0001", "PLN-0002", "PLN-0005", "PLN-0014", "PLN-0015"]},
             {"objective": "OBJ-0002", "items": ["PLN-0003", "PLN-0006", "PLN-0009", "PLN-0011", "PLN-0012"]}]
