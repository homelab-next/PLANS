"""Helpers of the tests: temporary folders that are removed by their exact path, and a fresh process of the command."""

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "planslib" / "data" / "examples"
INPUTS = REPO / "planslib" / "data" / "inputs"
CATALOGUES = REPO / "planslib" / "data" / "catalogues"
KINDS = ("items", "criteria", "outcomes", "decisions")
_made = []


def place():
    """Where the test folders go: the folder TMPDIR names, else /dev/shm, else the default place."""
    return os.environ.get("TMPDIR") or ("/dev/shm" if os.path.isdir("/dev/shm") else None)


def tmp(test=None):
    """A new folder; removed by its exact path when `test` ends (else at the end of the process)."""
    path = Path(tempfile.mkdtemp(dir=place()))
    _made.append(path)
    if test is not None:
        test.addCleanup(release, path)
    return path


def release(path):
    shutil.rmtree(path, ignore_errors=True)
    if path in _made:
        _made.remove(path)


atexit.register(lambda: [release(path) for path in list(_made)])


def write(folder, name, value):
    """A file `name` (a path under folder) holding the bytes or text given, or value as JSON."""
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, bytes):
        path.write_bytes(value)
    elif isinstance(value, str):
        path.write_text(value, encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=1, sort_keys=True), encoding="utf-8")
    return path


def checked(argv, document, before=None):
    """The independent checker is the oracle of every `--json` answer a test gets (`lint.check_answer`) and of every plan
    (`lint.check_plan`; the plan also equals `lint.derive_plan`, its hash included): AssertionError with what it says. The
    folder is the one the command named, else the shipped examples. A folder a test damaged on purpose is not judged. After a
    write the folder holds no hard problem it did not hold before (`before`: the problems it held)."""
    from planslib import lint
    argv = [str(a) for a in argv]

    def after(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    if not argv or argv[0] in ("describe", "scenarios", "template", "catalogue") or not isinstance(document, dict):
        return
    folder = after("--data") or str(EXAMPLES)
    if not os.path.isdir(folder) or "--context" in argv:
        return                      # a private overlay is not in the data folder: the checker cannot see it
    cats = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--catalogue"]
    found = lint.check_folder(folder)[0]
    if argv[0] in ("add", "approve", "reject") and before is not None:
        assert set(found) <= set(before), f"{argv[0]} left a hard problem in the folder: {sorted(set(found) - set(before))[:3]}"
    if found:
        return                      # a hand-damaged folder (a test made it so): the oracle holds for sound ones
    as_of = after("--as-of")
    if as_of is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        return                      # a bad date is refused by the command (exit 2); there is nothing to judge
    if document.get("schema") == "library-answer/1":
        wrong = lint.check_answer(document, folder, as_of, cats)
        assert not wrong, f"the checker refuses the answer of {argv[0]}: {wrong[:3]}"
        plan = document.get("data") if document.get("ok") and argv[0] == "plan" else None
    else:
        plan = document if document.get("schema") == "plans-plan/1" else None
    if plan is not None:
        crit = after("--criteria")
        crit = None if crit == "private" else crit
        wrong = lint.check_plan(plan, folder, crit, as_of, cats)
        assert not wrong, f"the checker refuses the plan: {wrong[:3]}"
        if "[withheld" not in json.dumps(plan):
            want = lint.derive_plan(folder, crit, as_of, cats, version=plan["version"])
            for key in want:
                if key not in ("inputs", "ready", "blocked"):
                    assert plan[key] == want[key], f"the plan's {key} is not the derived one"


def inproc(argv):
    """(exit code, the parsed answer, standard error) of a command run in this process (much faster than a fresh one). The
    command is given --json; the answer goes through the checker (see `checked`)."""
    import io
    from unittest import mock
    from planslib import cli, lint
    argv = [str(a) for a in argv]
    data = argv[argv.index("--data") + 1] if "--data" in argv and argv.index("--data") + 1 < len(argv) else None
    before = None
    if data and argv and argv[0] in ("add", "approve", "reject") and os.path.isdir(data):
        before = lint.check_folder(data)[0]
    out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
    with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
        code = cli.main([*map(str, argv), "--json"])
    out.flush()
    document = json.loads(out.buffer.getvalue().decode("utf-8"))
    checked(argv, document, before)
    return code, document, err.getvalue()


def examples_copy(test):
    """A copy of the shipped examples in a temporary folder that is removed when the test ends."""
    root = tmp(test)
    for kind in KINDS:
        if (EXAMPLES / kind).is_dir():
            shutil.copytree(EXAMPLES / kind, root / kind)
    return root


def run(argv, env=None, cwd=None):
    """(exit code, stdout, stderr) of a fresh process of the command."""
    base = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO)}
    done = subprocess.run([sys.executable, "-B", "-m", "planslib", *map(str, argv)], capture_output=True,
                          env={**base, **(env or {})}, cwd=cwd or REPO, timeout=300)
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


def run_json(argv, **kw):
    """(exit code, the parsed answer, standard error) of a fresh process of the command, given --json."""
    code, out, err = run([*argv, "--json"], **kw)
    document = json.loads(out)
    checked(argv, document)
    return code, document, err
