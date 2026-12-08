"""Make the shipped example folder (planslib/data/examples) BY RUNNING THE LIBRARY: nothing in it is hand-written.

    python3 -m tests.make_examples DEST      make the folder at DEST (a new or empty folder)
    python3 -m tests.make_examples --ship    replace the shipped folder with a fresh one

The inputs are the invented files under planslib/data. The sequence is the one a person would type: criteria, thirteen items
(checked against the invented snapshots), the outcomes, then the decisions, the last one on a printed plan. A test makes the
folder again and compares it with the shipped one byte for byte.
"""

import json
import shutil
import sys
from pathlib import Path

from .support import CATALOGUES, EXAMPLES, INPUTS, KINDS, release, run, tmp

SNAPS = [x for name in ("goals", "asq", "hunt") for x in ("--catalogue", CATALOGUES / f"{name}-example.json")]
AS_OF = "2026-06-01"


def files(prefix, count):
    return [INPUTS / f"{prefix}-{n}.toml" for n in range(1, count + 1)]


def steps(plan_hash):
    out = [["add", "criteria", *files("crt", 2), "--date", "2026-01-08"],
           ["add", "item", *[INPUTS / f"itm-{n:02d}.toml" for n in range(1, 14)], *SNAPS, "--date", "2026-01-10"],
           ["add", "outcome", *files("out", 3), "--date", "2026-02-04"],
           ["approve", "PLN-0001", "--by", "Reviewer One", "--date", "2026-02-05"],
           ["reject", "PLN-0003", "--by", "Reviewer One", "--date", "2026-02-06", "--reason", "Not worth doing yet."],
           ["approve", "PLN-0003", "--by", "Reviewer One", "--date", "2026-02-20"]]
    if plan_hash:
        out.append(["approve", plan_hash, "--by", "Reviewer One", "--date", "2026-03-01", "--as-of", AS_OF, *SNAPS])
    return out


def go(argv, dest):
    code, out, err = run([*argv, "--data", dest])
    if code not in (0, 3):
        raise RuntimeError(f"{argv[0]} exited {code}: {out[:300]} {err[:300]}")
    return out


def build(dest):
    """Make the folder at dest; every command must exit 0 or 3 (a note), else RuntimeError names it."""
    dest = Path(dest)
    dest.mkdir(exist_ok=True)
    for argv in steps(None):
        go(argv, dest)
    said = json.loads(go(["plan", "--as-of", AS_OF, *SNAPS, "--json"], dest))
    go(steps(said["data"]["plan_sha256"])[-1], dest)
    return dest


def main(argv):
    if argv == ["--ship"]:
        work = tmp()
        try:
            made = build(work / "examples")
            for kind in KINDS:
                shutil.rmtree(EXAMPLES / kind, ignore_errors=True)
                shutil.copytree(made / kind, EXAMPLES / kind)
        finally:
            release(work)
        return 0
    if len(argv) == 1 and not argv[0].startswith("-"):
        build(argv[0])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
