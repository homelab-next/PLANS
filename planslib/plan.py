"""The plan (design 5): `plans-plan/1`, the ranked list with each score and its arithmetic, the collection plan, the alignment
map, the next steps and every gap, with the plan's own hash so a decision can bind to it. It is only printed: nothing is run,
written or fetched, and a rank is arithmetic over numbers a person gave, not a judgement.
"""

import re

from . import __version__, answer as view, rank
from .canon import sha256
from .model import DEFAULT_CRITERIA, DEFAULT_ROWS, GAP, NOTES, SHOWN_DEFAULT

SCHEMA = "plans-plan/1"
OBJECTIVE = re.compile(r"goals:(OBJ-[0-9]{4,})")
QUESTION = re.compile(r"asq:(ASQ-[0-9]{4,})")
OBJECTIVE_ID = re.compile(r"OBJ-[0-9]{4,}")
QUESTION_ID = re.compile(r"ASQ-[0-9]{4,}")


def resolve_criteria(library, name, overlay=None):
    """(the id shown, the criteria as {w_*, default_*}, the notes). Refusal where the name is not a criteria that can be used."""
    if name is None:
        return SHOWN_DEFAULT, dict(DEFAULT_CRITERIA), []
    if name == "private" and overlay is not None and overlay.criteria is not None:
        return "private", dict(overlay.criteria), ["criteria: the private folder's criteria were used"]
    record = library.store.get("criteria", name) if isinstance(name, str) else None
    if record is None:
        if isinstance(name, str) and name in library.store.duplicates["criteria"]:
            raise view.Refusal("rejected", f"{name} is in more than one file, so it is not used until a person removes one")
        raise view.Refusal("unknown-id", "unknown criteria: give a stored CRT-NNNN or leave --criteria out",
                           [r.id for r in library.store.ordered("criteria")[:3]])
    notes = []
    if record.id in library.derived.superseded:
        notes.append(f"criteria: {record.id} is replaced by {', '.join(library.derived.replaced_by[record.id])}")
    return record.id, {key: record.fields[key] for key in DEFAULT_CRITERIA}, notes


def _objectives(fields):
    return [m.group(1) for entry in fields["aligns"] for m in [OBJECTIVE.fullmatch(entry)] if m]


def build(library, criteria_id, criteria, snaps):
    """(the plan document, the notes, whether anything of it is incomplete)."""
    store, derived = library.store, library.derived
    shown, notes = view.Shown(), []
    live = [r for r in store.ordered("item") if derived.state[r.id] != "superseded"]
    rows, by_id = [], {}
    for record in live:
        f = record.fields
        got = rank.read_inputs(f, criteria)
        state = derived.state[record.id]
        row = {"id": record.id, "title": view.title(record, shown), "kind": f["kind"], "score": got.score,
               "arithmetic": got.arithmetic, "state": state, "flags": derived.flags(record),
               "owner": shown.line(f["owner"], f"owner of {record.id}") if f["owner"] else None, "due": f["due"],
               "waits_for": list(f["waits_for"]), "waiting_on": list(derived.waiting.get(record.id, [])),
               "by_model": f["by_model"], "defaulted": got.defaulted, "notes": derived.outcome_notes(record.id)}
        row["label"] = "suggested" if f["by_model"] else "stated" if "approved-stated" in row["flags"] else "draft"
        if f["by_model"]:
            row["suggested_inputs"] = {name: f[name] for name in ("impact", "urgency", "effort")}
        rows.append(row)
        by_id[record.id] = (record, row)
    ranked = rank.order([row for row in rows if row["state"] != "dropped-stated"])
    for number, row in enumerate(ranked, 1):
        row["rank"] = number
    collection = sorted((by_id[r["id"]] for r in ranked if r["kind"] == "collection"),
                        key=lambda pair: (pair[0].fields["collect_by"] is None, pair[0].fields["collect_by"] or "", pair[0].number))
    collection_plan = []
    for record, row in collection:
        f = record.fields
        collection_plan.append({
            "id": record.id, "question": shown.line(f["question"], f"question of {record.id}", 200) if f["question"] else None,
            "source": shown.line(f["source"], f"source of {record.id}") if f["source"] else None,
            "collector": shown.line(f["collector"], f"collector of {record.id}") if f["collector"] else None,
            "collect_by": f["collect_by"], "state": row["state"], "flags": row["flags"]})
    # the alignment map: objective -> the live items that align to it; an objective of a supplied GOALS snapshot with none is there empty
    live_ids = [r["id"] for r in ranked]
    aligned = {}
    for ident in live_ids:
        for objective in _objectives(by_id[ident][0].fields):
            aligned.setdefault(objective, []).append(ident)
    goals = snaps.get("goals")
    known_objectives = sorted((i for i in goals.ids if OBJECTIVE_ID.fullmatch(i)), key=_key) if goals else []
    for objective in known_objectives:
        aligned.setdefault(objective, [])
    alignment = [{"objective": o, "items": sorted(aligned[o], key=_key)} for o in sorted(aligned, key=_key)]
    steps = [{"id": r["id"], "owner": r["owner"], "due": r["due"], "waits_for": r["waits_for"], "state": r["state"],
              "flags": r["flags"]} for r in ranked if r["state"] == "planned"]
    # the gaps
    gaps = []
    for record in live:
        state = derived.state[record.id]
        if state == "dropped-stated":
            continue         # work that was dropped is not in the plan, so it has no gap in it
        for gap in library.item(record).gaps:
            gaps.append(gap if gap.startswith(f"item {record.id} is overdue") else f"{record.id}: {gap}")
        if state != "done-stated":
            for name in by_id[record.id][1]["defaulted"]:
                gaps.append(f"{record.id}: " + DEFAULT_ROWS["input"].format(f=name, n=criteria["default_" + name]))
    for objective in known_objectives:
        if not aligned[objective]:
            gaps.append(GAP["objective"].format(x=objective))
    asq = snaps.get("asq")
    if asq:
        asked = {by_id[r["id"]][0].fields["question"] for r in ranked if r["kind"] == "collection"}
        for question in sorted((i for i in asq.ids if QUESTION_ID.fullmatch(i)), key=_key):
            if f"asq:{question}" not in asked:
                gaps.append(GAP["question"].format(x=question))
    for snap, what in ((goals, "goals"), (asq, "asq")):
        if snap is not None and (snap.cut or snap.skipped):
            notes.append(f"the {what} snapshot was cut or has items left out: an objective or question missing from it is not "
                         "shown as a gap")
    document = {"schema": SCHEMA, "library": "plans", "version": __version__, "as_of": library.as_of, "criteria_id": criteria_id,
                "criteria_weights": {k: criteria[k] for k in ("w_impact", "w_urgency", "w_effort")},
                "criteria_defaults": {k: criteria[k] for k in ("default_impact", "default_urgency", "default_effort")},
                "ranked_items": ranked, "collection_plan": collection_plan, "alignment_map": alignment, "next_steps": steps,
                "gaps": gaps}
    digest = sha256(document)
    document["plan_sha256"] = digest
    document["decisions"] = decisions_on(library, digest, shown)
    if library.as_of is None:
        notes.append(NOTES["no_as_of"])
    if any(r["by_model"] for r in ranked):
        notes.append(NOTES["suggested"])
    if document["decisions"] or any(f in ("approved-stated", "rejected-stated") for r in ranked for f in r["flags"]):
        notes.append(NOTES["stated"])
    notes += shown.notes
    return document, notes


