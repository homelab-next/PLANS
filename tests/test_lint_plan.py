"""derive_plan, from the records alone: the design's worked example, the order, blocking, suggested inputs, other criteria
and every gap with its exact wording. Written before the checker."""
import unittest

from planslib import lint
from . import lintdata as L


def ids(rows):
    return [r["id"] for r in rows]


class Folders(unittest.TestCase):
    def plan(self, items, outcomes=(), decisions=(), crit=(), **kw):
        path = L.folder_of(self, L.build(items, list(crit), outcomes, decisions))
        return lint.derive_plan(path, **kw)


class WorkedExample(Folders):
    def setUp(self):
        self.items = [L.item(1, impact=4, urgency=5, effort=2, due="2026-03-01"), L.item(2, urgency=3, due="2026-02-01"),
                      L.item(3, impact=5, urgency=2, effort=4, due="2026-04-01"), L.item(4)]

    def test_the_design_scores_and_order(self):
        # the design's table says 17 for PLN-0003, but its own arithmetic 3×5 + 2×2 − 1×4 is 15 (a slip in the table): the
        # formula rules, and the order the design gives (20, then PLN-0003, then 12 by due, then 12 with a null due) holds
        plan = self.plan(self.items)
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0001", "PLN-0003", "PLN-0002", "PLN-0004"])
        self.assertEqual({r["id"]: r["score"] for r in plan["ranked_items"]},
                         {"PLN-0001": 20, "PLN-0003": 15, "PLN-0002": 12, "PLN-0004": 12})
        rows = {r["id"]: r for r in plan["ranked_items"]}
        self.assertEqual(rows["PLN-0001"]["arithmetic"], "3×4 + 2×5 − 1×2 = 20")
        self.assertEqual(rows["PLN-0003"]["arithmetic"], "3×5 + 2×2 − 1×4 = 15")
        self.assertEqual(rows["PLN-0002"]["arithmetic"], "3×3 + 2×3 − 1×3 = 12")
        self.assertEqual(rows["PLN-0004"]["arithmetic"], "3×3 + 2×3 − 1×3 = 12")

    def test_inputs_as_used(self):
        plan = self.plan(self.items)
        self.assertEqual(plan["inputs"]["PLN-0002"], {"impact": 3, "urgency": 3, "effort": 3})
        self.assertEqual(plan["inputs"]["PLN-0003"], {"impact": 5, "urgency": 2, "effort": 4})
        self.assertEqual(plan["criteria_id"], "default")
        self.assertEqual(plan["criteria_weights"], {"w_impact": 3, "w_urgency": 2, "w_effort": 1})

    def test_the_same_records_give_the_same_plan_in_any_file_order(self):
        a = self.plan(self.items)
        b = self.plan(list(reversed(self.items)))
        self.assertEqual(a, b)


class Order(Folders):
    def test_ties_by_due_then_id(self):
        plan = self.plan([L.item(3, impact=3, urgency=3, effort=3, due="2026-02-01"),
                          L.item(2, impact=3, urgency=3, effort=3, due="2026-02-01"),
                          L.item(1, impact=3, urgency=3, effort=3, due="2026-03-01")])
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0002", "PLN-0003", "PLN-0001"])

    def test_a_null_due_is_last_among_equal_scores(self):
        plan = self.plan([L.item(1, due=None), L.item(2, due="2030-01-01"), L.item(3, due=None)])
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0002", "PLN-0001", "PLN-0003"])

    def test_a_higher_score_beats_an_earlier_due(self):
        plan = self.plan([L.item(1, impact=1, urgency=1, effort=5, due="2026-01-01"), L.item(2, impact=5, urgency=5, effort=1)])
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0002", "PLN-0001"])

    def test_an_effort_weight_lowers_the_score(self):
        plan = self.plan([L.item(1, impact=3, urgency=3, effort=5)])
        self.assertEqual(plan["ranked_items"][0]["score"], 3 * 3 + 2 * 3 - 1 * 5)

    def test_a_score_may_be_negative(self):
        plan = self.plan([L.item(1, impact=1, urgency=1, effort=5)], crit=[L.criteria(1, (0, 0, 10))], criteria="CRT-0001")
        self.assertEqual(plan["ranked_items"][0]["score"], -50)
        self.assertEqual(plan["ranked_items"][0]["arithmetic"], "0×1 + 0×1 − 10×5 = -50")


