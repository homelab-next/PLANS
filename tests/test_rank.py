"""The ranking arithmetic, written before the code: integers only, the design's worked example, the order and its ties,
blocking and the suggested inputs (design 3)."""
import unittest

from planslib import rank

DEFAULT = {"w_impact": 3, "w_urgency": 2, "w_effort": 1, "default_impact": 3, "default_urgency": 3, "default_effort": 3}


def item(ident, impact=None, urgency=None, effort=None, due=None, by_model=False):
    return {"id": ident, "impact": impact, "urgency": urgency, "effort": effort, "due": due, "by_model": by_model}


class Arithmetic(unittest.TestCase):
    def test_the_score_is_weighted_impact_plus_urgency_minus_effort(self):
        self.assertEqual(rank.score(DEFAULT, 4, 5, 2), 20)
        self.assertEqual(rank.score(DEFAULT, 5, 2, 4), 15)   # the design prints 17: 15+4-4 is 15
        self.assertEqual(rank.score(DEFAULT, 3, 3, 3), 12)

    def test_the_arithmetic_is_shown_as_the_design_writes_it(self):
        self.assertEqual(rank.arithmetic(DEFAULT, 4, 5, 2), "3×4 + 2×5 − 1×2 = 20")
        self.assertEqual(rank.arithmetic({**DEFAULT, "w_effort": 10}, 1, 1, 5), "3×1 + 2×1 − 10×5 = -45")

    def test_a_missing_input_is_read_as_the_default_for_all_three(self):
        got = rank.read_inputs(item("PLN-0004"), DEFAULT)
        self.assertEqual((got.impact, got.urgency, got.effort), (3, 3, 3))
        self.assertEqual(got.defaulted, ["impact", "urgency", "effort"])
        self.assertEqual(got.score, 12)
        got = rank.read_inputs(item("PLN-0002", urgency=3), DEFAULT)
        self.assertEqual((got.impact, got.urgency, got.effort, got.defaulted), (3, 3, 3, ["impact", "effort"]))

    def test_criteria_with_other_defaults_and_weights(self):
        crit = {**DEFAULT, "w_effort": 0, "default_effort": 5, "default_impact": 1}
        got = rank.read_inputs(item("PLN-0001"), crit)
        self.assertEqual((got.impact, got.effort, got.score), (1, 5, 3 * 1 + 2 * 3))

    def test_suggested_inputs_are_ranked_with_the_defaults(self):
        got = rank.read_inputs(item("PLN-0001", 5, 5, 1, by_model=True), DEFAULT)
        self.assertEqual((got.impact, got.urgency, got.effort, got.score), (3, 3, 3, 12))
        self.assertTrue(got.suggested)
        self.assertEqual(got.defaulted, ["impact", "urgency", "effort"])

    def test_only_integers_are_used(self):
        for bad in (True, 3.0, "3", 0, 6, -1, None):
            self.assertEqual(rank.read_inputs(item("PLN-0001", bad), DEFAULT).impact, 3, bad)


class Order(unittest.TestCase):
    def rows(self, *items):
        return [{"id": i["id"], "score": rank.read_inputs(i, DEFAULT).score, "due": i["due"], "state": i.get("state", "planned")}
                for i in items]

    def test_the_design_worked_example(self):
        rows = self.rows(item("PLN-0001", 4, 5, 2), item("PLN-0002", None, 3, None, due="2026-03-01"),
                         item("PLN-0003", 5, 2, 4), item("PLN-0004"))
        self.assertEqual([r["id"] for r in rank.order(rows)], ["PLN-0001", "PLN-0003", "PLN-0002", "PLN-0004"])

    def test_score_then_earlier_due_null_last_then_lower_id(self):
        rows = self.rows(item("PLN-0009", due="2026-01-01"), item("PLN-0003"), item("PLN-0002"),
                         item("PLN-0005", due="2025-12-31"), item("PLN-0010", 5, 5, 1))
        self.assertEqual([r["id"] for r in rank.order(rows)],
                         ["PLN-0010", "PLN-0005", "PLN-0009", "PLN-0002", "PLN-0003"])

    def test_the_lower_id_is_the_lower_number(self):
        rows = self.rows(item("PLN-10000"), item("PLN-9999"))
        self.assertEqual([r["id"] for r in rank.order(rows)], ["PLN-9999", "PLN-10000"])

    def test_blocked_items_follow_the_ready_ones_whatever_their_score(self):
        rows = self.rows(item("PLN-0001", 5, 5, 1), item("PLN-0002"))
        rows[0]["state"] = "blocked"
        self.assertEqual([r["id"] for r in rank.order(rows)], ["PLN-0002", "PLN-0001"])

    def test_done_items_come_last(self):
        rows = self.rows(item("PLN-0001", 5, 5, 1), item("PLN-0002"), item("PLN-0003", 1, 1, 5))
        rows[0]["state"] = "done-stated"
        rows[1]["state"] = "blocked"
        self.assertEqual([r["id"] for r in rank.order(rows)], ["PLN-0003", "PLN-0002", "PLN-0001"])

    def test_the_same_items_in_any_order_give_one_list(self):
        import itertools
        rows = self.rows(item("PLN-0001", 2, 2, 2), item("PLN-0002", 2, 2, 2), item("PLN-0003", 5, 1, 1, due="2026-02-02"),
                         item("PLN-0004", 5, 1, 1))
        first = [r["id"] for r in rank.order(rows)]
        for shuffled in itertools.permutations(rows):
            self.assertEqual([r["id"] for r in rank.order(list(shuffled))], first)


if __name__ == "__main__":
    unittest.main()