def _key(ident):
    return (int(ident.rsplit("-", 1)[1]), ident)


def decisions_on(library, digest, shown):
    """The stated decisions bound to this exact plan hash: one counts (the later date, then the higher number)."""
    found = [r for r in library.derived.plan_decisions if r.fields["target"] == digest and r.fields["target_sha256"] == digest
             and r.fields["decision"] in ("approve", "reject")]
    best = max(found, key=lambda r: (r.fields["date"], r.number), default=None)
    return [{"id": r.id, "decision": r.fields["decision"], "word": "approved-stated"
             if r.fields["decision"] == "approve" else "rejected-stated",
             "by": shown.line(r.fields["by"], f"by of {r.id}"), "date": r.fields["date"], "counts": r is best,
             "reason": shown.line(r.fields["reason"], f"reason of {r.id}") if r.fields["reason"] else None} for r in found]


def text_form(plan):
    out = [f"plan {plan['plan_sha256']}", f"criteria: {plan['criteria_id']} {plan['criteria_weights']}"
           + (f"  as of {plan['as_of']}" if plan["as_of"] else "")]
    out.append("ranked items:")
    out += [f"  {row['rank']}. {row['id']}  {row['state']}  {row['label']}  {row['arithmetic']}  {row['title']}"
            + (f"  [{', '.join(row['flags'])}]" if row["flags"] else "")
            + (f"  waits for {', '.join(row['waiting_on'])}" if row["waiting_on"] else "") for row in plan["ranked_items"]]
    out.append("collection plan:")
    out += [f"  {row['id']}  question {row['question']}  source {row['source']}  collector {row['collector']}  "
            f"by {row['collect_by']}" for row in plan["collection_plan"]]
    out.append("alignment map:")
    out += [f"  {row['objective']}: {', '.join(row['items']) or 'no item'}" for row in plan["alignment_map"]]
    out.append("next steps:")
    out += [f"  {row['id']}  owner {row['owner']}  due {row['due']}" for row in plan["next_steps"]]
    out.append("gaps:")
    out += [f"  {gap}" for gap in plan["gaps"]]
    out += [f"decision {row['id']}: {row['word']} by {row['by']} on {row['date']}"
            + ("" if row["counts"] else " (outweighed)") for row in plan["decisions"]]
    return "\n".join(out)
