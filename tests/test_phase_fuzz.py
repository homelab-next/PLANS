"""A seeded fuzz of `plans phase`: hostile GOALS documents, catalogues, PATH answers, limits, outcomes and arguments. Never a traceback;
every exit is 0, 2 or 3; every document it makes is whole (the library's own check, and HUB's independent checker where HUB is beside).

    PLANS_FUZZ=N        how many seeds (default 40)
    PLANS_FUZZ_START=K  the first seed
"""
import json
import os
import random
import unittest

from planslib import phasereg
from planslib.spine import phasedoc

from . import phasekit as k
from .support import tmp, write

WORDS = ["", " ", "a b", "../../x", "/etc/hosts", "\u202e", "x" * 500, "hunt:", ":x", "hunt:T1 ; rm", "path:", "path:A b", "path:account", "path:host",
         "hunt:T1", "hunt:T2", "harden:M1", "clear:T1", "foo:bar", "C:\\Users\\x", "deadbeef1234", "2026-12-14T09:00:00Z", "nul\x00x", "scheduled-tasks",
         "HUNT:T1", "assess:state:M1", "\ud800", "ＴＴ", "eval:ROW-x", "path:-x", "path:" + "a" * 70]
IDS = ["GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-01", "GOAL-X", "goal", "GOAL-" + "9" * 120, "GOAL-LOE-0003-O-02"]


def pick(rng, pool, low=0, high=4):
    return [rng.choice(pool) for _ in range(rng.randint(low, high))]


def hostile(rng, d, number):
    paths, args = [], []
    goals = [{"id": rng.choice(IDS), "concerns": pick(rng, WORDS), "measure": rng.choice([None, k.measure(), {"id": "m", "indicator": "", "target": 1.5}, {"id": 5}, "x"])}
             for _ in range(rng.randint(0, 4))]
    try:
        paths.append(k.goals_doc(d, goals, states={g["id"]: rng.choice(["current", "current", "retired", "proposed"]) for g in goals}))
    except (ValueError, TypeError):
        pass
    for library in rng.sample(["hunt", "harden", "clear", "assess", "foo"], rng.randint(0, 4)):
        cat = k.catalogue(d, library, {rng.choice(["T1", "T2", "M1", "state:M1", "x y", "T1"]): rng.choice(["Title", "/etc/hosts", "x" * 600, "deadbeef1234"]) for _ in range(rng.randint(0, 3))})
        if rng.random() < 0.15:
            doc = json.loads(cat.read_text())
            doc["items"].append({"id": "T1", "sha256": "0" * 64})
            cat.write_text(json.dumps(doc))
        paths.append(cat)
    if rng.random() < 0.5:
        body = rng.choice(['have = ["address", "Bad Type", 3]\n', "max_steps_per_goal = 0\n", "max_steps_per_goal = 2\n", 'exclude = ["hunt:T1", 5]\n',
                           'waits = [{ ref = "hunt:T1", for = "clear:T1" }, { ref = "clear:T1", for = "hunt:T1" }]\n', 'rank = [{ goal = "GOAL-LOE-0001-E-01", impact = 9 }]\n',
                           'order = ["clear", "hunt"]\n', 'bogus = 1\n', 'ask = "touch x"\n'])
        paths.append(k.limits(d, body, name=f"limits-{number}.toml", ident=rng.choice(["lim-a", "bad id", "lim-b"])))
    if rng.random() < 0.4:
        env = {"schema": "library-answer/1", "ok": rng.choice([True, False, 1]), "library": rng.choice(["path", "hunt"]),
               "data": rng.choice([None, 3, {"explore": rng.choice([None, [], {"starts": [{"type": "address"}], "goals": [{"goal": {"kind": "type", "type": "account"}, "routes": rng.choice([[], ["r"], [1], "x"]), "reason": rng.choice([None, 5, "no route"])}],
                                                                       "routes": rng.choice([[], [{"id": "r", "hops": [{"pivot": rng.choice(["a", 5, "x" * 200])}], "hop_count": rng.choice([1, "x", None])}], "y"])}])}])}
        paths.append(write(d, "answer.json", env))
    if rng.random() < 0.3:
        paths.append(write(d, "junk.json", rng.choice([b"{", b"\xff\xfe", b"[]", b"null", b'{"schema": 3}', b'{"a": 1.5}']) ))
    if rng.random() < 0.3:
        paths.append(write(d, "owner.txt", "\n".join(w for w in pick(rng, WORDS, 1, 5) if "\ud800" not in w) + "\n"))
    if rng.random() < 0.4:
        paths.append(write(d, "outcome.toml", f'schema = "phase-outcome/1"\nresult = "{rng.choice(["done", "partly", "bogus"])}"\nby = "person:a"\nmade_at = "2026-12-15T10:00:00Z"\n[item]\nlibrary = "plans"\nid = "STEP-0001"\nsha256 = "{"1" * 64}"\n'))
    for word in rng.sample(["--have", "--criteria", "--ask"], rng.randint(0, 2) if rng.random() < 0.3 else 0):
        args += [word, rng.choice(["address", "host", "Bad", "CRT-1", "path=true", "path=", "x"])]
    return paths, args


class Fuzz(unittest.TestCase):
    def test_hostile_input_is_never_a_traceback_and_every_document_is_whole(self):
        start, count = int(os.environ.get("PLANS_FUZZ_START", "0")), int(os.environ.get("PLANS_FUZZ", "40"))
        lint = k.hub_lint()
        reg = phasereg.default()
        shares = {0: 0, 2: 0, 3: 0}
        for seed in range(start, start + count):
            rng = random.Random(seed)
            d = tmp(self)
            paths, args = hostile(rng, d, seed)
            if rng.random() < 0.3 and paths:
                paths.append(paths[0])
            code, data, text, err = k.run([*paths, *args, "--case", k.CASE, "--made-at", k.T1])
            with self.subTest(seed=seed):
                self.assertIn(code, (0, 2, 3), (code, err[-300:]))
                self.assertNotIn("Traceback", text + err)
                shares[code] += 1
                if code == 2:
                    continue
                self.assertIsNotNone(data, text[:200])
                again = k.run([*reversed(paths), *args, "--case", k.CASE, "--made-at", k.T1])[2]
                self.assertEqual(again, text, "the same inputs in another order gave other bytes")
                doc = write(d, "PLANS_20261214T090000Z.md", text)
                problems, notes = phasedoc.check(str(doc), None, registry=reg)
                self.assertEqual(problems, [], problems[:3])
                if lint is not None:
                    regfile = k.REPO / "planslib" / "spine" / "data" / "registry.toml"
                    found, _ = lint.check_file(str(doc), str(regfile))
                    self.assertEqual(found, [], found[:3])
                    if seed % 4 == 0:
                        withs, _ = lint.check_with_inputs(str(doc), [str(p) for p in paths], str(regfile))
                        self.assertEqual(withs, [], withs[:3])
        print(f"phase fuzz: {count} seeds from {start}, exits {shares}")


if __name__ == "__main__":
    unittest.main()
