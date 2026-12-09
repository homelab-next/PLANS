"""Makes the phase examples (planslib/data/phase-examples) BY RUNNING the library: `python3 -m tests.make_phase_examples`.

`inputs/` holds what is handed in and is not made here: GOALS's and Strat2Task's shipped example documents (copies, held equal to the
siblings' where they are beside), small catalogue snapshots cut from the libraries' real `catalogue --json` (re-sealed with the family's
rule), two answers of PATH (captured from its `routes` command against its shipped sample, wrapped in the family's envelope) and a limits
record. What is made here: a GOALS-shaped document with two more goals (invented), the outcomes and the decision (they name a step by its
hash), and every document, each by `plans phase`. A test makes them again in a temporary folder and compares the bytes.
"""

import contextlib
import io
import json
import sys
from pathlib import Path

from planslib import cli
from planslib.spine import phasedoc
from planslib.spine.canon import canonical, sha256

REPO = Path(__file__).resolve().parent.parent
ROOT = REPO / "planslib" / "data" / "phase-examples"
CASE = "C-EXAMPLE"


def variant_goals(shipped):
    """The shipped GOALS document with two goals more (invented): one that names a kind of data PATH can reach, one that names only a
    subject word. Re-sealed, as a GOALS document made later."""
    data = phasedoc.parse(shipped)[0]
    data = {k: v for k, v in data.items() if k not in ("sha256", "text_sha256")}
    data["made_at"] = "2026-12-12T12:00:00Z"
    line = next(i for i in data["items"] if i["id"] == "LOE-0001")
    source = data["built_from"][0]["sha256"]

    def goal(ident, effect, concerns, measure, words):
        item = {"carried": True, "concerns": concerns, "group": "LOE-0001", "id": ident, "kind": "goal", "state": "current", "under": ["LOE-0001"],
                "rests_on": [{"id": effect, "input": source}, {"id": "LOE-0001", "input": line["rests_on"][0]["input"]}],
                "shown": [{"label": "Period", "text": "the first quarter of 2027"}, {"label": "Rests on", "text": effect}],
                "text": "By the end of the first quarter of 2027: " + words}
        if measure:
            item["measure"] = measure
        return item
    data["items"] = [*data["items"],
                     goal("GOAL-LOE-0001-E-03", "E-03", ["path:account", "scheduled-tasks"],
                          {"id": "accounts-found", "indicator": "share of accounts found", "kind": "moe", "target": 100, "target_in_words": None},
                          "Every account that signed in to a workstation is found from an address."),
                     goal("GOAL-LOE-0001-E-04", "E-04", ["credential-hygiene"], None, "Credential hygiene on workstations is understood.")]
    for item in data["items"]:
        item.pop("sha256", None)
    return phasedoc.render(phasedoc.prepare(data)[0])


def toml_outcome(ident, step, sha, result, what, made_at):
    lines = ['schema = "phase-outcome/1"', f'id = "{ident}"', f'result = "{result}"']
    if what:
        lines.append(f'what = "{what}"')
    lines += ['by = "person:a.rivera"', f'made_at = "{made_at}"', "", "[item]", 'library = "plans"', f'id = "{step}"', f'sha256 = "{sha}"']
    return "\n".join(lines) + "\n"


def asking_learn(shipped):
    """GOALS's shipped LEARN-shaped document as LEARN writes it from patch 5.2: `asks: change` on its proposals and one lead that asks for attention
    (invented). Re-sealed; the copy in `inputs/learn` is held equal to GOALS's and is not the one handed in."""
    data = phasedoc.parse(shipped)[0]
    data = {k: v for k, v in data.items() if k not in ("sha256", "text_sha256")}
    data["items"] = [{**{k: v for k, v in i.items() if k != "sha256"}, "asks": "change"} for i in data["items"]]
    data["items"].append({"asks": "attention", "carried": True, "for": "plans", "id": "LED-0003", "kind": "lead", "rests_on": [], "state": "current",
                          "text": "Look at how often the weekly check of the scheduled tasks list is really made."})
    data["headline"] = "Two proposals and a lead; one proposal is for goals."
    return phasedoc.render(phasedoc.prepare(data)[0])