class Blocking(Folders):
    def test_a_blocked_chain_lists_the_ready_first_and_what_each_waits_for(self):
        items = [L.item(1, impact=1, urgency=1, effort=5), L.item(2, impact=5, urgency=5, effort=1, waits_for=["PLN-0001"]),
                 L.item(3, impact=5, urgency=5, effort=1, waits_for=["PLN-0002"])]
        plan = self.plan(items)
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0001", "PLN-0002", "PLN-0003"])
        self.assertEqual(plan["ready"], ["PLN-0001"])
        self.assertEqual(plan["blocked"], ["PLN-0002", "PLN-0003"])
        rows = {r["id"]: r for r in plan["ranked_items"]}
        self.assertEqual(rows["PLN-0002"]["waits_for"], ["PLN-0001"])
        self.assertEqual(rows["PLN-0003"]["waits_for"], ["PLN-0002"])
        self.assertEqual(rows["PLN-0003"]["state"], "blocked")
        self.assertEqual(ids(plan["next_steps"]), ["PLN-0001"])

    def test_done_unblocks_one_step_only(self):
        items = [L.item(1), L.item(2, waits_for=["PLN-0001"]), L.item(3, waits_for=["PLN-0002"])]
        plan = self.plan(items, outcomes=[L.outcome(1, items[0], "done")])
        self.assertEqual(plan["ready"], ["PLN-0002"])
        self.assertEqual(plan["blocked"], ["PLN-0003"])
        self.assertNotIn("PLN-0001", ids(plan["ranked_items"]))

    def test_an_item_waiting_on_a_dropped_item_stays_blocked(self):
        items = [L.item(1), L.item(2, waits_for=["PLN-0001"])]
        plan = self.plan(items, outcomes=[L.outcome(1, items[0], "dropped")])
        self.assertEqual(plan["blocked"], ["PLN-0002"])
        self.assertEqual(plan["ranked_items"][0]["waits_for"], ["PLN-0001"])
        self.assertEqual(plan["ready"], [])

    def test_a_missing_item_is_waited_for_and_stated_as_a_gap(self):
        plan = self.plan([L.item(1, waits_for=["PLN-0099"], impact=3, urgency=3, effort=3, due="2026-01-01", aligns=["goals:OBJ-0001"])])
        self.assertEqual(plan["blocked"], ["PLN-0001"])
        self.assertIn("PLN-0001: waits_for names missing item PLN-0099", plan["gaps"])

    def test_a_cycle_blocks_both_and_does_not_hang(self):
        plan = self.plan([L.item(1, waits_for=["PLN-0002"]), L.item(2, waits_for=["PLN-0001"])])
        self.assertEqual(plan["blocked"], ["PLN-0001", "PLN-0002"])

    def test_a_stale_outcome_counts_for_nothing(self):
        items = [L.item(1), L.item(2, waits_for=["PLN-0001"])]
        out = L.outcome(1, items[0], "done")
        out["item_sha256"] = "0" * 64
        L.seal(out, L.OUTCOME_KEYS)
        plan = self.plan(items, outcomes=[out])
        self.assertEqual(plan["blocked"], ["PLN-0002"])

    def test_the_later_outcome_wins_then_the_higher_number(self):
        items = [L.item(1), L.item(2, waits_for=["PLN-0001"])]
        plan = self.plan(items, outcomes=[L.outcome(1, items[0], "done", date="2026-02-01"),
                                          L.outcome(2, items[0], "dropped", date="2026-01-01")])
        self.assertEqual(plan["ready"], ["PLN-0002"])
        plan = self.plan(items, outcomes=[L.outcome(1, items[0], "done", date="2026-02-01"),
                                          L.outcome(2, items[0], "dropped", date="2026-02-01")])
        self.assertEqual(plan["blocked"], ["PLN-0002"])


