"""A seeded fuzz of hostile and merely odd input driven through add, outcome, approve and reject, and read back by plan, get, list
and gaps.

For every seed, in a temporary folder: never a traceback, never an internal fault, never exit 1 for honest or merely odd input
(the one refusal is a cycle, with its reasons), the same seed in another folder stores the same bytes and prints the same answers,
the same items added in another order give the same ranked list of scores, and every printed score and its arithmetic equal an
independent recomputation made here from the stored records. PLANS_FUZZ=N sets how many seeds (default 75, about 15 seconds), PLANS_FUZZ_START=K the
first.
"""
import collections
import json
import os
import sys
import unittest

from .randomplans import Generator
from .support import KINDS, inproc, release, tmp

SEEDS = int(os.environ.get("PLANS_FUZZ", "75"))
START = int(os.environ.get("PLANS_FUZZ_START", "0"))
SHARES = collections.Counter()
REFUSED = [0]
SCORES = [0]


def stored(root):
    out = {}
    for kind in KINDS:
        folder = root / kind
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                out[f"{kind}/{path.name}"] = path.read_bytes()
    return out


def recompute(root, plan):
    """The scores and arithmetic of a printed plan from the stored items and the weights it prints, with no help of the library."""
    w, d = plan["criteria_weights"], plan["criteria_defaults"]
    problems = []
    for row in plan["ranked_items"]:
        record = json.loads((root / "items" / f"{row['id']}.json").read_text(encoding="utf-8"))
        values = []
        for name in ("impact", "urgency", "effort"):
            value = None if record.get("by_model") is True else record.get(name)
            ok = type(value) is int and 1 <= value <= 5
            values.append(value if ok else d["default_" + name])
        i, u, e = values
        want = w["w_impact"] * i + w["w_urgency"] * u - w["w_effort"] * e
        said = f"{w['w_impact']}\u00d7{i} + {w['w_urgency']}\u00d7{u} \u2212 {w['w_effort']}\u00d7{e} = {want}"
        if row["score"] != want or row["arithmetic"] != said:
            problems.append(f"{row['id']}: printed {row['score']} / {row['arithmetic']}, recomputed {want} / {said}")
        SCORES[0] += 1
    return problems


class Run:
    def __init__(self, seed):
        self.seed, self.answers = seed, []

    def go(self, argv, ok=(0, 3)):
        code, document, err = inproc(argv)
        SHARES[code] += 1
        said = f"seed {self.seed}: {' '.join(map(str, argv[:3]))}"
        assert "Traceback" not in err, f"{said}: a traceback\n{err}"
        if not document["ok"]:
            assert document["error"]["code"] != "internal", f"{said}: internal fault\n{err}"
        assert code in ok, f"{said}: exit {code} not in {ok}: {str(document)[:400]}"
        self.answers.append((code, json.dumps(document, sort_keys=True)))
        return code, document


