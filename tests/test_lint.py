"""The checker (planslib/lint.py) against the hand-built clean folder and one-break mutations of it, one per invariant."""
import contextlib
import copy
import io
import json
import os
import unittest

from planslib import lint
from . import lintdata as L

CLEAN_NOTES = ["N42 items/PLN-0006.json: waits_for names missing item PLN-0099"]


class Base(unittest.TestCase):
    def setUp(self):
        self.work = L.tmp(self)
        self.count = 0

    def folder(self, recs):
        self.count += 1
        path = os.path.join(self.work, f"f{self.count}")
        L.write(path, recs)
        return path

    def lint(self, recs, cats=(), **kw):
        return lint.check_folder(self.folder(recs), cats, **kw)

    def snaps(self):
        self.count += 1
        return L.write_snapshots(os.path.join(self.work, f"s{self.count}"))

    def hard(self, recs, code, cats=()):
        problems, _ = self.lint(recs, cats)
        self.assertTrue(any(p.startswith(code + " ") for p in problems), (code, problems))

    def soft(self, recs, text="", cats=()):
        problems, notes = self.lint(recs, cats)
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if text in n and n not in CLEAN_NOTES], (text, notes))


def edit(sub, rid, fn, seal=None):
    def go(recs):
        out = L.mutated(recs, sub, rid, fn)
        if seal:
            L.seal(out[sub][rid], seal)
        return out
    return go


def setkey(key, value):
    return lambda r: r.__setitem__(key, value)


def item(fn, rid="PLN-0001"):
    return edit("items", rid, fn, L.ITEM_KEYS)


class Clean(Base):
    def test_the_clean_folder_has_only_the_one_gap_note(self):
        self.assertEqual(self.lint(L.records()), ([], CLEAN_NOTES))

    def test_and_with_its_snapshots(self):
        self.assertEqual(self.lint(L.records(), self.snaps()), ([], CLEAN_NOTES))

    def test_a_folder_that_is_not_there_cannot_be_read(self):
        with self.assertRaises(lint.FolderUnreadable):
            lint.check_folder(os.path.join(self.work, "nothing"))

    def test_an_empty_folder_is_noted_not_refused(self):
        os.makedirs(os.path.join(self.work, "empty"))
        problems, notes = lint.check_folder(os.path.join(self.work, "empty"))
        self.assertEqual((problems, len(notes)), ([], 1))

    def test_a_bad_as_of_is_refused(self):
        with self.assertRaises(ValueError):
            lint.check_folder(self.folder(L.records()), as_of="soon")


class Ids(Base):
    def test_n01_to_n04_a_wrong_shape_and_a_name_that_differs(self):
        for sub, rid in (("items", "PLN-0001"), ("criteria", "CRT-0001"), ("outcomes", "OUT-0001"), ("decisions", "DEC-0001")):
            with self.subTest(sub):
                recs = L.mutated(L.records(), sub, rid, setkey("id", rid[:4] + "9"))
                self.hard(recs, {"items": "N01", "criteria": "N02", "outcomes": "N03", "decisions": "N04"}[sub])

    def test_n36_two_files_with_one_id(self):
        for sub, rid, code in (("items", "PLN-0001", "N01"), ("criteria", "CRT-0001", "N02"), ("outcomes", "OUT-0001", "N03"),
                               ("decisions", "DEC-0001", "N04")):
            with self.subTest(sub):
                recs = L.records()
                path = self.folder(recs)
                other = rid[:4] + "0099"
                with open(os.path.join(path, sub, other + ".json"), "w") as fh:
                    json.dump(recs[sub][rid], fh)
                problems, _ = lint.check_folder(path)
                self.assertTrue(any("duplicate id" in p and p.startswith(code) for p in problems), problems)

    def test_the_schema_is_the_kinds(self):
        self.hard(L.mutated(L.records(), "items", "PLN-0001", setkey("schema", "plans-criteria/1")), "SCHEMA")


class Hashes(Base):
    def test_n05_n06_n07_a_changed_value_breaks_the_hash(self):
        self.hard(L.mutated(L.records(), "items", "PLN-0001", setkey("title", "Another title")), "N05")
        self.hard(L.mutated(L.records(), "criteria", "CRT-0001", setkey("w_impact", 4)), "N06")
        self.hard(L.mutated(L.records(), "outcomes", "OUT-0001", setkey("by", "another role")), "N07")

    def test_the_hash_covers_the_id_the_date_and_the_notes_too(self):
        for key, value in (("created", "2026-01-06"), ("gap_notes", ["item has no owner"]), ("defaults", [])):
            with self.subTest(key):
                self.hard(L.mutated(L.records(), "items", "PLN-0002", setkey(key, value)), "N05")

    def test_the_old_content_only_reading_is_refused(self):
        content = ("kind", "title", "links", "aligns", "owner", "due", "waits_for", "impact", "urgency", "effort", "impact_reason",
                   "urgency_reason", "effort_reason", "by_model", "question", "source", "collector", "collect_by", "replaces")

        def other(rec):
            rec["content_hash"] = L.sha({k: rec[k] for k in content})
        self.hard(L.mutated(L.records(), "items", "PLN-0001", other), "N05")

    def test_a_key_the_schema_does_not_define_changes_no_hash_and_is_a_note(self):
        recs = L.mutated(L.records(), "items", "PLN-0001", setkey("extra", "x"))
        self.soft(recs, "unknown key `extra`")

    def test_n37_a_hash_that_does_not_recompute_after_the_hash_field_is_set_to_another_shape(self):
        self.soft(L.mutated(L.records(), "items", "PLN-0001", lambda r: r.pop("content_hash")), "content_hash")