class Suggested(Folders):
    def test_suggested_inputs_are_ranked_with_the_defaults(self):
        plan = self.plan([L.item(1, impact=5, urgency=5, effort=1, by_model=True), L.item(2, impact=4, urgency=4, effort=1)])
        self.assertEqual(plan["inputs"]["PLN-0001"], {"impact": 3, "urgency": 3, "effort": 3})
        rows = {r["id"]: r for r in plan["ranked_items"]}
        self.assertEqual(rows["PLN-0001"]["score"], 12)
        self.assertEqual(rows["PLN-0001"]["label"], "suggested")
        self.assertTrue(rows["PLN-0001"]["by_model"])
        self.assertEqual(rows["PLN-0002"]["label"], "draft")
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0002", "PLN-0001"])
        self.assertIn("PLN-0001: impact: 3 (default from criteria)", plan["gaps"])


class Labels(Folders):
    def test_an_approval_is_stated_and_a_rejection_is_not_a_state(self):
        items = [L.item(1), L.item(2)]
        plan = self.plan(items, decisions=[L.decision(1, items[0], "approve"), L.decision(2, items[1], "reject", reason="No.")])
        rows = {r["id"]: r for r in plan["ranked_items"]}
        self.assertEqual(rows["PLN-0001"]["label"], "stated")
        self.assertEqual(rows["PLN-0001"]["flags"], ["approved-stated"])
        self.assertEqual(rows["PLN-0002"]["label"], "draft")
        self.assertEqual(rows["PLN-0002"]["state"], "planned")

    def test_a_decision_on_another_version_counts_for_nothing(self):
        items = [L.item(1)]
        dec = L.decision(1, items[0], "approve")
        dec["target_sha256"] = "f" * 64
        plan = self.plan(items, decisions=[dec])
        self.assertEqual(plan["ranked_items"][0]["flags"], [])


class OtherCriteria(Folders):
    def setUp(self):
        self.items = [L.item(1, impact=5, urgency=1, effort=1), L.item(2, impact=1, urgency=5, effort=1), L.item(3)]
        self.crit = [L.criteria(1), L.criteria(2, (1, 4, 2), (2, 4, 5))]

    def test_weights_and_defaults_of_a_stored_criteria(self):
        plan = self.plan(self.items, crit=self.crit, criteria="CRT-0002")
        self.assertEqual(plan["criteria_id"], "CRT-0002")
        self.assertEqual(plan["criteria_weights"], {"w_impact": 1, "w_urgency": 4, "w_effort": 2})
        rows = {r["id"]: r for r in plan["ranked_items"]}
        self.assertEqual(rows["PLN-0001"]["score"], 1 * 5 + 4 * 1 - 2 * 1)
        self.assertEqual(rows["PLN-0002"]["score"], 1 * 1 + 4 * 5 - 2 * 1)
        self.assertEqual(plan["inputs"]["PLN-0003"], {"impact": 2, "urgency": 4, "effort": 5})
        self.assertEqual(rows["PLN-0003"]["arithmetic"], "1×2 + 4×4 − 2×5 = 8")
        self.assertEqual(ids(plan["ranked_items"]), ["PLN-0002", "PLN-0003", "PLN-0001"])

    def test_a_criteria_given_as_a_table(self):
        plan = self.plan(self.items, criteria=dict(self.crit[1]))
        self.assertEqual(plan["criteria_weights"]["w_urgency"], 4)

    def test_without_a_criteria_the_shipped_default_is_used_even_when_one_is_stored(self):
        plan = self.plan(self.items, crit=self.crit)
        self.assertEqual(plan["criteria_id"], "default")
        self.assertEqual(plan["criteria_weights"], {"w_impact": 3, "w_urgency": 2, "w_effort": 1})

    def test_a_criteria_that_is_not_stored_is_refused(self):
        with self.assertRaises(ValueError):
            self.plan(self.items, criteria="CRT-0009")

    def test_a_missing_input_a_wrong_type_and_an_out_of_range_input_are_read_as_the_default(self):
        items = [L.item(1, impact=9, urgency=True, effort=2.5)]
        plan = self.plan(items)
        self.assertEqual(plan["inputs"]["PLN-0001"], {"impact": 3, "urgency": 3, "effort": 3})
        items = [L.item(1, impact=0, urgency="4", effort=6)]
        self.assertEqual(self.plan(items)["inputs"]["PLN-0001"], {"impact": 3, "urgency": 3, "effort": 3})