def toml_decision(ident, item, sha, made_at):
    return "\n".join(['schema = "phase-decision/1"', f'id = "{ident}"', 'decision = "accept"', 'by = "person:a.rivera"', f'made_at = "{made_at}"',
                      "", "[about]", 'library = "plans"', f'item = "{item}"', f'item_sha256 = "{sha}"', f'proposal = "{item}"']) + "\n"


def lessons_document(texts, made_at="2026-12-17T09:00:00Z"):
    """A LEARN-shaped document (invented): proposals addressed to plans, in state `proposed` as LEARN writes them, in the words LEARN writes them in."""
    rows = [{"carried": True, "id": f"PRP-{n:04d}", "kind": "proposal", "state": "proposed", "text": text, "rests_on": [], "for": "plans", "asks": "change"}
            for n, text in enumerate(texts, 3)]
    data = {"library": "learn", "version": "0.1.0", "case": CASE, "made_at": made_at, "headline": "Two proposals for plans wait for a person.",
            "built_from": [], "revised_from": None, "items": rows, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
            "read": [], "unused": [], "suggested_timing": []}
    return phasedoc.render(phasedoc.prepare(data)[0])


def toml_lesson_decision(ident, lesson, by, made_at, word="accept"):
    return "\n".join(['schema = "phase-decision/1"', f'id = "{ident}"', f'decision = "{word}"', f'by = "{by}"', f'made_at = "{made_at}"',
                      "", "[about]", 'library = "learn"', f'item = "{lesson["id"]}"', f'item_sha256 = "{lesson["sha256"]}"']) + "\n"