class Computed(Base):
    def test_n08_n13_no_record_holds_a_computed_field(self):
        for sub, rid in (("items", "PLN-0001"), ("criteria", "CRT-0001"), ("outcomes", "OUT-0001"), ("decisions", "DEC-0001")):
            for key in ("state", "score", "rank", "blocked", "overdue", "stale", "trust_status"):
                with self.subTest((sub, key)):
                    self.hard(L.mutated(L.records(), sub, rid, setkey(key, "x")), "N13" if key == "trust_status" else "N08")

    def test_a_computed_field_nested_in_a_row(self):
        self.hard(L.mutated(L.records(), "items", "PLN-0001", setkey("reference_checks", [{"reference": "hunt:HNT-0001", "checked": False, "state": "x"}])), "N08")


class Texts(Base):
    def test_n32_a_tab_a_line_feed_a_control_or_a_format_character_is_hard(self):
        for bad in ("a\tb", "a\nb", "a\x00b", "a\u200bb", "a\x1bb"):
            with self.subTest(repr(bad)):
                self.hard(item(setkey("title", bad))(L.records()), "N32")

    def test_n16_a_text_over_the_cap_is_hard(self):
        self.hard(item(setkey("title", "x" * 1001))(L.records()), "N16")

    def test_n17_an_unfolded_text_is_a_note(self):
        self.soft(item(setkey("title", "two  spaces"))(L.records()), "not one folded line")
        self.soft(item(setkey("title", " padded"))(L.records()), "not one folded line")

    def test_n18_the_placeholder_is_a_placeholder_and_an_imitation_is_a_note(self):
        self.assertEqual(self.lint(item(setkey("title", "[withheld: instruction]"))(L.records()))[0], [])
        self.assertEqual([n for n in self.lint(item(setkey("title", "[withheld: instruction]"))(L.records()))[1] if "imitates" in n], [])
        self.soft(item(setkey("title", "[withheld: kindness]"))(L.records()), "imitates the placeholder")
        self.soft(item(setkey("title", "see [withheld: wipe] here"))(L.records()), "imitates the placeholder")

    def test_a_float_is_hard_except_in_a_ranking_input(self):
        self.hard(item(setkey("title", 1.5))(L.records()), "N37")
        self.hard(edit("criteria", "CRT-0001", setkey("w_impact", 2.5), L.CRITERIA_KEYS)(L.records()), "N37")
        problems, notes = self.lint(item(setkey("impact", 2.5))(L.records()))
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "RANK" in n])


class Dates(Base):
    def test_n21_a_date_that_is_not_a_date_is_a_note(self):
        for field in ("due", "created"):
            for bad in ("2026-13-01", "01/02/2026", "2026-02-30"):
                with self.subTest((field, bad)):
                    self.soft(item(setkey(field, bad))(L.records()), "not a date")
        self.soft(edit("outcomes", "OUT-0001", setkey("date", "yesterday"), L.OUTCOME_KEYS)(L.records()), "not a date")
        self.soft(edit("decisions", "DEC-0001", setkey("date", "2026-1-1"))(L.records()), "not a date")

    def test_a_collect_by_that_is_not_a_date_is_a_note(self):
        self.soft(item(setkey("collect_by", "soon"), "PLN-0012")(L.records()), "not a date")


class Waits(Base):
    def test_n41_a_cycle_is_hard(self):
        recs = item(setkey("waits_for", ["PLN-0005"]))(L.records())
        self.hard(recs, "N41")

    def test_n41_a_self_wait_is_hard(self):
        self.hard(item(setkey("waits_for", ["PLN-0001"]))(L.records()), "N41")

    def test_n41_a_long_cycle(self):
        recs = item(setkey("waits_for", ["PLN-0006"]))(L.records())
        self.hard(recs, "N41")

    def test_n42_a_missing_item_is_a_gap_note_not_a_problem(self):
        self.soft(item(setkey("waits_for", ["PLN-0098"]), "PLN-0002")(L.records()), "PLN-0098")

    def test_a_waits_for_that_is_not_a_pln_id_is_a_note(self):
        self.soft(item(setkey("waits_for", ["task-7"]), "PLN-0002")(L.records()), "not a PLN id")


