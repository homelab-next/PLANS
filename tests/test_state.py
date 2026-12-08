"""The store and the derived state: states, flags, blocking, cycles, standing of outcomes and decisions (design 5)."""
import json
import unittest

from planslib import state, store
from .records import criteria, decision, item, outcome, put, sha
from .support import tmp


def derive(root, as_of=None):
    folder = store.read(str(root))
    return folder, state.derive(folder, as_of)


class Store(unittest.TestCase):
    def test_a_stored_state_or_unknown_key_is_ignored_and_reported(self):
        root = tmp(self)
        record = item(1)
        record["state"] = "done-stated"
        record["trust_status"] = "tested"
        put(root, record)
        folder, d = derive(root)
        self.assertEqual(d.state["PLN-0001"], "planned")
        self.assertNotIn("state", folder.get("item", "PLN-0001").fields)
        self.assertTrue(any("unknown keys in PLN-0001 ignored" in n for n in folder.notes))

    def test_the_two_hashes_are_over_the_defined_keys_and_a_hand_key_changes_neither(self):
        root = tmp(self)
        record = item(1)
        a = sha("item", record)
        record["state"] = "x"
        self.assertEqual(sha("item", record), a)
        put(root, record)
        folder, _ = derive(root)
        self.assertEqual(folder.get("item", "PLN-0001").sha256, a)
        self.assertEqual(folder.notes and [n for n in folder.notes if "content_hash" in n], [])
        wrong = item(2, content_hash="0" * 64)
        put(root, wrong)
        folder, _ = derive(root)
        self.assertTrue(any("content_hash of PLN-0002 is not the hash of its content" in n for n in folder.notes))

    def test_a_file_that_is_not_a_record_or_an_id_in_two_files_is_left_out(self):
        root = tmp(self)
        put(root, item(1))
        (root / "items" / "junk.json").write_text("not json", encoding="utf-8")
        (root / "items" / "PLN-0001-copy.json").write_text(json.dumps(item(1)), encoding="utf-8")
        folder = store.read(str(root))
        self.assertEqual(folder.left_out, 3)
        self.assertIn("PLN-0001", folder.duplicates["item"])
        self.assertTrue(any("duplicate id: PLN-0001 appears in two files" in n for n in folder.notes))

    def test_an_unreadable_data_folder_raises(self):
        with self.assertRaises(store.DataFolderError):
            store.read("/nonexistent-plans-folder")


class States(unittest.TestCase):
    def test_planned_blocked_done_dropped_superseded(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, waits_for=["PLN-0001"]))
        put(root, item(3))
        put(root, item(4))
        put(root, item(5, replaces="PLN-0004"))
        put(root, outcome(1, item="PLN-0003", item_sha256=sha("item", item(3)), outcome="done"))
        put(root, outcome(2, item="PLN-0005", item_sha256=sha("item", item(5, replaces="PLN-0004")), outcome="dropped"))
        _, d = derive(root)
        self.assertEqual([d.state[f"PLN-000{n}"] for n in range(1, 6)],
                         ["planned", "blocked", "done-stated", "superseded", "dropped-stated"])
        self.assertEqual(d.waiting["PLN-0002"], ["PLN-0001"])

    def test_waiting_for_an_item_that_is_done_is_not_blocked(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, waits_for=["PLN-0001"]))
        put(root, outcome(1, item_sha256=sha("item", item(1))))
        _, d = derive(root)
        self.assertEqual(d.state["PLN-0002"], "planned")

    def test_an_outcome_of_a_changed_item_is_stale_and_counts_for_nothing(self):
        root = tmp(self)
        put(root, item(1))
        put(root, outcome(1, item_sha256="1" * 64))
        _, d = derive(root)
        self.assertEqual((d.state["PLN-0001"], d.standing["OUT-0001"]), ("planned", "stale"))

    def test_the_latest_outcome_that_counts_wins_a_blocked_one_too(self):
        root = tmp(self)
        put(root, item(1))
        h = sha("item", item(1))
        put(root, outcome(1, item_sha256=h, outcome="done", date="2026-02-01"))
        put(root, outcome(2, item_sha256=h, outcome="dropped", date="2026-02-05"))
        put(root, outcome(3, item_sha256=h, outcome="blocked", date="2026-03-01"))
        _, d = derive(root)
        self.assertEqual(d.state["PLN-0001"], "blocked")         # ruling of the reconciliation: the winning word is blocked
        self.assertEqual([d.standing[f"OUT-000{n}"] for n in (1, 2, 3)], ["outweighed", "outweighed", "counts"])
        self.assertEqual(d.blocked_reason("PLN-0001"), "OUT-0003 says blocked (stated: a claim written in a file)")
        put(root, outcome(4, item_sha256=h, outcome="dropped", date="2026-03-02"))
        _, d = derive(root)
        self.assertEqual((d.state["PLN-0001"], d.blocked_reason("PLN-0001")), ("dropped-stated", None))

    def test_a_blocked_outcome_makes_the_item_blocked_and_its_dependants_wait(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, waits_for=["PLN-0001"]))
        put(root, outcome(1, item_sha256=sha("item", item(1)), outcome="blocked"))
        _, d = derive(root)
        self.assertEqual((d.state["PLN-0001"], d.state["PLN-0002"]), ("blocked", "blocked"))
        self.assertEqual((d.waiting["PLN-0001"], d.waiting["PLN-0002"]), ([], ["PLN-0001"]))

    def test_an_outcome_naming_no_stored_item_is_a_gap_not_an_error(self):
        root = tmp(self)
        put(root, outcome(1, item="PLN-0042"))
        folder, d = derive(root)
        self.assertEqual(d.standing["OUT-0001"], "orphan")
        self.assertIn("outcome names missing item PLN-0042", d.gaps(folder.get("outcome", "OUT-0001")))