def plans(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(["phase", *argv])
    if code not in (0, 3):
        raise SystemExit(f"plans phase {argv[:2]} gave exit {code}")
    return out.getvalue().strip()


def data_of(path):
    return phasedoc.parse(Path(path).read_text(encoding="utf-8"))[0]


def make(root):
    """Every derived input and document, under `root` (which holds `inputs/`)."""
    root = Path(root)
    inp, derived, docs = root / "inputs", root / "inputs" / "derived", root / "documents"
    derived.mkdir(parents=True, exist_ok=True)
    goals1, goals2 = inp / "goals" / "GOALS_20261212T090000Z.md", inp / "goals" / "GOALS_20261218T090000Z.md"
    s2t1, s2t2 = inp / "strat2task" / "S2T_20261210T090000Z.md", inp / "strat2task" / "S2T_20261217T090000Z.md"
    cat = {n: inp / "catalogues" / f"{n}.json" for n in ("hunt", "harden", "assess", "clear")}
    limits, ledger, learn = inp / "limits.toml", inp / "ledger.toml", inp / "learn" / "LEARN_20261216T090000Z.md"
    (derived / "GOALS_20261212T120000Z.md").write_text(variant_goals(goals1.read_text(encoding="utf-8")), encoding="utf-8")
    variant = derived / "GOALS_20261212T120000Z.md"
    (derived / "LEARN_20261216T090000Z.md").write_text(asking_learn(learn.read_text(encoding="utf-8")), encoding="utf-8")
    learn = derived / "LEARN_20261216T090000Z.md"

    runs = []

    def one(name, inputs, made_at, *extra):
        folder = docs / name
        folder.mkdir(parents=True, exist_ok=True)
        said = plans([*map(str, inputs), *extra, "--case", CASE, "--made-at", made_at, "--out", str(folder)])
        runs.append((name, folder / said, [Path(i) for i in inputs]))
        return folder / said

    first = one("complete", [goals1, s2t1, cat["hunt"], cat["clear"], cat["harden"], limits], "2026-12-14T09:00:00Z")
    one("degraded", [variant, cat["hunt"]], "2026-12-14T09:00:00Z", "--have", "address")
    one("path", [variant, cat["hunt"], cat["harden"], inp / "path" / "answer-account.json"], "2026-12-14T09:00:00Z", "--have", "address")
    steps = {i["id"]: i for i in data_of(first)["items"]}
    pick = {i["detail"]: i for i in steps.values() if i["kind"] == "step" and any(r["id"] == "GOAL-LOE-0001-E-01" for r in i["rests_on"])}
    hunt, record = pick["hunt:T1053.005"], pick["measure:unexplained-scheduled-tasks"]
    (derived / "outcome-done.toml").write_text(toml_outcome("out-hunt-done", hunt["id"], hunt["sha256"], "done", "", "2026-12-15T10:00:00Z"), encoding="utf-8")
    (derived / "outcome-partly.toml").write_text(toml_outcome("out-record-partly", record["id"], record["sha256"], "partly",
                                                              "The weekly check was made once.", "2026-12-15T11:00:00Z"), encoding="utf-8")
    base = [first, goals2, s2t2, cat["hunt"], cat["clear"], cat["harden"], limits, derived / "outcome-done.toml", derived / "outcome-partly.toml", ledger, learn]
    # a LEARN-shaped document whose two proposals for plans are `proposed`: a person accepts the first (it becomes a limit: the step waits for
    # what it says) and a model "accepts" the second (it counts for nothing: the row stays); both decisions name the LEARN item
    texts = [f"Add to the prerequisites of {record['id']}: The weekly check has no named owner.", f"Plan first, before {hunt['id']}: Nobody has looked at the scheduled tasks list yet."]
    (derived / "LEARN_20261217T090000Z.md").write_text(lessons_document(texts), encoding="utf-8")
    lessons = {i["id"]: i for i in data_of(derived / "LEARN_20261217T090000Z.md")["items"]}
    (derived / "decision-lesson.toml").write_text(toml_lesson_decision("dec-lesson-owner", lessons["PRP-0003"], "person:a.rivera", "2026-12-20T10:00:00Z"), encoding="utf-8")
    (derived / "decision-model.toml").write_text(toml_lesson_decision("dec-lesson-model", lessons["PRP-0004"], "model:helper", "2026-12-20T11:00:00Z"), encoding="utf-8")
    base = [*base, derived / "LEARN_20261217T090000Z.md"]
    waiting = one("cycle-2-before-decision", base, "2026-12-21T09:00:00Z")
    proposed = next(r["id"] for r in data_of(waiting)["proposed"] if r["text"].startswith("Add the second approver"))
    sha = next(i["sha256"] for i in data_of(waiting)["items"] if i["id"] == proposed)
    (derived / "decision-take.toml").write_text(toml_decision("dec-take-lesson", proposed, sha, "2026-12-22T10:00:00Z"), encoding="utf-8")
    (docs / "cycle-2-before-decision" / waiting.name).unlink()
    (docs / "cycle-2-before-decision").rmdir()
    one("cycle-2", [*base, derived / "decision-take.toml", derived / "decision-lesson.toml", derived / "decision-model.toml"], "2026-12-21T09:00:00Z")
    other = one("incorporate-b", [goals1, cat["harden"]], "2026-12-13T09:00:00Z")
    mine = one("incorporate-a", [goals1, cat["hunt"]], "2026-12-14T09:00:00Z")
    one("incorporate", [goals1, cat["hunt"], mine], "2026-12-21T09:00:00Z", "--incorporate", str(other))
    one("supersede", [first, goals2, s2t2, cat["hunt"], cat["clear"], cat["harden"], cat["assess"], limits], "2026-12-21T09:00:00Z", "--supersede")
    return [r for r in runs if r[0] != "cycle-2-before-decision"]


def tree(root):
    root = Path(root)
    return {str(p.relative_to(root)): p.read_bytes() for sub in ("documents", "inputs/derived") for p in sorted((root / sub).rglob("*")) if p.is_file()}


if __name__ == "__main__":
    for sub in ("documents", "inputs/derived"):
        for p in sorted((ROOT / sub).rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
    make(ROOT)
    print(f"{len(tree(ROOT))} files made")