class Replaces(Base):
    def test_n34_itself_is_hard_a_missing_target_is_a_note_a_cycle_is_hard(self):
        self.hard(item(setkey("replaces", "PLN-0002"), "PLN-0002")(L.records()), "N34")
        self.soft(item(setkey("replaces", "PLN-0097"), "PLN-0002")(L.records()), "which is not a stored item")
        self.hard(item(setkey("replaces", "PLN-0011"), "PLN-0010")(L.records()), "N34")

    def test_criteria_and_outcomes_have_the_same_rule(self):
        self.hard(edit("criteria", "CRT-0002", setkey("replaces", "CRT-0002"), L.CRITERIA_KEYS)(L.records()), "N34")
        self.hard(edit("outcomes", "OUT-0002", setkey("replaces", "OUT-0002"), L.OUTCOME_KEYS)(L.records()), "N34")


class Criteria(Base):
    def test_weights_are_integers_from_0_to_10_and_defaults_from_1_to_5(self):
        for key, bad in (("w_impact", 11), ("w_urgency", -1), ("w_effort", "3"), ("w_effort", True), ("default_impact", 0),
                         ("default_urgency", 6), ("default_effort", None)):
            with self.subTest((key, bad)):
                self.hard(edit("criteria", "CRT-0001", setkey(key, bad), L.CRITERIA_KEYS)(L.records()), "CRIT")

    def test_a_missing_weight_wants_its_defaults_row(self):
        self.soft(edit("criteria", "CRT-0001", lambda r: r.pop("w_impact"), L.CRITERIA_KEYS)(L.records()), "w_impact")


class Ranking(Base):
    def test_an_input_out_of_range_or_of_the_wrong_type_is_a_note_read_as_missing(self):
        for bad in (0, 6, -2, "4", True, [3], 2.5):
            with self.subTest(repr(bad)):
                recs = item(setkey("impact", bad))(L.records())
                problems, notes = self.lint(recs)
                self.assertEqual(problems, [])
                self.assertTrue([n for n in notes if n.startswith("RANK")], notes)
                plan = lint.derive_plan(self.folder(recs))
                self.assertEqual(plan["inputs"]["PLN-0001"]["impact"], 3)

    def test_n43_the_arithmetic_is_integers(self):
        plan = lint.derive_plan(self.folder(L.records()))
        row = {r["id"]: r for r in plan["ranked_items"]}["PLN-0001"]
        self.assertEqual(row["arithmetic"], "3×4 + 2×5 − 1×2 = 20")

    def test_a_question_that_is_not_asq_shaped_is_a_note(self):
        self.soft(item(setkey("question", "ASQ-0001"), "PLN-0012")(L.records()), "asq:ASQ-NNNN")

    def test_an_aligns_that_is_not_goals_shaped_is_a_note(self):
        self.soft(item(setkey("aligns", ["goals:thing"]))(L.records()), "goals:OBJ")
        self.soft(item(setkey("aligns", ["nonsense"]))(L.records()), "not <token>:<id>")

    def test_a_kind_outcome_and_decision_word_unknown_are_notes_read_as_cautious(self):
        self.soft(item(setkey("kind", "chore"))(L.records()), "read as work")
        self.soft(edit("outcomes", "OUT-0001", setkey("outcome", "finished"), L.OUTCOME_KEYS)(L.records()), "read as blocked")
        self.soft(edit("decisions", "DEC-0001", setkey("decision", "accept"))(L.records()), "changes no state")

    def test_an_unknown_outcome_word_is_read_as_blocked(self):
        # ruling of the reconciliation: a winning outcome that is not done or dropped makes the item blocked
        recs = edit("outcomes", "OUT-0001", setkey("outcome", "finished"), L.OUTCOME_KEYS)(L.records())
        states = lint.derive_states(self.folder(recs))
        self.assertEqual(states["PLN-0007"]["state"], "blocked")
        self.assertEqual(states["PLN-0014"]["state"], "blocked")


class Wording(Base):
    def test_n31_a_gap_note_or_default_row_in_a_wording_the_design_does_not_give_is_a_note(self):
        self.soft(item(lambda r: r["gap_notes"].append("something is off"), "PLN-0002")(L.records()), "wording the design does not give")
        self.soft(item(lambda r: r["defaults"].append("impact: 3 (assumed)"), "PLN-0002")(L.records()), "wording the design does not give")

    def test_n31_a_default_the_record_needs_but_does_not_state(self):
        self.soft(item(lambda r: r["defaults"].remove("impact: 3 (default from criteria)"), "PLN-0002")(L.records()), "expected a defaults row")
        self.soft(item(lambda r: r["gap_notes"].remove("item has no owner"), "PLN-0013")(L.records()), "expected the gap note")

    def test_a_gap_note_that_says_what_the_record_does_not_show(self):
        self.soft(item(lambda r: r["gap_notes"].append("item has no owner"), "PLN-0002")(L.records()), "does not show")


