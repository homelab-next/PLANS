"""The plan (design 5): ranked list with arithmetic, collection plan, alignment map, next steps, gaps and the hash."""
import json
import random
import unittest

from planslib.canon import sha256
from .records import criteria, item, outcome, put, sha
from .snapshots import doc
from .support import inproc, tmp, write


def plan(root, *extra):
    code, found, _ = inproc(["plan", "--data", root, *extra])
    return code, found


class Ranked(unittest.TestCase):
    def test_every_score_is_shown_with_its_arithmetic_and_the_design_example_orders(self):
        root = tmp(self)
        put(root, item(1, impact=4, urgency=5, effort=2))
        put(root, item(2, urgency=3, due="2026-03-01"))
        put(root, item(3, impact=5, urgency=2, effort=4))
        put(root, item(4))
        code, found = plan(root)
        rows = found["data"]["ranked_items"]
        self.assertEqual(code, 0)
        self.assertEqual([(r["id"], r["score"]) for r in rows], [("PLN-0001", 20), ("PLN-0003", 15), ("PLN-0002", 12), ("PLN-0004", 12)])
        self.assertEqual(rows[0]["arithmetic"], "3×4 + 2×5 − 1×2 = 20")
        self.assertEqual(rows[2]["arithmetic"], "3×3 + 2×3 − 1×3 = 12")
        self.assertIn("PLN-0002: impact: 3 (default from criteria)", found["data"]["gaps"])
        self.assertIn("PLN-0002: effort: 3 (default from criteria)", found["data"]["gaps"])
        self.assertEqual(found["data"]["criteria_id"], "default")
        self.assertEqual(found["data"]["criteria_weights"], {"w_impact": 3, "w_urgency": 2, "w_effort": 1})

    def test_blocked_items_follow_the_ready_ones_with_what_they_wait_for(self):
        root = tmp(self)
        put(root, item(1, impact=1, urgency=1, effort=5))
        put(root, item(2, impact=5, urgency=5, effort=1, waits_for=["PLN-0001"]))
        code, found = plan(root)
        rows = found["data"]["ranked_items"]
        self.assertEqual([(r["id"], r["state"]) for r in rows], [("PLN-0001", "planned"), ("PLN-0002", "blocked")])
        self.assertEqual(rows[1]["waits_for"], ["PLN-0001"])
        self.assertEqual([s["id"] for s in found["data"]["next_steps"]], ["PLN-0001"])

    def test_suggested_inputs_are_ranked_with_the_defaults_and_shown_as_suggested(self):
        root = tmp(self)
        put(root, item(1, impact=5, urgency=5, effort=1, by_model=True))
        code, found = plan(root)
        row = found["data"]["ranked_items"][0]
        self.assertEqual((row["score"], row["label"], row["by_model"]), (12, "suggested", True))
        self.assertEqual(row["arithmetic"], "3×3 + 2×3 − 1×3 = 12")        # ranked with the defaults, never its own inputs
        self.assertIn("PLN-0001: impact: 3 (default from criteria)", found["data"]["gaps"])
        self.assertTrue(any(n.startswith("suggested:") for n in found["notes"]))

    def test_superseded_dropped_and_done_items_are_not_ranked(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, replaces="PLN-0001"))
        put(root, item(3))
        put(root, item(4, impact=5))
        put(root, outcome(1, item="PLN-0003", item_sha256=sha("item", item(3)), outcome="dropped"))
        put(root, outcome(2, item="PLN-0004", item_sha256=sha("item", item(4, impact=5)), outcome="done"))
        code, found = plan(root)
        self.assertEqual([(r["id"], r["state"]) for r in found["data"]["ranked_items"]], [("PLN-0002", "planned")])

    def test_criteria_can_be_chosen_and_an_unknown_one_is_exit_2(self):
        root = tmp(self)
        put(root, item(1, impact=1, urgency=5, effort=5))
        put(root, item(2, impact=5, urgency=1, effort=1))
        put(root, criteria(1, w_impact=0, w_urgency=10, w_effort=0))
        code, found = plan(root, "--criteria", "CRT-0001")
        self.assertEqual(found["data"]["criteria_id"], "CRT-0001")
        self.assertEqual([r["id"] for r in found["data"]["ranked_items"]], ["PLN-0001", "PLN-0002"])
        self.assertEqual(found["data"]["ranked_items"][0]["arithmetic"], "0×1 + 10×5 − 0×5 = 50")
        code, found = plan(root, "--criteria", "CRT-0042")
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-id"))

    def test_the_plan_is_the_same_bytes_and_the_same_items_in_any_order_give_the_same_list(self):
        rng = random.Random(7)
        records = [item(n, impact=rng.choice([None, 1, 3, 5]), urgency=rng.choice([None, 2, 4]), effort=rng.choice([None, 1, 5]),
                        due=rng.choice([None, "2026-02-01", "2026-03-01"])) for n in range(1, 13)]
        orders = []
        for _ in range(3):
            root = tmp(self)
            shuffled = records[:]
            rng.shuffle(shuffled)
            for record in shuffled:
                put(root, record)
            orders.append(json.dumps(plan(root, "--as-of", "2026-02-15")[1], sort_keys=True))
        self.assertEqual(len(set(orders)), 1)

    def test_the_hash_covers_everything_but_itself_and_the_decisions(self):
        root = tmp(self)
        put(root, item(1))
        _, found = plan(root)
        data = dict(found["data"])
        digest = data.pop("plan_sha256")
        data.pop("decisions")
        self.assertEqual(sha256(data), digest)


