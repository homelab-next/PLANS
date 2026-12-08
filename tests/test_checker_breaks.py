"""The independent checker refuses every deliberate break (planslib/breaks.py): of a stored folder and of a printed plan. The
scenarios make them on their own folders (tests.test_scenarios); here they are made on the shipped examples, and a checker that
sees nothing is caught."""
import json
import unittest
from unittest import mock

from planslib import breaks, lint, scenarios
from .support import EXAMPLES, examples_copy, inproc

AS_OF = "2026-06-01"


class Breaks(unittest.TestCase):
    def test_every_stored_break_is_refused_on_the_examples_and_every_noted_one_only_noted(self):
        base_problems, base_notes = lint.check_folder(EXAMPLES, as_of=AS_OF)
        self.assertEqual(base_problems, [])
        made = 0
        for table in (breaks.STORED, breaks.NOTED):
            for name in table:
                with self.subTest(name):
                    root = examples_copy(self)
                    wanted = breaks.apply(root, name)
                    self.assertIsNotNone(wanted, "the examples hold everything a break needs")
                    made += 1
                    problems, notes = lint.check_folder(root, as_of=AS_OF)
                    if table is breaks.STORED:
                        self.assertTrue([p for p in problems if p.startswith(tuple(c + " " for c in wanted))], (wanted, problems[:3]))
                    else:
                        self.assertEqual(problems, [])
                        self.assertTrue([n for n in notes if n not in base_notes and any(w in n for w in wanted)], wanted)
        self.assertGreaterEqual(made, 20)

    def test_every_printed_plan_break_is_refused_on_the_examples(self):
        code, found, _ = inproc(["plan", "--as-of", AS_OF])
        plan, states = found["data"], lint.derive_states(EXAMPLES, AS_OF)
        self.assertEqual(lint.check_plan(plan, EXAMPLES, as_of=AS_OF), [])
        for name in breaks.PLAN:
            with self.subTest(name):
                broken = json.loads(json.dumps(plan))
                wanted = breaks.apply_plan(broken, name, states)
                if wanted is None:
                    self.assertIn(name, ("a suggested item ranked with its own inputs", "the suggested label removed"), name)
                    continue
                found = lint.check_plan(broken, EXAMPLES, as_of=AS_OF)
                self.assertTrue([p for p in found if p.startswith(tuple(c + " " for c in wanted))], (wanted, found[:3]))

    def test_the_scenarios_make_ten_breaks_each_and_a_blind_checker_is_caught(self):
        results = scenarios.run_all()
        self.assertTrue(results)
        for result in results:
            self.assertGreaterEqual(result["breaks"], 10, result["name"])
            self.assertEqual(result["problems"], [], result["name"])
        with mock.patch.object(lint, "check_folder", lambda *a, **k: ([], [])), \
                mock.patch.object(lint, "check_plan", lambda *a, **k: []):
            blind = scenarios.run_one("blocked-chain")
        self.assertTrue([p for p in blind["problems"] if "did not" in p])

    def test_a_write_that_would_add_a_hard_problem_is_refused_and_nothing_is_written(self):
        root = examples_copy(self)
        before = sorted(p.name for p in (root / "items").iterdir())
        with mock.patch("planslib.checkhook.lint.check_folder", lambda *a, **k: (["N41 a cycle the write would add"], [])
                        if "decisions/DEC-0005.json" in (k.get("view") or {}) else ([], [])):
            code, found, _ = inproc(["approve", "PLN-0004", "--by", "R", "--date", "2026-06-02", "--data", root])
        self.assertEqual(sorted(p.name for p in (root / "items").iterdir()), before)
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertEqual(found["error"]["problems"], ["N41 a cycle the write would add"])
        self.assertFalse((root / "decisions" / "DEC-0005.json").exists())

    def test_a_damaged_folder_can_still_be_written_to(self):
        root = examples_copy(self)
        record = root / "items" / "PLN-0004.json"
        record.write_text(record.read_text(encoding="utf-8").replace('"effort": 3', '"effort": 4', 1),
                          encoding="utf-8")                      # a hash that no longer recomputes
        self.assertTrue(lint.check_folder(root)[0])
        code, found, _ = inproc(["approve", "PLN-0001", "--by", "R", "--date", "2026-06-02", "--data", root])
        self.assertEqual((code, found["data"]["written"]), (3, True))      # served with the folder's damage, and written


if __name__ == "__main__":
    unittest.main()