class Outcomes(Base):
    def test_an_outcome_on_an_item_that_is_not_stored_is_a_gap_and_a_note_never_hard(self):
        # ruling of the reconciliation (family ruling 4): only a decision naming a record that is not stored is hard
        self.soft(edit("outcomes", "OUT-0001", setkey("item", "PLN-0098"), L.OUTCOME_KEYS)(L.records()), "outcome names missing item")

    def test_an_outcome_on_another_version_is_a_stale_note_and_counts_for_nothing(self):
        recs = edit("outcomes", "OUT-0001", setkey("item_sha256", "0" * 64), L.OUTCOME_KEYS)(L.records())
        self.soft(recs, "stale")
        self.assertEqual(lint.derive_states(self.folder(recs))["PLN-0007"]["state"], "dropped-stated")

    def test_evidence_with_an_absolute_path_is_hard(self):
        for path in ("/var/log/run", "C:\\logs\\run", "~/run", "file:run"):
            with self.subTest(path):
                self.hard(edit("outcomes", "OUT-0001", lambda r, p=path: r["evidence"].append(p), L.OUTCOME_KEYS)(L.records()), "N33")

    def test_the_winner_is_the_later_date_then_the_higher_number(self):
        recs = L.records()
        states = lint.derive_states(self.folder(recs))
        self.assertEqual(states["PLN-0007"]["state"], "done-stated")     # OUT-0001 done 01-20 beats OUT-0004 dropped 01-10
        recs = edit("outcomes", "OUT-0004", setkey("date", "2026-01-20"), L.OUTCOME_KEYS)(recs)
        self.assertEqual(lint.derive_states(self.folder(recs))["PLN-0007"]["state"], "dropped-stated")


class Decisions(Base):
    def test_n10_a_decision_on_a_record_that_is_not_stored_is_hard(self):
        self.hard(edit("decisions", "DEC-0001", setkey("target", "PLN-0098"))(L.records()), "N10")

    def test_the_target_is_one_item_or_a_plan_hash_and_nothing_else(self):
        for bad in ("CRT-0001", "PLN-0001 PLN-0002", "everything", ""):
            with self.subTest(bad):
                self.hard(edit("decisions", "DEC-0001", setkey("target", bad))(L.records()), "N10")

    def test_n25_a_stale_decision_is_a_note_and_changes_no_state(self):
        recs = edit("decisions", "DEC-0001", setkey("target_sha256", "1" * 64))(L.records())
        problems, notes = self.lint(recs)
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "stale: the decision" in n])
        self.assertFalse(lint.derive_states(self.folder(recs))["PLN-0003"]["approved-stated"])

    def test_a_plan_hash_decision_needs_its_own_hash(self):
        self.soft(edit("decisions", "DEC-0004", setkey("target_sha256", "2" * 64))(L.records()), "stale: the decision")

    def test_n12_a_reject_without_a_reason_and_a_decision_without_who_or_when(self):
        self.hard(edit("decisions", "DEC-0002", setkey("reason", None))(L.records()), "N12")
        self.hard(edit("decisions", "DEC-0002", setkey("reason", "  "))(L.records()), "N12")
        for field in ("by", "date"):
            self.hard(edit("decisions", "DEC-0001", lambda r, f=field: r.pop(f))(L.records()), "N12")
            self.hard(edit("decisions", "DEC-0001", setkey(field, ""))(L.records()), "N12")

    def test_an_approval_with_a_reason_is_a_note(self):
        self.soft(edit("decisions", "DEC-0001", setkey("reason", "fine"))(L.records()), "null for approve")

    def test_the_winner_is_non_stale_later_date_then_higher_number(self):
        path = self.folder(L.records())
        self.assertTrue(lint.derive_states(path)["PLN-0003"]["approved-stated"])
        recs = edit("decisions", "DEC-0002", setkey("date", "2026-02-01"))(L.records())      # same date: the higher number wins
        self.assertFalse(lint.derive_states(self.folder(recs))["PLN-0003"]["approved-stated"])
        recs = edit("decisions", "DEC-0002", setkey("date", "2026-02-02"))(L.records())
        self.assertFalse(lint.derive_states(self.folder(recs))["PLN-0003"]["approved-stated"])

    def test_a_rejection_changes_no_state(self):
        self.assertEqual(lint.derive_states(self.folder(L.records()))["PLN-0001"]["state"], "planned")


def row(ref, item_sha256, content_sha256):
    """A checked `reference_checks` row (design 2.6): the one shape {ref, checked, catalogue, item_sha256, reason}."""
    return {"ref": ref, "checked": True, "item_sha256": item_sha256, "reason": None,
            "catalogue": {"library": ref.split(":")[0], "version": "0.1.0", "content_sha256": content_sha256}}