class Flags(unittest.TestCase):
    def test_overdue_needs_an_as_of_date_and_an_item_still_to_do(self):
        root = tmp(self)
        put(root, item(1, due="2026-02-01"))
        put(root, item(2, due="2026-02-01"))
        put(root, outcome(1, item="PLN-0002", item_sha256=sha("item", item(2, due="2026-02-01"))))
        folder, d = derive(root)
        self.assertEqual(d.flags(folder.get("item", "PLN-0001")), [])
        folder, d = derive(root, "2026-03-01")
        self.assertEqual(d.flags(folder.get("item", "PLN-0001")), ["overdue"])
        self.assertEqual(d.flags(folder.get("item", "PLN-0002")), [])      # done-stated
        self.assertIn("item PLN-0001 is overdue (due 2026-02-01 before as-of 2026-03-01)", d.gaps(folder.get("item", "PLN-0001")))

    def test_the_winning_decision_gives_the_flag_and_a_stale_one_counts_for_nothing(self):
        root = tmp(self)
        put(root, item(1))
        h = sha("item", item(1))
        put(root, decision(1, target_sha256=h, decision="reject", date="2026-02-01", reason="No."))
        put(root, decision(2, target_sha256=h, decision="approve", date="2026-02-02"))
        put(root, decision(3, target_sha256="1" * 64, decision="reject", date="2026-03-01", reason="Stale."))
        folder, d = derive(root)
        self.assertEqual(d.flags(folder.get("item", "PLN-0001")), ["approved-stated"])
        self.assertEqual([d.standing[f"DEC-000{n}"] for n in (1, 2, 3)], ["outweighed", "counts", "stale"])
        self.assertEqual(d.state["PLN-0001"], "planned")      # a decision is a flag, never a state

    def test_equal_dates_the_higher_number_wins(self):
        root = tmp(self)
        put(root, item(1))
        h = sha("item", item(1))
        put(root, decision(1, target_sha256=h, decision="approve", date="2026-02-01"))
        put(root, decision(2, target_sha256=h, decision="reject", date="2026-02-01", reason="No."))
        folder, d = derive(root)
        self.assertEqual(d.flags(folder.get("item", "PLN-0001")), [])      # the higher number is a reject: no flag, no state
        self.assertEqual((d.standing["DEC-0001"], d.standing["DEC-0002"]), ("outweighed", "counts"))

    def test_a_decision_on_a_plan_hash_is_of_a_plan_and_a_decision_on_nothing_is_an_orphan(self):
        root = tmp(self)
        put(root, item(1))
        put(root, decision(1, target="a" * 64, target_sha256="a" * 64))
        put(root, decision(2, target="PLN-0042"))
        _, d = derive(root)
        self.assertEqual((d.standing["DEC-0001"], d.standing["DEC-0002"]), ("of-a-plan", "orphan"))


class Cycles(unittest.TestCase):
    def test_a_waits_for_cycle_is_noted_and_never_crashes(self):
        root = tmp(self)
        put(root, item(1, waits_for=["PLN-0002"]))
        put(root, item(2, waits_for=["PLN-0003"]))
        put(root, item(3, waits_for=["PLN-0001"]))
        put(root, item(4, waits_for=["PLN-0004"]))
        put(root, item(5))
        _, d = derive(root)
        self.assertIn("waits_for cycle: PLN-0001, PLN-0002, PLN-0003", d.notes)
        self.assertIn("waits_for cycle: PLN-0004", d.notes)
        self.assertEqual([d.state[f"PLN-000{n}"] for n in range(1, 6)], ["blocked"] * 4 + ["planned"])

    def test_a_replaces_cycle_and_a_self_replace_are_noted(self):
        root = tmp(self)
        put(root, item(1, replaces="PLN-0002"))
        put(root, item(2, replaces="PLN-0001"))
        put(root, item(3, replaces="PLN-0003"))
        put(root, item(4, replaces="PLN-0099"))
        _, d = derive(root)
        self.assertIn("replaces cycle: PLN-0001, PLN-0002", d.notes)
        self.assertIn("PLN-0003 names itself in replaces", d.notes)
        self.assertIn("PLN-0004 replaces PLN-0099, which is not stored", d.notes)

    def test_a_long_chain_does_not_recurse(self):
        edges = {f"PLN-{n:04d}": [f"PLN-{n + 1:04d}"] for n in range(1, 5000)}
        edges["PLN-5000"] = ["PLN-0001"]
        self.assertEqual(len(state.cycles(edges)[0]), 5000)

    def test_a_missing_item_is_a_gap_and_the_waiting_item_is_blocked(self):
        root = tmp(self)
        put(root, item(1, waits_for=["PLN-0009"]))
        folder, d = derive(root)
        self.assertEqual(d.state["PLN-0001"], "blocked")
        self.assertIn("waits_for names missing item PLN-0009", d.gaps(folder.get("item", "PLN-0001")))
        self.assertEqual(d.notes, [])        # a gap is not a note about the folder


class Criteria(unittest.TestCase):
    def test_a_replaced_criteria_is_superseded(self):
        root = tmp(self)
        put(root, criteria(1))
        put(root, criteria(2, replaces="CRT-0001"))
        _, d = derive(root)
        self.assertEqual((d.standing["CRT-0001"], d.standing["CRT-0002"]), ("superseded", "current"))


if __name__ == "__main__":
    unittest.main()