class Sections(unittest.TestCase):
    def test_collection_plan_alignment_map_next_steps_and_gaps_with_snapshots(self):
        root, src = tmp(self), tmp(self)
        put(root, item(1, kind="collection", question="asq:ASQ-0001", source="path:logs", collector="Steward", collect_by="2026-03-01",
                       aligns=["goals:OBJ-0001", "goals:AUT-0001"]))
        put(root, item(2, kind="collection", question="asq:ASQ-0002", collect_by=None, source=None, collector=None, aligns=[]))
        put(root, item(3, aligns=["goals:OBJ-0002"], due="2026-01-01", owner=None))
        goals = write(src, "goals.json", doc("goals", items=[("OBJ-0001", "11" * 32), ("OBJ-0002", "22" * 32), ("OBJ-0003", "33" * 32)]))
        asq = write(src, "asq.json", doc("asq", items=[("ASQ-0001", "11" * 32), ("ASQ-0002", "22" * 32), ("ASQ-0003", "33" * 32)]))
        code, found = plan(root, "--as-of", "2026-02-01", "--catalogue", goals, "--catalogue", asq)
        data = found["data"]
        self.assertEqual(code, 0)       # a gap never gives exit 3
        self.assertEqual([(r["id"], r["question"], r["source"], r["collector"], r["collect_by"]) for r in data["collection_plan"]],
                         [("PLN-0001", "asq:ASQ-0001", "path:logs", "Steward", "2026-03-01"), ("PLN-0002", "asq:ASQ-0002", None, None, None)])
        self.assertEqual(data["alignment_map"], [{"objective": "OBJ-0001", "items": ["PLN-0001"]}, {"objective": "OBJ-0002", "items": ["PLN-0003"]}])
        # an objective no live item aligns to is a gap, not a row of the map
        self.assertEqual([s["id"] for s in data["next_steps"]], ["PLN-0003", "PLN-0001", "PLN-0002"])
        for gap in ("objective OBJ-0003 has no planned work", "question ASQ-0003 has no collection item",
                    "PLN-0002: item aligns to no objective", "PLN-0002: collection item has no source",
                    "PLN-0002: collection item has no collector", "PLN-0002: collection item has no collect_by date",
                    "PLN-0003: item has no owner", "PLN-0001: item has no due date",
                    "item PLN-0003 is overdue (due 2026-01-01 before as-of 2026-02-01)"):
            self.assertIn(gap, data["gaps"])

    def test_without_an_as_of_date_nothing_is_overdue_and_the_answer_says_so(self):
        root = tmp(self)
        put(root, item(1, due="2020-01-01"))
        _, found = plan(root)
        self.assertEqual(found["data"]["ranked_items"][0]["flags"], [])
        self.assertIn("overdue was not checked: no as-of date was given", found["notes"])
        self.assertIsNone(found["data"]["as_of"])

    def test_an_empty_data_folder_prints_an_empty_plan(self):
        root = tmp(self)
        code, found = plan(root)
        self.assertEqual((code, found["data"]["ranked_items"], found["data"]["gaps"]), (0, [], []))


class Gaps(unittest.TestCase):
    def test_gaps_lists_records_and_snapshot_gaps_and_exits_0(self):
        root, src = tmp(self), tmp(self)
        put(root, item(1, owner=None, aligns=[]))
        goals = write(src, "goals.json", doc("goals", items=[("OBJ-0007", "11" * 32)]))
        code, found, _ = inproc(["gaps", "--data", root, "--catalogue", goals])
        self.assertEqual(code, 0)
        rows = {r["id"]: r for r in found["data"]["items"]}
        self.assertEqual(rows["PLN-0001"]["gaps"][:3], ["item aligns to no objective", "item has no owner", "item has no due date"])
        self.assertEqual(rows["OBJ-0007"]["gaps"], ["objective OBJ-0007 has no planned work"])


if __name__ == "__main__":
    unittest.main()