class References(Base):
    def test_a_checked_reference_the_snapshot_it_names_does_not_hold_is_hard(self):
        recs = L.records()
        recs = L.mutated(recs, "items", "PLN-0001", lambda r: r.update(aligns=["goals:OBJ-0050"], reference_checks=[
            row("goals:OBJ-0050", "3" * 64, L.SNAPS["goals"]["content_sha256"])]))
        L.seal(recs["items"]["PLN-0001"], L.ITEM_KEYS)
        self.hard(recs, "REF", self.snaps())

    def test_with_another_snapshot_it_is_stale_not_hard(self):
        recs = L.mutated(L.records(), "items", "PLN-0001", lambda r: r.update(aligns=["goals:OBJ-0050"], reference_checks=[
            row("goals:OBJ-0050", "3" * 64, "4" * 64)]))
        L.seal(recs["items"]["PLN-0001"], L.ITEM_KEYS)
        problems, notes = self.lint(recs, self.snaps())
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "stale: the item is no longer in the goals catalogue" in n])

    def test_a_changed_item_hash_is_stale_or_hard(self):
        def change(r):
            r["reference_checks"][0]["item_sha256"] = "5" * 64
        recs = item(change, "PLN-0002")(L.records())
        self.hard(recs, "REF", self.snaps())

    def test_a_reference_row_that_is_missing_when_a_snapshot_is_supplied_is_a_note(self):
        recs = item(lambda r: r.update(reference_checks=[]), "PLN-0002")(L.records())
        self.soft(recs, "is not recorded as checked", self.snaps())

    def test_a_row_for_a_reference_the_record_does_not_hold_is_a_note(self):
        recs = item(lambda r: r["reference_checks"].append({"ref": "hunt:HNT-0009", "checked": False, "catalogue": None, "item_sha256": None, "reason": None}), "PLN-0002")(L.records())
        self.soft(recs, "does not hold")

    def test_an_unreadable_snapshot_is_a_note_and_counts_as_not_supplied(self):
        problems, notes = self.lint(L.records(), [os.path.join(self.work, "nothing.json")])
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "not readable" in n])


class Files(Base):
    def put(self, text, sub="items", name="PLN-0001.json"):
        path = self.folder(L.records())
        with open(os.path.join(path, sub, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        return lint.check_folder(path)

    def test_unreadable_json_a_non_object_a_repeated_key_and_nan_are_hard(self):
        for text in ("{", "[1]", '{"a": 1, "a": 2}', '{"a": NaN}', ""):
            with self.subTest(text):
                problems, _ = self.put(text)
                self.assertTrue([p for p in problems if p.startswith("FILE")], problems)

    def test_a_file_that_is_not_a_record_name_is_a_note(self):
        problems, notes = self.put("{}", name="readme.txt")
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "not a record name" in n])

    def test_a_symlink_is_hard(self):
        path = self.folder(L.records())
        os.symlink(os.path.join(path, "items", "PLN-0001.json"), os.path.join(path, "items", "PLN-0050.json"))
        problems, _ = lint.check_folder(path)
        self.assertTrue([p for p in problems if p.startswith("FILE")])

    def test_a_folder_that_is_a_file_is_hard(self):
        path = self.folder(L.records())
        os.rename(os.path.join(path, "decisions"), os.path.join(path, "x"))
        with open(os.path.join(path, "decisions"), "w") as fh:
            fh.write("")
        problems, _ = lint.check_folder(path)
        self.assertTrue([p for p in problems if p.startswith("FILE")])

    def test_a_cap_is_a_note(self):
        self.soft(item(lambda r: r.update(links=[f"hunt:HNT-{n:04d}" for n in range(51)]), "PLN-0002")(L.records()), "more than 50")


class Command(Base):
    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lint.main(list(argv))
        return code, out.getvalue()

    def tidy(self):
        recs = item(setkey("waits_for", ["PLN-0005"]), "PLN-0006")(L.records())
        return self.folder(recs)

    def test_exit_codes(self):
        self.assertEqual(self.run_main("--data", self.tidy())[0], 0)
        self.assertEqual(self.run_main("--data", self.folder(L.records()))[0], 3)
        bad = self.folder(L.mutated(L.records(), "items", "PLN-0001", setkey("title", "x")))
        self.assertEqual(self.run_main("--data", bad)[0], 1)
        self.assertEqual(self.run_main("--data", os.path.join(self.work, "nothing"))[0], 2)
        self.assertEqual(self.run_main("--data", self.tidy(), "--as-of", "soon")[0], 2)

    def test_json_and_catalogue_and_as_of(self):
        code, out = self.run_main("--data", self.folder(L.records()), "--json", "--as-of", "2026-02-10", *sum([["--catalogue", p] for p in self.snaps()], []))
        self.assertEqual(code, 3)
        doc = json.loads(out)
        self.assertEqual((doc["ok"], doc["problems"]), (True, []))


