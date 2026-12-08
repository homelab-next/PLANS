"""The invented end-to-end scenarios (data/scenarios): each runs its steps in a temporary folder and its expectations hold."""
import unittest

from planslib import scenarios


class Scenarios(unittest.TestCase):
    def test_there_are_at_least_six_and_each_holds(self):
        names = scenarios.names()
        self.assertGreaterEqual(len(names), 6)
        for name in names:
            with self.subTest(name):
                result = scenarios.run_one(name)
                self.assertEqual(result["problems"], [])

    def test_the_scenarios_cover_the_design_rows(self):
        self.assertTrue({"ranking-ties", "blocked-chain", "suggested-inputs", "collection-plan", "overdue-stale-decision",
                         "waits-for-cycle", "hostile-text", "superseded-missing", "plan-decision"} <= set(scenarios.names()))

    def test_a_scenario_that_does_not_hold_is_reported(self):
        import json
        from unittest import mock
        real = scenarios.command

        def wrong(argv):
            code, document = real(argv)
            return (0 if code == 1 else code), document
        with mock.patch.object(scenarios, "command", wrong):
            self.assertTrue(scenarios.run_one("waits-for-cycle")["problems"])

    def test_the_command_prints_the_names(self):
        document, code = scenarios.answer(scenarios.run_all())
        self.assertEqual(code, 0)
        self.assertEqual(document["data"]["failed"], 0)


if __name__ == "__main__":
    unittest.main()
