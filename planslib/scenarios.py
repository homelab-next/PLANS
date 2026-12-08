"""Scenarios: invented end-to-end runs of the commands, each in a temporary data folder.

Each folder under data/scenarios/ holds `scenario.toml` and the input files its steps name (`@name` is relative to the scenario's
folder; `$plan` is the plan_sha256 the last `plan` step printed). A step is `run = [...]` (a command, given --json and --data a
temporary folder) with the `exit` it must give and `says` (texts the answer must hold), or `edit = {file, old, new}` (a change by
hand to a stored file, the only way a record is ever changed). At the end the states `list` shows must equal `[expect.states]`,
the plan's ranked order `[expect] order`, its scores `[expect.scores]`, and the wordings `[expect] gaps` must all be in what `plan`
says (against `as_of` and `catalogues`, when the scenario names them); the plan is printed twice and must be the same bytes.

The independent checker (lint.py) judges every scenario: each answer goes through `lint.check_answer`, each plan through
`lint.check_plan` (and equals `lint.derive_plan`), the folder it ends in holds no hard problem (but those `[expect] checker`
lists: a scenario may damage a folder by hand on purpose), and then at least ten deliberate breaks (breaks.py) are made on copies
of the folder and of the printed plan: the checker must refuse every one. Nothing here reads a clock or the network; the
temporary folder is removed by its exact path.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import tomllib

from . import breaks, contract, lint

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "scenarios")


def names():
    return sorted(n for n in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, n, "scenario.toml")))


def command(argv):
    """(exit code, the parsed answer or None) of one command of the library, run in this process."""
    from . import cli
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(list(argv))
    out.flush()
    try:
        return code, json.loads(out.buffer.getvalue().decode("utf-8"))
    except ValueError:
        return code, None


def _argv(step, base, data, plan_hash):
    out = [os.path.join(base, a[1:]) if a.startswith("@") else (plan_hash or a) if a == "$plan" else a for a in step["run"]]
    return [*out, "--json", "--data", data]


def _after(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None


def _judge_answer(argv, document, data):
    """What the checker says about one answer: the answer is read against the folder as it is now."""
    as_of = _after(argv, "--as-of")
    cats = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--catalogue"]
    if as_of is not None and not lint.DATE.match(as_of):
        return []
    found = [f"the checker refuses the answer of {argv[0]}: {p}" for p in lint.check_answer(document, data, as_of, cats)[:3]]
    if argv[0] == "plan" and document.get("ok"):
        found += _judge_plan(document["data"], data, _after(argv, "--criteria"), as_of, cats)
    return found


def _judge_plan(plan, data, criteria, as_of, cats):
    found = [f"the checker refuses the plan: {p}" for p in lint.check_plan(plan, data, criteria, as_of, cats)[:3]]
    if not found and "[withheld" not in json.dumps(plan):
        want = lint.derive_plan(data, criteria, as_of, cats, version=plan["version"])
        found += [f"the plan's {key} is not the derived one" for key in want
                  if key not in ("inputs", "ready", "blocked") and plan.get(key) != want[key]]
    return found


def run_one(name):
    """The result of one scenario: {name, title, steps, problems, breaks, ok}."""
    base = os.path.join(ROOT, name)
    with open(os.path.join(base, "scenario.toml"), "rb") as handle:
        spec = tomllib.load(handle)
    problems, plan_hash, counted = [], None, 0
    work = tempfile.mkdtemp(prefix="plans-scenario-")
    try:
        data = os.path.join(work, "data")
        os.mkdir(data)
        for number, step in enumerate(spec["step"], 1):
            label = f"step {number}"
            if "edit" in step:
                edit = step["edit"]
                path = os.path.join(data, edit["file"])
                with open(path, encoding="utf-8") as handle:
                    said = handle.read()
                if edit["old"] not in said:
                    problems.append(f"{label}: the text to change is not in {edit['file']}")
                    continue
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(said.replace(edit["old"], edit["new"], 1))
                continue
            argv = _argv(step, base, data, plan_hash)
            code, document = command(argv)
            label += f" ({step['run'][0]})"
            if code != step["exit"]:
                problems.append(f"{label} exited {code}, expected {step['exit']}")
            if document is None:
                problems.append(f"{label} printed no answer")
                continue
            if step["run"][0] == "plan" and document.get("ok"):
                plan_hash = document["data"]["plan_sha256"]
            problems += [f"{label}: {p}" for p in _judge_answer(argv, document, data)]
            whole = json.dumps(document, sort_keys=True)
            for said in step.get("says", []):
                if said not in whole and json.dumps(said)[1:-1] not in whole:
                    problems.append(f"{label}: the answer does not say: {said}")
        problems += _ends(spec, data, base)
        found, counted = _judged(spec, data, base, work)
        problems += found
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"name": name, "title": spec.get("title", ""), "steps": len(spec["step"]), "problems": problems, "breaks": counted,
            "ok": not problems}


def _ends(spec, data, base):
    expect, out = spec.get("expect", {}), []
    argv = ["plan", "--json", "--data", data] + (["--as-of", expect["as_of"]] if "as_of" in expect else [])
    for found in expect.get("catalogues", []):
        argv += ["--catalogue", os.path.join(base, found[1:])]
    _, first = command(argv)
    _, again = command(argv)
    if first is None or again is None or json.dumps(first, sort_keys=True) != json.dumps(again, sort_keys=True):
        return ["the plan is not the same twice"]
    _, listed = command(["list", "--json", "--data", data])
    rows = {row["id"]: row for row in (listed or {}).get("data", {}).get("items", [])}
    for ident, want in sorted(expect.get("states", {}).items()):
        have = rows.get(ident, {}).get("state")
        if have != want:
            out.append(f"{ident} is {have}, expected {want}")
    plan = (first or {}).get("data", {})
    if "order" in expect:
        have = [row["id"] for row in plan.get("ranked_items", [])]
        if have != expect["order"]:
            out.append(f"the ranked order is {', '.join(have)}, expected {', '.join(expect['order'])}")
    scores = {row["id"]: row["score"] for row in plan.get("ranked_items", [])}
    for ident, want in sorted(expect.get("scores", {}).items()):
        if scores.get(ident) != want:
            out.append(f"{ident} scores {scores.get(ident)}, expected {want}")
    for want in expect.get("gaps", []):
        if not any(want in gap for gap in plan.get("gaps", [])):
            out.append(f"the plan does not say the gap: {want}")
    return out


MIN_BREAKS = 10


def _judged(spec, data, base, work):
    """(problems, how many breaks were made and refused): the folder the steps left, the final plan, then the breaks."""
    expect, out = spec.get("expect", {}), []
    as_of = expect.get("as_of")
    cats = [os.path.join(base, found[1:]) for found in expect.get("catalogues", [])]
    problems, notes = lint.check_folder(data, cats, as_of)
    allowed = tuple(expect.get("checker", []))
    out += [f"the checker reports a problem the scenario does not name: {p}" for p in problems if not p.startswith(allowed or ("-",))]
    out += [f"the scenario names a problem the checker does not report: {c}"
            for c in allowed if not any(p.startswith(c + " ") for p in problems)]
    code, printed = command(["plan", "--json", "--data", data] + (["--as-of", as_of] if as_of else [])
                            + [x for found in cats for x in ("--catalogue", found)])
    if not printed or not printed.get("ok"):
        return out + ["the plan could not be printed for the breaks"], 0
    plan = printed["data"]
    out += _judge_plan(plan, data, None, as_of, cats)
    states = lint.derive_states(data, as_of)
    counted = 0
    for kind, names in (("stored", breaks.STORED), ("noted", breaks.NOTED)):
        for name in names:
            copy_to = os.path.join(work, "break")
            shutil.rmtree(copy_to, ignore_errors=True)
            shutil.copytree(data, copy_to)
            wanted = breaks.apply(copy_to, name)
            if wanted is None:
                continue
            counted += 1
            now, said = lint.check_folder(copy_to, cats, as_of)
            if kind == "stored":
                new = [p for p in now if p not in problems]
                if not any(p.startswith(code + " ") for p in new for code in wanted):
                    if any(p.startswith(code + " ") for p in problems for code in wanted):
                        counted -= 1          # the folder the scenario damaged on purpose already holds this very break
                    else:
                        out.append(f"the checker did not refuse the break: {name}")
            else:
                new = [n for n in said if n not in notes]
                if [p for p in now if p not in problems]:
                    out.append(f"the checker refused a break it should only note: {name}")
                elif not any(w in n for n in new for w in wanted):
                    if any(w in n for n in notes for w in wanted):
                        counted -= 1          # the folder the scenario damaged on purpose already holds this very note
                    else:
                        out.append(f"the checker did not note the break: {name}")
            shutil.rmtree(copy_to, ignore_errors=True)
    for name in breaks.PLAN:
        broken = json.loads(json.dumps(plan))
        wanted = breaks.apply_plan(broken, name, states)
        if wanted is None:
            continue
        counted += 1
        found = lint.check_plan(broken, data, None, as_of, cats)
        if not any(p.startswith(code + " ") for p in found for code in wanted):
            out.append(f"the checker did not refuse the printed-plan break: {name}")
    if counted < MIN_BREAKS:
        out.append(f"only {counted} breaks could be made: at least {MIN_BREAKS} are needed")
    return out, counted


def run_all(only=None):
    return [run_one(n) for n in names() if only is None or n == only]


def answer(results, private=False):
    """(the answer, the exit code) of `plans scenarios`."""
    failed = [r for r in results if not r["ok"]]
    if failed:
        problems = [f"{r['name']}: {p}" for r in failed for p in r["problems"]][:200]
        document = contract.failure("scenarios", "rejected", f"{len(failed)} of {len(results)} scenarios failed",
                                    problems=problems, private=private)
        return document, contract.exit_of(document)
    rows = [{"name": r["name"], "title": r["title"], "steps": r["steps"]} for r in results]
    data = {"scenarios": rows, "total": len(rows), "failed": 0, "more": 0,
            "text": "\n".join(f"{r['name']}  steps {r['steps']}" for r in results)}
    document = contract.answer("scenarios", data, private=private)
    return document, contract.exit_of(document)