# ---- answers ------------------------------------------------------------------------------------------------------------

def answer(data, notes=("dates were not judged: no as-of", "a stated decision is a claim written in a file"), **kw):
    doc = {"schema": "library-answer/1", "library": "plans", "version": "0.1.0", "command": "list", "ok": True, "private": False,
           "trust": None, "data": data, "notes": list(notes), "cut": False}
    doc.update(kw)
    return doc


class Answers(Base):
    def setUp(self):
        super().setUp()
        self.path = self.folder(L.records())
        self.states = lint.derive_states(self.path)

    def good(self):
        return answer({"items": [{"id": i, "state": v["state"], "flags": sorted(k for k in lint.FLAG_WORDS if v[k])}
                                 for i, v in self.states.items()]})

    def codes(self, doc, **kw):
        return {p.split(" ", 1)[0] for p in lint.check_answer(doc, self.path, **kw)}

    def test_the_derived_answer_passes_as_object_and_as_text(self):
        self.assertEqual(lint.check_answer(self.good(), self.path), [])
        self.assertEqual(lint.check_answer(json.dumps(self.good()), self.path), [])

    def test_n09_a_state_or_a_flag_shown_that_is_not_the_derived_one(self):
        doc = self.good()
        doc["data"]["items"][0]["state"] = "done-stated"
        self.assertIn("N09", self.codes(doc))
        doc = self.good()
        doc["data"]["items"][2]["flags"] = []
        self.assertIn("N09", self.codes(doc))
        doc = self.good()
        doc["data"]["items"][0]["flags"] = ["overdue"]
        self.assertIn("N09", self.codes(doc))

    def test_an_overdue_flag_is_right_with_the_as_of_it_was_made_with(self):
        doc = self.good()
        for r in doc["data"]["items"]:
            if r["id"] in ("PLN-0002", "PLN-0011", "PLN-0012"):
                r["flags"] = sorted(r["flags"] + ["overdue"])
        doc["notes"] = ["a stated decision is a claim written in a file"]
        self.assertEqual(self.codes(doc, as_of="2026-02-10"), set())
        self.assertIn("N09", self.codes(doc))

    def test_a_state_outside_the_design_and_the_reserved_words(self):
        for bad in ("approved", "rejected", "done", "dropped"):
            doc = self.good()
            doc["data"]["items"][0]["state"] = bad
            self.assertIn("N11", self.codes(doc))
        doc = self.good()
        doc["data"]["items"][0]["state"] = "rejected-stated"
        self.assertIn("N09", self.codes(doc))

    def test_n11_a_stated_decision_or_outcome_never_without_the_word(self):
        doc = self.good()
        doc["notes"] = ["dates were not judged: no as-of"]
        self.assertIn("N11", self.codes(doc))
        recs = L.records()
        shown = answer({"decisions": [recs["decisions"]["DEC-0001"]]}, notes=("dates were not judged: no as-of",))
        self.assertIn("N11", self.codes(shown))
        shown = answer({"outcomes": [recs["outcomes"]["OUT-0001"]]}, notes=("dates were not judged: no as-of",))
        self.assertIn("N11", self.codes(shown))

    def test_a_stale_decision_shown_wants_its_note(self):
        dec = dict(L.records()["decisions"]["DEC-0001"], target_sha256="1" * 64)
        self.assertIn("N25", self.codes(answer({"decisions": [dec]})))
        self.assertNotIn("N25", self.codes(answer({"decisions": [dec]}, notes=("stale: x", "stated: x", "no as-of"))))

    def test_n13_trust(self):
        doc = self.good()
        doc["data"]["items"][0]["trust_status"] = "reviewed"
        self.assertIn("N13", self.codes(doc))
        doc["data"]["items"][0]["trust_status"] = "great"
        self.assertIn("N13", self.codes(doc))
        doc["data"]["items"][0]["trust_status"] = "drafted"
        self.assertNotIn("N13", self.codes(doc))

    def test_n27_n28_the_envelope(self):
        for key in ("schema", "library", "version", "command", "ok", "private", "notes", "cut"):
            doc = self.good()
            del doc[key]
            self.assertIn("N27", self.codes(doc), key)
        self.assertIn("N27", self.codes(answer({}, ok="yes")))
        bad = answer(None, ok=False)
        del bad["data"]
        self.assertIn("N28", self.codes(bad))
        okerr = answer(None, ok=False, error={"code": "unknown-id", "message": "no such id"})
        del okerr["data"]
        self.assertEqual(self.codes(okerr), set())
        okerr["error"]["code"] = "oops"
        self.assertIn("N28", self.codes(okerr))
        self.assertIn("N27", {p.split(" ", 1)[0] for p in lint.check_answer("not json", self.path)})
        self.assertIn("N27", {p.split(" ", 1)[0] for p in lint.check_answer("[1]", self.path)})

    def test_n29_n35_a_cut_is_counted(self):
        self.assertIn("N29", self.codes(answer({"items": []}, cut=True)))
        self.assertEqual(self.codes(answer({"more": 3}, cut=True)), set())
        self.assertIn("N35", self.codes(answer({"more": 3}, cut=False)))
        self.assertIn("N35", self.codes(answer({}, notes=("cut: 2 links not stored", "no as-of"))))

    def test_n33_no_path_host_user_or_clock_time(self):
        bad_texts = ["see " + self.path + "/items", "in " + os.path.dirname(self.path), "under " + "/hom" + "e/someone/work",
                     "at 2026-02-01T10:11:12Z", "took 10:11:12", "host " + __import__("socket").gethostname()]
        for t in bad_texts:
            with self.subTest(t):
                self.assertIn("N33", self.codes(answer({"x": t})))
        self.assertNotIn("N33", self.codes(answer({"x": "dated 2026-02-01, not a time"})))

    def test_n32_a_line_feed_only_in_data_text(self):
        self.assertEqual(self.codes(answer({"text": "line one\nline two"})), set())
        self.assertIn("N32", self.codes(answer({"other": "line one\nline two"})))
        self.assertIn("N32", self.codes(answer({"text": "a\tb"})))
        self.assertIn("N32", self.codes(answer({"x": "a\u200bb"})))

    def test_n19_n18_traceback_and_placeholders(self):
        self.assertIn("N19", self.codes(answer({"x": "Traceback (most recent call last):"})))
        self.assertIn("N18", self.codes(answer({"x": "[withheld: kindness]"}, notes=("withheld: title", "no as-of"))))
        self.assertIn("N18", self.codes(answer({"x": "[withheld: wipe]"})))
        self.assertEqual(self.codes(answer({"x": "[withheld: wipe]"}, notes=("withheld: title is withheld as wipe", "no as-of"))), set())

    def test_n47_without_an_as_of_the_answer_says_so(self):
        self.assertIn("N47", self.codes(answer({}, notes=("a note",))))
        self.assertNotIn("N47", self.codes(answer({}, notes=("a note",)), as_of="2026-02-10"))
        self.assertNotIn("N47", self.codes(answer({}, notes=("a note",), command="describe")))