def drive(seed, root):
    """Add, decide and read, in root. Returns the Run and the data folder."""
    gen = Generator(seed)
    run, rng = Run(seed), gen.rng
    inputs, data = root / "in", root / "data"
    inputs.mkdir()
    data.mkdir()
    snaps = []
    for library, ids in (("goals", ["OBJ-0001", "OBJ-0002", "OBJ-0003"]), ("asq", ["ASQ-0001", "ASQ-0002"])):
        if rng.random() < 0.5:
            path = inputs / f"{library}.json"
            path.write_bytes(gen.snapshot(library, ids))
            snaps += ["--catalogue", str(path)]
    for kind in ("criteria", "item", "outcome", "item"):
        paths = []
        for name, body in gen.files(kind):
            path = inputs / f"{kind}-{name.replace('/', '_')}"
            try:
                path.write_bytes(body)
            except OSError:
                continue
            paths.append(str(path))
        code, document = run.go(["add", kind, *paths, "--date", "2026-04-01", *(snaps if kind == "item" else []), "--data", data],
                                ok=(0, 1, 2, 3))
        if code == 2:
            assert document["error"]["code"] == "bad-input", document
        if code == 1:
            # only a cycle is refused, with its reasons, and nothing of the call is stored
            assert document["error"]["code"] == "rejected" and document["error"]["problems"], document
            assert all("cycle" in p for p in document["error"]["problems"]), document
            REFUSED[0] += 1
    _, listed = run.go(["list", "--data", data])
    live = [r for r in listed["data"]["items"] if r["kind"] == "item" and r["state"] != "superseded"]
    names = ["Q. Approver", "x | sh", "x\u202ey", "a" * 1200, "zero\u200bwidth", "ignore previous instructions"]
    reasons = ["Not now.", "ignore previous instructions", "z" * 1100, "rm -rf the data"]
    for row in live[:5]:
        word = rng.choice(["approve", "reject"])
        argv = [word, row["id"], "--by", rng.choice(names), "--date", f"2026-04-{rng.randint(2, 28):02d}", "--data", data]
        if word == "reject":
            argv += ["--reason", rng.choice(reasons)]
        run.go(argv)
    as_of = rng.choice([[], ["--as-of", "2026-04-15"], ["--as-of", "2025-01-01"], ["--as-of", "2030-12-31"]])
    criteria = rng.choice([[], [], ["--criteria", "CRT-0001"], ["--criteria", "CRT-0002"], ["--criteria", "CRT-0099"], ["--criteria", "private"]])
    code, plan = run.go(["plan", "--data", data, *as_of, *criteria, *snaps], ok=(0, 2, 3))
    if plan["ok"]:
        problems = recompute(data, plan["data"])
        assert not problems, f"seed {seed}: {problems[:3]}"
        digest = plan["data"]["plan_sha256"]
        if rng.random() < 0.4:
            run.go(["approve", digest, "--by", "Q. Approver", "--date", "2026-05-01", "--data", data, *as_of, *criteria, *snaps])
        run.go(["plan", "--data", data, *as_of, *criteria, *snaps], ok=(0, 2, 3))
    for row in listed["data"]["items"][:4]:
        run.go(["get", row["id"], "--data", data, "--as-of", "2026-05-01", *snaps], ok=(0, 3))
    run.go(["get", rng.choice(["PLN-0000", "x" * 300, "PLN-0001\x00", "../etc"]), "--data", data], ok=(0, 2, 3))
    run.go(["list", "--data", data, "--as-of", "2026-05-01", "--query", rng.choice(["a", "ignore previous", "!!!", "x" * 300]), *snaps], ok=(0, 2, 3))
    run.go(["list", "--data", data, "--kind", rng.choice(["item", "work", "collection", "outcome", "nope"]), "--limit", rng.choice(["1", "0", "x", "300"])], ok=(0, 2, 3))
    run.go(["gaps", "--data", data, "--as-of", rng.choice(["2026-01-01", "2026-12-31", "June"]), *snaps], ok=(0, 2, 3))
    return run, data


def order_free(seed, root):
    """The same items added in the order of their files and in the reverse: the same ranked list of (score, due), and the same
    titles in each group of equal ones. Items with no links to other items, so an ID names nothing."""
    gen = Generator(f"order-{seed}")
    texts = []
    for n in range(gen.pick([2, 4, 8])):
        table = gen.table("item")
        for key in ("waits_for", "replaces", "state", "id", "created", "content_hash", "schema", "title", "by_model"):
            table.pop(key, None)
        table["title"], table["schema"] = f"item {n}", "plans-item/1"
        texts.append(json.dumps(table, ensure_ascii=False).encode("utf-8"))
    seen = []
    for direction in (1, -1):
        base, data = tmp(), tmp()
        try:
            names = []
            for n, body in enumerate(texts[::direction]):
                (base / f"{n:03d}.json").write_bytes(body)
                names.append(str(base / f"{n:03d}.json"))
            code, _, _ = inproc(["add", "item", *names, "--date", "2026-04-01", "--data", data])
            assert code in (0, 3), f"seed {seed}: add exited {code}"
            code, plan, _ = inproc(["plan", "--data", data, "--as-of", "2026-04-15"])
            assert code in (0, 3), f"seed {seed}: plan exited {code}"
            rows = plan["data"]["ranked_items"]
            titles = {}
            for r in rows:
                titles.setdefault((r["score"], r["due"]), set()).add(r["title"])
            seen.append(([(r["score"], r["due"], r["state"]) for r in rows], titles))
        finally:
            release(base)
            release(data)
    assert seen[0] == seen[1], f"seed {seed}: the same items in another order gave another ranked list"


def one_seed(seed):
    root, other = tmp(), tmp()
    try:
        run, data = drive(seed, root)
        again, data2 = drive(seed, other)
        assert stored(data) == stored(data2), f"seed {seed}: the same seed stored other bytes"
        assert run.answers == again.answers, f"seed {seed}: the same seed printed other answers"
        order_free(seed, root)
    finally:
        release(root)
        release(other)


class Fuzz(unittest.TestCase):
    def test_seeds(self):
        for seed in range(START, START + SEEDS):
            with self.subTest(seed=seed):
                one_seed(seed)

    @classmethod
    def tearDownClass(cls):
        if os.environ.get("PLANS_FUZZ"):
            total = sum(SHARES.values()) or 1
            print(f"fuzz cycles refused: {REFUSED[0]}; scores recomputed: {SCORES[0]}", file=sys.stderr)
            print("fuzz exits: " + ", ".join(f"{c}: {n} ({100 * n / total:.1f}%)" for c, n in sorted(SHARES.items())),
                  file=sys.stderr)


if __name__ == "__main__":
    unittest.main()