class Gaps(Folders):
    def test_every_wording(self):
        recs = L.records()
        path = L.folder_of(self, recs)
        plan = lint.derive_plan(path)
        self.assertEqual(plan["gaps"], L.GAPS)

    def test_the_snapshots_add_their_gaps_and_nothing_else(self):
        path = L.folder_of(self, L.records())
        paths = L.write_snapshots(L.tmp(self))
        plan = lint.derive_plan(path, catalogues=paths)
        self.assertEqual(plan["gaps"], L.GAPS + L.CATALOGUE_GAPS)

    def test_an_unreadable_snapshot_counts_as_not_supplied(self):
        path = L.folder_of(self, L.records())
        bad = L.tmp(self) + "/nothing.json"
        self.assertEqual(lint.derive_plan(path, catalogues=[bad])["gaps"], L.GAPS)

    def test_overdue_is_stated_only_with_an_as_of(self):
        path = L.folder_of(self, L.records())
        self.assertFalse([g for g in lint.derive_plan(path)["gaps"] if "overdue" in g])
        got = [g for g in lint.derive_plan(path, as_of="2026-02-10")["gaps"] if "overdue" in g]
        self.assertEqual(got, ["item PLN-0002 is overdue (due 2026-02-01 before as-of 2026-02-10)",
                               "item PLN-0011 is overdue (due 2026-02-01 before as-of 2026-02-10)",
                               "item PLN-0012 is overdue (due 2026-01-15 before as-of 2026-02-10)"])

    def test_a_done_item_is_not_overdue(self):
        items = [L.item(1, due="2026-01-01")]
        plan = self.plan(items, outcomes=[L.outcome(1, items[0], "done")], as_of="2026-02-10")
        self.assertEqual(plan["ranked_items"], [])

    def test_a_snapshot_objective_with_only_dropped_work_has_no_planned_work(self):
        path = L.folder_of(self, L.records())
        plan = lint.derive_plan(path, catalogues=L.write_snapshots(L.tmp(self)))
        self.assertIn("objective OBJ-0003 has no planned work", plan["gaps"])


class CleanFolder(Folders):
    def setUp(self):
        self.path = L.folder_of(self, L.records())

    def test_states_and_flags(self):
        st = lint.derive_states(self.path, as_of="2026-02-10")
        self.assertEqual({int(k[4:]): v["state"] for k, v in st.items()}, L.STATES)
        self.assertEqual({int(k[4:]) for k, v in st.items() if v["overdue"]}, L.OVERDUE_AT_0210)
        self.assertEqual({int(k[4:]) for k, v in st.items() if v["approved-stated"]}, L.APPROVED)
        self.assertFalse(any(v["overdue"] for v in lint.derive_states(self.path).values()))

    def test_the_plan(self):
        plan = lint.derive_plan(self.path)
        self.assertEqual(plan["ready"], [f"PLN-{n:04d}" for n in L.READY])
        self.assertEqual(plan["blocked"], [f"PLN-{n:04d}" for n in L.BLOCKED])
        self.assertEqual(ids(plan["ranked_items"]), plan["ready"] + plan["blocked"])
        self.assertEqual({r["id"]: r["score"] for r in plan["ranked_items"]}, {f"PLN-{n:04d}": s for n, s in L.SCORES.items()})
        self.assertEqual(plan["alignment_map"], L.ALIGNMENT)
        self.assertEqual(ids(plan["next_steps"]), plan["ready"])
        self.assertEqual([r["id"] for r in plan["collection_plan"]], ["PLN-0012", "PLN-0013"])
        row = plan["collection_plan"][0]
        self.assertEqual((row["question"], row["source"], row["collector"], row["collect_by"]),
                         ("asq:ASQ-0001", "path:SRC-0001", "collecting role", "2026-02-15"))
        blocked = {r["id"]: r["waits_for"] for r in plan["ranked_items"] if r["id"] in plan["blocked"]}
        self.assertEqual(blocked["PLN-0006"], ["PLN-0005", "PLN-0099"])
        self.assertEqual(blocked["PLN-0015"], [])

    def test_a_done_a_dropped_and_a_superseded_item_are_not_ranked(self):
        plan = lint.derive_plan(self.path)
        for gone in ("PLN-0007", "PLN-0008", "PLN-0010"):
            self.assertNotIn(gone, ids(plan["ranked_items"]))


if __name__ == "__main__":
    unittest.main()
