"""What the phase tests share: small invented GOALS documents and catalogue snapshots, `plans phase` run in this process, and the
independent checker of HUB where HUB is beside this repository."""
import contextlib
import io
import json
import sys
from pathlib import Path

from planslib import cli, phasereg
from planslib.spine import phasedoc
from planslib.spine.canon import sha256

from .support import REPO, tmp, write

EXAMPLES = REPO / "planslib" / "data" / "phase-examples"
INPUTS = EXAMPLES / "inputs"
HUB = REPO.parent / "HUB"
CASE, T1, T2 = "C-0001", "2026-12-14T09:00:00Z", "2026-12-21T09:00:00Z"


def hub_lint():
    """HUB's independent checker, or None where HUB is not beside this repository."""
    if not (HUB / "hublib" / "lint.py").is_file():
        return None
    if str(HUB) not in sys.path:
        sys.path.append(str(HUB))
    from hublib import lint
    return lint


def run(argv):
    """(exit code, the data of the document or None, the text, standard error) of `plans phase` run in this process."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(["phase", *map(str, argv)])
    text = out.getvalue()
    data = phasedoc.parse(text)[0] if text.startswith("# ") else None
    return code, data, text, err.getvalue()


def s2t_doc(folder, tasks, name="S2T_20261210T090000Z.md", made_at="2026-12-10T09:00:00Z"):
    """A Strat2Task-shaped document (invented): tasks is a list of {id, concerns, role}; the chain above them is not needed."""
    items = []
    for t in tasks:
        item = {"carried": True, "id": t["id"], "kind": "task", "state": "current", "text": "Task " + t["id"], "rests_on": [], "concerns": sorted(t["concerns"]),
                "shown": [{"label": "Role", "text": t["role"]}]}
        items.append(item)
    data = {"library": "s2t", "version": "0.1.0", "case": None, "made_at": made_at, "headline": "invented", "built_from": [], "revised_from": None,
            "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [], "unused": [],
            "suggested_timing": []}
    return write(folder, name, phasedoc.render(phasedoc.prepare(data)[0]))


def goals_doc(folder, goals, name="GOALS_20261212T090000Z.md", made_at="2026-12-12T09:00:00Z", states=None, s2t=None):
    """A GOALS-shaped document (invented): goals is a list of {id, concerns, measure?}; the line and the chain are not needed."""
    items = []
    for g in goals:
        item = {"carried": True, "id": g["id"], "kind": "goal", "state": (states or {}).get(g["id"], "current"), "text": g.get("text", "By the end of the period: " + g["id"]),
                "rests_on": [{"id": g.get("effect", "E-01"), "input": "a" * 64}, *({"id": t, "input": s2t} for t in g.get("tasks", []))],
                "shown": [{"label": "Period", "text": "the period"}]}
        if g.get("concerns"):
            item["concerns"] = sorted(g["concerns"])
        if g.get("measure"):
            item["measure"] = g["measure"]
        items.append(item)
    data = {"library": "goals", "version": "0.1.0", "case": None, "made_at": made_at, "headline": "invented", "built_from": [], "revised_from": None,
            "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [], "unused": [],
            "suggested_timing": []}
    return write(folder, name, phasedoc.render(phasedoc.prepare(data)[0]))


def measure(ident="m-one", target=0):
    return {"id": ident, "kind": "moe", "indicator": "count at the weekly check", "target": target, "target_in_words": None}


def catalogue(folder, library, items, name=None):
    """A library-catalogue/1 snapshot (invented), sealed by the family's rule. items: {id: title}."""
    doc = {"schema": "library-catalogue/1", "library": library, "version": "0.1.0", "vocab": {},
           "items": [{"id": i, "kind": "plan", "title": t, "sha256": sha256({"id": i, "title": t}), "status": {}, "sections": []} for i, t in sorted(items.items())]}
    doc["content_sha256"] = sha256({k: v for k, v in doc.items() if k != "content_sha256"})
    return write(folder, name or f"{library}.json", doc)


def limits(folder, body='have = ["address"]\n', name="limits.toml", ident="lim-a"):
    return write(folder, name, f'schema = "plans-limits/1"\nid = "{ident}"\n{body}')


def outcome(folder, step, result="done", what=None, ident="out-1", made_at="2026-12-15T10:00:00Z", library="plans", name=None):
    body = [f'schema = "phase-outcome/1"', f'id = "{ident}"', f'result = "{result}"'] + ([f'what = "{what}"'] if what else []) + \
           ['by = "person:a.rivera"', f'made_at = "{made_at}"', "", "[item]", f'library = "{library}"', f'id = "{step["id"]}"', f'sha256 = "{step["sha256"]}"']
    return write(folder, name or f"{ident}.toml", "\n".join(body) + "\n")


def item(data, ident):
    return next(i for i in data["items"] if i["id"] == ident)


def steps(data, state="current"):
    return [i for i in data["items"] if i["kind"] == "step" and i["state"] == state]


def by_detail(data, goal, detail):
    return next(i for i in data["items"] if i["kind"] == "step" and i.get("detail") == detail and any(r["id"] == goal for r in i["rests_on"]))


def gap_texts(data):
    return sorted(g["text"] for g in data["gaps"])


def hub_check(test, doc_text, inputs, name="PLANS_20261214T090000Z.md"):
    """Judges a document with HUB's independent checker, alone and with the inputs, with the registry PLANS extends. A test that
    calls it is skipped where HUB is not beside."""
    lint = hub_lint()
    if lint is None:
        test.skipTest("HUB is not beside this repository")
    work = tmp(test)
    doc = write(work, name, doc_text)
    reg = REPO / "planslib" / "spine" / "data" / "registry.toml"           # HUB's registry, as vendored: nothing is added to it any more
    alone = lint.check_file(str(doc), str(reg))
    withs = lint.check_with_inputs(str(doc), [str(i) for i in inputs], str(reg))
    test.assertEqual((alone[0], withs[0]), ([], []), (alone, withs))
    return alone, withs