# ---- plans --------------------------------------------------------------------------------------------------------------

class Plans(Base):
    def setUp(self):
        super().setUp()
        self.path = self.folder(L.records())
        want = lint.derive_plan(self.path, version="0.1.0")
        self.doc = {k: copy.deepcopy(want[k]) for k in lint.PLAN_KEYS if k in want}

    def codes(self, doc=None, **kw):
        return {p.split(" ", 1)[0] for p in lint.check_plan(doc or self.doc, self.path, **kw)}

    def test_the_derived_plan_passes_bare_in_an_envelope_and_as_text(self):
        self.assertEqual(lint.check_plan(self.doc, self.path), [])
        self.assertEqual(lint.check_plan(answer(self.doc), self.path), [])
        self.assertEqual(lint.check_plan(json.dumps(self.doc), self.path), [])

    def test_n43_one_score_changed_or_one_arithmetic(self):
        self.doc["ranked_items"][0]["score"] += 1
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["ranked_items"][3]["arithmetic"] = "3×3 + 2×3 − 1×3 = 13"
        self.assertIn("N43", self.codes())

    def test_n44_two_items_swapped(self):
        r = self.doc["ranked_items"]
        r[0], r[1] = r[1], r[0]
        self.assertIn("N44", self.codes())

    def test_n44_a_tie_broken_the_wrong_way(self):
        ids = [r["id"] for r in self.doc["ranked_items"]]
        a, b = ids.index("PLN-0002"), ids.index("PLN-0011")
        self.doc["ranked_items"][a], self.doc["ranked_items"][b] = self.doc["ranked_items"][b], self.doc["ranked_items"][a]
        self.assertIn("N44", self.codes())

    def test_n45_a_blocked_item_moved_up_among_the_ready(self):
        rows = self.doc["ranked_items"]
        blocked = next(r for r in rows if r["id"] == "PLN-0005")
        rows.remove(blocked)
        rows.insert(0, blocked)
        self.assertIn("N45", self.codes())

    def test_n45_what_a_blocked_item_waits_for_is_shown(self):
        next(r for r in self.doc["ranked_items"] if r["id"] == "PLN-0005")["waits_for"] = []
        self.assertIn("N45", self.codes())

    def test_n43_a_gap_removed_or_invented(self):
        self.doc["gaps"].pop(0)
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["gaps"].append("item has an odd feeling")
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["gaps"].reverse()
        self.assertIn("N43", self.codes())

    def test_n48_n38_a_suggested_item_ranked_with_its_own_inputs(self):
        row = next(r for r in self.doc["ranked_items"] if r["id"] == "PLN-0011")
        row["score"], row["arithmetic"] = 24, "3×5 + 2×5 − 1×1 = 24"
        self.assertIn("N48", self.codes())
        self.setUp()
        next(r for r in self.doc["ranked_items"] if r["id"] == "PLN-0011")["label"] = "draft"
        self.assertIn("N38", self.codes())

    def test_n09_a_done_a_dropped_or_a_superseded_item_ranked(self):
        for gone in ("PLN-0007", "PLN-0008", "PLN-0010"):
            self.setUp()
            row = dict(self.doc["ranked_items"][0], id=gone)
            self.doc["ranked_items"].append(row)
            self.assertIn("N09", self.codes(), gone)

    def test_a_live_item_left_out_and_an_item_that_is_not_stored(self):
        self.doc["ranked_items"].pop()
        self.assertIn("N44", self.codes())
        self.setUp()
        self.doc["ranked_items"].append(dict(self.doc["ranked_items"][0], id="PLN-0090"))
        self.assertIn("N09", self.codes())

    def test_n09_a_state_or_flag_in_a_row(self):
        self.doc["ranked_items"][0]["state"] = "done-stated"
        self.assertIn("N09", self.codes())
        self.setUp()
        self.doc["ranked_items"][1]["flags"] = []
        self.assertIn("N09", self.codes())

    def test_the_collection_plan_the_alignment_map_and_the_next_steps_equal_the_derived(self):
        self.doc["collection_plan"].reverse()
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["collection_plan"][0]["source"] = "path:SRC-0009"
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["alignment_map"][0]["items"].pop()
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["alignment_map"].pop()
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["next_steps"].pop()
        self.assertIn("N43", self.codes())
        self.setUp()
        self.doc["next_steps"][0]["owner"] = "somebody else"
        self.assertIn("N43", self.codes())

    def test_a_withheld_title_is_a_placeholder_not_a_mismatch(self):
        self.doc["ranked_items"][0]["title"] = "[withheld: instruction]"
        self.doc["plan_sha256"] = lint.plan_hash(self.doc)       # the title is in the hash
        self.assertEqual(self.codes(), set())
        self.doc["ranked_items"][0]["title"] = "an invented different title"
        self.assertIn("N09", self.codes())

    def test_the_criteria_and_as_of_used(self):
        self.assertIn("N43", self.codes(criteria="CRT-0002"))
        self.assertIn("N47", self.codes(as_of="2026-02-10"))
        want = lint.derive_plan(self.path, "CRT-0002", "2026-02-10", version="0.1.0")
        doc = {k: want[k] for k in lint.PLAN_KEYS if k in want}
        self.assertEqual(lint.check_plan(doc, self.path, criteria="CRT-0002", as_of="2026-02-10"), [])

    def test_the_catalogue_gaps_are_required_when_snapshots_are_supplied(self):
        cats = self.snaps()
        self.assertIn("N43", self.codes(catalogues=cats))
        want = lint.derive_plan(self.path, catalogues=cats, version="0.1.0")
        doc = {k: want[k] for k in lint.PLAN_KEYS if k in want}
        self.assertEqual(lint.check_plan(doc, self.path, catalogues=cats), [])

    def test_the_envelope_keys_of_the_plan(self):
        for key in ("criteria_id", "ranked_items", "gaps", "alignment_map"):
            self.setUp()
            del self.doc[key]
            self.assertTrue(self.codes(), key)
        self.setUp()
        self.doc["schema"] = "plans-plan/2"
        self.assertTrue(self.codes())

    def test_n37_the_plans_own_hash_recomputes_by_the_one_rule(self):
        body = {k: self.doc[k] for k in lint.PLAN_KEYS if k not in ("plan_sha256", "decisions")}
        self.assertEqual(self.doc["plan_sha256"], L.sha(body))
        self.assertEqual(lint.check_plan(self.doc, self.path), [])
        self.assertEqual(lint.plan_hash(self.doc), L.sha(body))
        self.doc["plan_sha256"] = "6" * 64
        self.assertIn("N37", self.codes())
        self.setUp()
        self.doc["decisions"] = []              # the decisions are not in the hash, so a decision left out is another break
        self.assertTrue(self.codes() <= {"N10"})

    def test_a_criteria_that_is_not_stored_is_refused(self):
        with self.assertRaises(ValueError):
            lint.check_plan(self.doc, self.path, criteria="CRT-0077")

    def test_a_plan_that_is_not_json_or_not_an_object(self):
        self.assertTrue(lint.check_plan("{", self.path))
        self.assertTrue(lint.check_plan("[]", self.path))


if __name__ == "__main__":
    unittest.main()
