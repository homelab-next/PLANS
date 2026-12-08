"""Scenarios: invented end-to-end runs of the commands, each in a temporary data folder.

Each folder under data/scenarios/ holds `scenario.toml` and the input files its steps name (`@name` is relative to the scenario's
folder; `$plan` is the plan_sha256 the last `plan` step printed). A step is `run = [...]` (a command, given --json and --data a
temporary folder) with the `exit` it must give and `says` (texts the answer must hold), or `edit = {file, old, new}` (a change by
hand to a stored file, the only way a record is ever changed). At the end the states `list` shows must equal `[expect.states]`,
the plan's ranked order `[expect] order`, its scores `[expect.scores]`, and the wordings `[expect] gaps` must all be in what `plan`
says (against `as_of` and `catalogues`, when the scenario names them); the plan is printed twice and must be the same bytes. Nothing here reads a
clock or the network; the temporary folder is removed by its exact path.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import tomllib

from . import contract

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


def run_one(name):
    """The result of one scenario: {name, title, steps, problems, ok}."""
    base = os.path.join(ROOT, name)
    with open(os.path.join(base, "scenario.toml"), "rb") as handle:
        spec = tomllib.load(handle)
    problems, plan_hash = [], None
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
            code, document = command(_argv(step, base, data, plan_hash))
            label += f" ({step['run'][0]})"
            if code != step["exit"]:
                problems.append(f"{label} exited {code}, expected {step['exit']}")
            if document is None:
                problems.append(f"{label} printed no answer")
                continue
            if step["run"][0] == "plan" and document.get("ok"):
                plan_hash = document["data"]["plan_sha256"]
            whole = json.dumps(document, sort_keys=True)
            for said in step.get("says", []):
                if said not in whole and json.dumps(said)[1:-1] not in whole:
                    problems.append(f"{label}: the answer does not say: {said}")
        problems += _ends(spec, data, base)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"name": name, "title": spec.get("title", ""), "steps": len(spec["step"]), "problems": problems, "ok": not problems}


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
