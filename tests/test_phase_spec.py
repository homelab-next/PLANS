"""docs/phase-spec.md, section by section: matching, order, where we are, the three modes, items, recommends, assumes and gaps."""
import json
import unittest

from planslib import rank
from planslib.model import DEFAULT_CRITERIA
from planslib.spine import phasedoc

from . import phasekit as k
from .support import tmp, write


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)

    def goals(self, goals, **kw):
        return k.goals_doc(self.d, goals, **kw)

    def cats(self, **libs):
        return [k.catalogue(self.d, lib, items) for lib, items in libs.items()]

    def phase(self, *args, at=k.T1):
        code, data, text, err = k.run([*args, "--case", k.CASE, "--made-at", at])
        return code, data, text, err


class Matching(Base):
    """How a goal becomes steps: exact matching, no guessing."""

    def test_one_candidate_is_one_step_with_the_catalogues_title_and_the_module(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1053.005", "scheduled-tasks"]}])
        code, data, *_ = self.phase(g, *self.cats(hunt={"T1053.005": "Scheduled Task"}))
        self.assertEqual(code, 0)
        [step] = k.steps(data)
        self.assertEqual(step["text"], "Scheduled Task (hunt:T1053.005)")
        self.assertEqual({r["label"]: r["text"] for r in step["shown"]}["Module"], "HUNT")
        self.assertEqual(step["concerns"], ["hunt:T1053.005", "scheduled-tasks"])
        self.assertEqual(step["detail"], "hunt:T1053.005")

    def test_a_reference_whose_library_has_no_snapshot_is_a_gap_that_says_what_closes_it(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1053.005", "harden:M1018"]}])
        code, data, *_ = self.phase(g)
        self.assertEqual(code, 0)
        self.assertEqual([t for t in k.gap_texts(data) if t.startswith("no catalogue")],
                         ["no catalogue of harden was handed in", "no catalogue of hunt was handed in"])
        for gap in data["gaps"]:
            self.assertTrue(gap["closes"])
        self.assertEqual(k.steps(data), [])

    def test_a_reference_the_snapshot_does_not_hold_is_a_gap(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T9999"]}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1053.005": "Scheduled Task"}))
        self.assertIn("hunt:T9999 is not in the hunt catalogue", k.gap_texts(data))
        self.assertEqual(k.steps(data), [])

    def test_matching_is_exact_a_look_alike_or_another_case_matches_nothing(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:t1053.005", "hunt:\u0422" + "1053.005", "hunt:T1053"]}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1053.005": "Scheduled Task"}))
        self.assertEqual(k.steps(data), [])
        self.assertIn("hunt:T1053 is not in the hunt catalogue", k.gap_texts(data))

    def test_a_subject_word_matches_nothing_by_itself(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["scheduled-tasks"]}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"scheduled-tasks": "A word is not an item"}))
        self.assertEqual(k.steps(data), [])
        self.assertIn("goal GOAL-LOE-0001-E-01 names nothing a catalogue holds", k.gap_texts(data))

    def test_a_goal_with_no_concerns_at_all(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01"}])
        _, data, *_ = self.phase(g)
        self.assertIn("goal GOAL-LOE-0001-E-01 does not say what it concerns", k.gap_texts(data))
        self.assertIn("goal GOAL-LOE-0001-E-01 has no step", k.gap_texts(data))

    def test_a_goal_that_carries_a_measure_gets_a_step_that_records_it(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": k.measure()}])
        _, data, *_ = self.phase(g)
        [step] = k.steps(data)
        self.assertEqual(step["text"], "Record count at the weekly check")
        self.assertEqual(step["measure"]["id"], "m-one")
        self.assertEqual({r["label"]: r["text"] for r in step["shown"]}["Module"], "EVAL")

    def test_a_measure_with_no_target_and_a_goal_with_no_measure_are_gaps(self):
        no_target = {"id": "m-x", "kind": "moe", "indicator": "an indicator", "target": None, "target_in_words": None}
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": no_target}, {"id": "GOAL-LOE-0001-E-02", "concerns": ["w"]}])
        _, data, *_ = self.phase(g)
        texts = k.gap_texts(data)
        self.assertIn("goal GOAL-LOE-0001-E-01 has a measure with no target", texts)
        self.assertIn("goal GOAL-LOE-0001-E-02 has no measure: no step can show progress on it", texts)

    def test_a_path_concern_makes_no_step_of_its_own(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["path:account"]}])
        _, data, *_ = self.phase(g)
        self.assertEqual(k.steps(data), [])
        self.assertEqual([a["id"] for a in data["asked"]], ["ASK-path-account"])

    def test_the_role_comes_from_the_strat2task_task_under_the_goals_effect(self):
        shipped = k.INPUTS
        _, data, *_ = self.phase(shipped / "goals" / "GOALS_20261212T090000Z.md", shipped / "strat2task" / "S2T_20261210T090000Z.md",
                                 shipped / "catalogues" / "hunt.json", shipped / "catalogues" / "harden.json")
        step = k.by_detail(data, "GOAL-LOE-0001-E-01", "hunt:T1053.005")
        self.assertEqual({r["label"]: r["text"] for r in step["shown"]}["Role"], "Threat Analysis")
        self.assertNotIn("Role", {r["label"] for r in k.by_detail(data, "GOAL-LOE-0001-E-01", "measure:unexplained-scheduled-tasks")["shown"]})

    def test_a_proposed_or_retired_goal_is_not_planned(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": k.measure()}, {"id": "GOAL-LOE-0001-E-02", "concerns": ["w"], "measure": k.measure("m-two")}],
                       states={"GOAL-LOE-0001-E-02": "proposed"})
        _, data, *_ = self.phase(g)
        self.assertEqual([s["detail"] for s in k.steps(data)], ["measure:m-one"])

    def test_a_catalogue_whose_hash_is_not_the_hash_of_its_content_is_not_believed(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}])
        [cat] = self.cats(hunt={"T1": "One"})
        doc = json.loads(cat.read_text())
        doc["items"][0]["title"] = "Edited"
        cat.write_text(json.dumps(doc))
        code, data, *_ = self.phase(g, cat)
        self.assertEqual(code, 3)
        self.assertEqual(k.steps(data), [])
        self.assertTrue(any(u["fault"] for u in data["unused"]))


class Order(Base):
    def test_the_arithmetic_is_the_existing_ranking_and_is_shown(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": k.measure()}])
        lim = k.limits(self.d, 'rank = [{ goal = "GOAL-LOE-0001-E-01", impact = 4, urgency = 5, effort = 2 }]\n')
        _, data, *_ = self.phase(g, lim)
        [step] = k.steps(data)
        want = rank.arithmetic(DEFAULT_CRITERIA, 4, 5, 2)
        self.assertEqual({r["label"]: r["text"] for r in step["shown"]}["Order"], want + "; after the mini-loop")
        self.assertEqual(want, "3×4 + 2×5 − 1×2 = 20")

    def test_a_goal_without_ranking_inputs_is_ranked_with_the_defaults_and_it_is_assumed(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": k.measure()}])
        _, data, *_ = self.phase(g)
        [step] = k.steps(data)
        self.assertIn(rank.arithmetic(DEFAULT_CRITERIA, 3, 3, 3) + " (defaults)", {r["label"]: r["text"] for r in step["shown"]}["Order"])
        self.assertIn("ASM-rank-defaults", [a["id"] for a in data["assumptions"]])

    def test_goals_come_in_the_order_of_their_score_then_their_id(self):
        g = self.goals([{"id": f"GOAL-LOE-000{n}-E-01", "concerns": ["w"], "measure": k.measure(f"m-{n}")} for n in (1, 2, 3)])
        lim = k.limits(self.d, 'rank = [{ goal = "GOAL-LOE-0003-E-01", impact = 5, urgency = 5, effort = 1 }, { goal = "GOAL-LOE-0002-E-01", impact = 1, urgency = 1, effort = 5 }]\n')
        _, data, *_ = self.phase(g, lim)
        self.assertEqual([s["detail"] for s in k.steps(data)], ["measure:m-3", "measure:m-1", "measure:m-2"])

    def test_within_a_goal_a_waited_for_step_comes_first_then_the_mini_loop_then_the_id(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1", "harden:M1", "assess:state:M1"]}])
        cats = self.cats(hunt={"T1": "H"}, clear={"T1": "C"}, harden={"M1": "R"}, assess={"state:M1": "A"})
        _, data, *_ = self.phase(g, *cats)
        self.assertEqual([s["detail"] for s in k.steps(data)], ["hunt:T1", "clear:T1", "harden:M1", "assess:state:M1"])
        lim = k.limits(self.d, 'waits = [{ ref = "hunt:T1", for = "assess:state:M1" }]\n')
        _, data, *_ = self.phase(g, *cats, lim)
        self.assertEqual([s["detail"] for s in k.steps(data)], ["assess:state:M1", "hunt:T1", "clear:T1", "harden:M1"])
        order = {s["detail"]: {r["label"]: r["text"] for r in s["shown"]}["Order"] for s in k.steps(data)}
        self.assertTrue(order["hunt:T1"].endswith("; after " + k.by_detail(data, "GOAL-LOE-0001-E-01", "assess:state:M1")["id"]))

    def test_a_circle_of_waits_is_a_gap_and_the_waits_are_not_used(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1"]}])
        lim = k.limits(self.d, 'waits = [{ ref = "hunt:T1", for = "clear:T1" }, { ref = "clear:T1", for = "hunt:T1" }]\n')
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}, clear={"T1": "C"}), lim)
        self.assertEqual(len(k.steps(data)), 2)
        self.assertTrue(any("in a circle" in x for x in k.gap_texts(data)))

    def test_a_cap_defers_the_rest_and_each_deferred_step_names_the_limit(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1", "harden:M1"]}])
        lim = k.limits(self.d, "max_steps_per_goal = 2\n")
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}, clear={"T1": "C"}, harden={"M1": "R"}), lim)
        cap = next(i for i in data["items"] if i["kind"] == "limit" and i["detail"] == "cap")
        rows = {s["detail"]: {r["label"]: r["text"] for r in s["shown"]} for s in k.steps(data)}
        self.assertNotIn("Deferred by", rows["hunt:T1"])
        self.assertNotIn("Deferred by", rows["clear:T1"])
        self.assertEqual(rows["harden:M1"]["Deferred by"], cap["id"])
        deferred = k.by_detail(data, "GOAL-LOE-0001-E-01", "harden:M1")
        self.assertFalse(deferred.get("recommended"))
        self.assertTrue(k.by_detail(data, "GOAL-LOE-0001-E-01", "hunt:T1")["recommended"])

    def test_an_exclusion_means_no_step(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1"]}])
        lim = k.limits(self.d, 'exclude = ["clear:T1"]\n')
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}, clear={"T1": "C"}), lim)
        self.assertEqual([s["detail"] for s in k.steps(data)], ["hunt:T1"])

    def test_criteria_rank_the_goals_only_when_named(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"], "measure": k.measure()}])
        crit = write(self.d, "crit.toml", 'schema = "plans-criteria/1"\nid = "CRT-0002"\nw_impact = 1\nw_urgency = 1\nw_effort = 1\n')
        _, plain, *_ = self.phase(g, crit)
        self.assertIn("3×3 + 2×3", {r["label"]: r["text"] for r in k.steps(plain)[0]["shown"]}["Order"])
        _, named, *_ = self.phase(g, crit, "--criteria", "CRT-0002")
        self.assertIn("1×3 + 1×3 − 1×3 = 3", {r["label"]: r["text"] for r in k.steps(named)[0]["shown"]}["Order"])
        self.assertEqual(named["arguments"], {"criteria": "CRT-0002"})
        _, missing, *_ = self.phase(g, "--criteria", "CRT-0009")
        self.assertTrue(any("CRT-0009" in x for x in k.gap_texts(missing)))


class WhereWeAre(Base):
    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"], "measure": k.measure()}])
        self.cat = self.cats(hunt={"T1": "H"})[0]
        _, self.first, *_ = self.phase(self.g, self.cat)

    def second(self, *extra):
        return self.phase(self.first_file, self.g, self.cat, *extra, at=k.T2)

    @property
    def first_file(self):
        return write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(self.first))

    def test_an_outcome_is_laid_beside_the_step_and_never_edits_it(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        for result in ("done", "partly", "done-differently"):
            out = k.outcome(self.d, step, result, what="what happened", ident="out-" + result)
            _, data, *_ = self.second(out)
            now = k.item(data, step["id"])
            self.assertEqual((now["sha256"], now["state"]), (step["sha256"], step["state"]), result)
            self.assertEqual(data["changes"], [], result)
            self.assertEqual(now["beside"][0]["label"], "Outcome")
            self.assertTrue(now["beside"][0]["text"].startswith(result))

    def test_a_step_whose_latest_record_says_done_is_counted_as_done_and_not_ranked_again(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        lim = k.limits(self.d, "max_steps_per_goal = 1\n")
        _, capped, *_ = self.phase(self.g, self.cat, lim)
        self.assertEqual(sum(1 for s in k.steps(capped) if any(r["label"] == "Deferred by" for r in s["shown"])), 1)
        _, again, *_ = self.phase(self.first_file, self.g, self.cat, lim, at=k.T2)
        out = k.outcome(self.d, k.by_detail(capped, "GOAL-LOE-0001-E-01", "hunt:T1"), "done")
        _, after, text, _ = self.phase(write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(capped)), self.g, self.cat, lim, out, at=k.T2)
        self.assertIn("1 already done by record", after["headline"])
        record = k.by_detail(after, "GOAL-LOE-0001-E-01", "measure:m-one")
        self.assertNotIn("Deferred by", {r["label"] for r in record["shown"]})        # the slot the done step held is free
        self.assertEqual([r["item"] for r in after["changes"]], [record["id"]])
        self.assertEqual(after["changes"][0]["cause"]["kind"], "outcome")

    def test_the_latest_record_decides(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        a = k.outcome(self.d, step, "done", ident="out-a", made_at="2026-12-15T10:00:00Z")
        b = k.outcome(self.d, step, "partly", what="not all", ident="out-b", made_at="2026-12-16T10:00:00Z")
        _, data, *_ = self.second(a, b)
        self.assertIn("0 already done", data["headline"])
        self.assertEqual([r["text"].split(":")[0] for r in k.item(data, step["id"])["beside"]], ["done", "partly"])

    def test_a_ledger_row_about_the_measure_is_laid_beside_the_record_step(self):
        ledger = write(self.d, "ledger.toml", 'schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n[[row]]\nrow = "ROW-x-m-one"\nitem = "m-one"\nscore = "partly"\n')
        _, data, *_ = self.second(ledger)
        step = k.by_detail(data, "GOAL-LOE-0001-E-01", "measure:m-one")
        self.assertEqual([(b["label"], b["text"], b["id"]) for b in step["beside"]], [("Scored (measure)", "m-one: partly", "ROW-x-m-one")])
        self.assertEqual(data["changes"], [])

    def test_a_steps_own_score_and_its_measures_score_are_labelled_by_what_each_is_about(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "measure:m-one")
        ledger = write(self.d, "ledger.toml", 'schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n[[row]]\nrow = "ROW-own"\nitem = "' + step["id"]
                       + '"\nscore = "done"\n[[row]]\nrow = "ROW-measure"\nitem = "m-one"\nscore = "not-met"\n')
        _, data, *_ = self.second(ledger)
        now = k.by_detail(data, "GOAL-LOE-0001-E-01", "measure:m-one")
        self.assertEqual([(b["label"], b["text"]) for b in now["beside"]], [("Scored (step)", "done"), ("Scored (measure)", "m-one: not-met")])

    def test_the_label_is_always_plain_and_the_measures_id_starts_its_text_however_long_the_id_is(self):
        long_id = "credential-store-reads-per-standard-account-weekly"
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"], "measure": k.measure(long_id)}])
        _, first, *_ = self.phase(g, self.cat)
        step = k.by_detail(first, "GOAL-LOE-0001-E-01", "measure:" + long_id)
        ledger = write(self.d, "ledger.toml", 'schema = "eval-ledger/1"\nguide = "' + "0" * 64 + '"\n[[row]]\nrow = "ROW-own"\nitem = "' + step["id"]
                       + '"\nscore = "done"\n[[row]]\nrow = "ROW-measure"\nitem = "' + long_id + '"\nscore = "not-met"\n')
        first_file = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        _, data, text, _ = self.phase(first_file, g, self.cat, ledger, at=k.T2)
        now = k.by_detail(data, "GOAL-LOE-0001-E-01", "measure:" + long_id)
        self.assertEqual([(b["label"], b["text"]) for b in now["beside"]], [("Scored (step)", "done"), ("Scored (measure)", long_id + ": not-met")])
        doc = write(self.d, "PLANS_20261221T090000Z.md", text)
        self.assertEqual(phasedoc.check(str(doc), [str(g), str(self.cat), str(first_file), str(ledger)]), ([], []))
        k.hub_check(self, text, [g, self.cat, first_file, ledger], name=doc.name)         # and HUB's independent checker (alone and with the inputs)

    def test_an_outcome_for_no_step_goes_to_eval(self):
        out = k.outcome(self.d, {"id": "STEP-9999", "sha256": "1" * 64})
        _, data, *_ = self.second(out)
        self.assertIn({"name": "out-1.toml", "why": "an outcome for no step of this plan: it goes to EVAL", "fault": False}, data["unused"])


class Items(Base):
    def test_ids_are_kept_across_cycles_a_new_pair_gets_the_next_number_and_a_number_is_never_reused(self):
        g1 = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}])
        cat = self.cats(hunt={"T1": "H", "T2": "H2"})[0]
        _, first, *_ = self.phase(g1, cat)
        before = file = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        self.assertEqual([s["id"] for s in k.steps(first)], ["STEP-0001"])
        g2 = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "hunt:T2"]}], name="GOALS_20261213T090000Z.md", made_at="2026-12-13T09:00:00Z")
        _, second, *_ = self.phase(file, g2, cat, at=k.T2)
        self.assertEqual({s["detail"]: s["id"] for s in k.steps(second)}, {"hunt:T1": "STEP-0001", "hunt:T2": "STEP-0002"})
        self.assertEqual([c["item"] for c in second["changes"]], ["STEP-0002"])
        # the goal stops naming T1: the step is retired; naming it again later is a new step, never the old number
        g3 = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T2"]}], name="GOALS_20261214T090000Z.md", made_at="2026-12-14T09:00:00Z")
        file2 = write(self.d, "PLANS_20261221T090000Z.md", phasedoc.render(second))
        _, third, *_ = self.phase(file2, g3, cat, at="2026-12-22T09:00:00Z")
        self.assertEqual(k.item(third, "STEP-0001")["state"], "retired")
        g4 = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "hunt:T2"]}], name="GOALS_20261215T090000Z.md", made_at="2026-12-15T09:00:00Z")
        file3 = write(self.d, "PLANS_20261222T090000Z.md", phasedoc.render(third))
        _, fourth, *_ = self.phase(file3, g4, cat, at="2026-12-23T09:00:00Z")
        self.assertEqual({s["detail"]: s["id"] for s in k.steps(fourth)}, {"hunt:T2": "STEP-0002", "hunt:T1": "STEP-0003"})

    def test_a_step_rests_on_the_goal_and_the_catalogue_entry_and_carries_the_goal_as_a_heading_and_a_shown_row(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}])
        cat = self.cats(hunt={"T1": "H"})[0]
        _, data, *_ = self.phase(g, cat)
        [step] = k.steps(data)
        ids = {b["name"]: b["sha256"] for b in data["built_from"]}
        self.assertEqual(sorted((r["input"], r["id"]) for r in step["rests_on"]), sorted([(ids[g.name], "GOAL-LOE-0001-E-01"), (ids[cat.name], "T1")]))
        self.assertEqual(step["group"], "By the end of the period: GOAL-LOE-0001-E-01 [GOAL-LOE-0001-E-01]")        # the goal's own words, whole, then its ID in brackets
        self.assertNotIn("under", step)          # `under` names items of the same document; the goal is an upstream item (docs/notes.md)

    def test_limits_become_limit_items_resting_on_the_record(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"]}])
        lim = k.limits(self.d, 'have = ["address", "host"]\nmax_steps_per_goal = 3\n')
        _, data, *_ = self.phase(g, lim)
        limits = [i for i in data["items"] if i["kind"] == "limit"]
        self.assertEqual(sorted(i["detail"] for i in limits), ["cap", "have:address", "have:host"])
        self.assertTrue(all(i["rests_on"][0]["id"] == "lim-a" for i in limits))

    def test_recommended_steps_say_which_module_and_what_they_rest_on(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["harden:M1"]}])
        _, data, *_ = self.phase(g, *self.cats(harden={"M1": "R"}))
        [step] = k.steps(data)
        self.assertTrue(step["recommended"])
        self.assertIn("HARDEN", step["because"])
        self.assertIn("GOAL-LOE-0001-E-01", step["because"])

    def test_arguments_hold_have_criteria_incorporate_and_supersede_as_given_by_file_name_only(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"]}])
        _, data, *_ = self.phase(g, "--have", "host", "--have", "address")
        self.assertEqual(data["arguments"], {"have": ["address", "host"]})
        _, plain, *_ = self.phase(g)
        self.assertNotIn("arguments", plain)
        old = write(self.d, "PLANS_20261213T090000Z.md", phasedoc.render(plain))
        _, sup, *_ = self.phase(g, old, "--supersede", at=k.T2)
        self.assertEqual(sup["arguments"], {"supersede": "PLANS_20261213T090000Z.md"})
        self.assertNotIn("/", json.dumps(sup["arguments"]))


class Modes(Base):
    def make(self, goals, cats, at, *extra, name=None):
        g = self.goals(goals, name=name or "GOALS_20261212T090000Z.md")
        return self.phase(g, *cats, *extra, at=at)

    def test_revise_carries_every_step_unchanged_and_changes_is_exactly_the_difference(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1"], "measure": k.measure()}]
        cats = self.cats(hunt={"T1": "H"}, clear={"T1": "C"})
        _, first, *_ = self.make(goals, cats, k.T1)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        _, second, *_ = self.make(goals, [*cats, old], k.T2)
        self.assertEqual(second["items"], first["items"])
        self.assertEqual((second["changes"], second["revised_from"]["name"]), ([], "PLANS_20261214T090000Z.md"))
        # a new catalogue title changes one step, and the catalogue is named as the cause
        cats2 = self.cats(hunt={"T1": "H renamed"}, clear={"T1": "C"})
        _, third, *_ = self.make(goals, [*cats2, old], k.T2)
        self.assertEqual(phasedoc.verify_changes(first, third, third["changes"]), [])
        self.assertEqual([c["item"] for c in third["changes"]], [k.by_detail(first, "GOAL-LOE-0001-E-01", "hunt:T1")["id"]])
        self.assertEqual(third["changes"][0]["cause"]["name"], "hunt.json")

    def test_not_handed_in_again_is_not_taken_back(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}]
        _, first, *_ = self.make(goals, self.cats(hunt={"T1": "H"}), k.T1)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        _, second, *_ = self.phase(old, at=k.T2)          # only the earlier plan: no goals, no catalogue
        self.assertEqual(second["items"], first["items"])
        self.assertEqual(second["changes"], [])
        self.assertIn("GAP-kept", [g["id"] for g in second["gaps"]])

    def test_a_goal_retired_upstream_retires_its_steps_with_the_goal_as_the_cause(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}]
        cats = self.cats(hunt={"T1": "H"})
        _, first, *_ = self.make(goals, cats, k.T1)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        g = self.goals(goals, name="GOALS_20261213T090000Z.md", states={"GOAL-LOE-0001-E-01": "retired"})
        _, second, *_ = self.phase(old, g, *cats, at=k.T2)
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"]) for c in second["changes"]], [("STEP-0001", "retired", "upstream-item")])

    def test_supersede_starts_fresh_lists_every_step_it_does_not_carry_and_keeps_the_old_id_of_a_carried_one(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}, {"id": "GOAL-LOE-0002-E-01", "concerns": ["hunt:T2"]}]
        cats = self.cats(hunt={"T1": "H", "T2": "H2"})
        _, first, *_ = self.make(goals, cats, k.T1)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        g = self.goals(goals[:1], name="GOALS_20261213T090000Z.md")
        _, second, *_ = self.phase(old, g, *cats, "--supersede", at=k.T2)
        self.assertEqual((second["revised_from"], second["changes"]), (None, []))
        self.assertEqual(second["supersedes"], {"name": old.name, "sha256": first["sha256"]})
        kept = k.by_detail(first, "GOAL-LOE-0001-E-01", "hunt:T1")
        self.assertEqual([s["id"] for s in k.steps(second)], [kept["id"]])
        self.assertIn({"input": first["sha256"], "id": kept["id"]}, k.item(second, kept["id"])["rests_on"])
        left = k.by_detail(first, "GOAL-LOE-0002-E-01", "hunt:T2")
        self.assertEqual(second["not_carried"], [{"item": left["id"], "text": left["text"], "why": "no-longer-serves-a-goal"}])

    def test_supersede_names_a_step_done_by_record_with_the_record(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}]
        cats = self.cats(hunt={"T1": "H"})
        _, first, *_ = self.make(goals, cats, k.T1)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        out = k.outcome(self.d, k.by_detail(first, "GOAL-LOE-0001-E-01", "hunt:T1"), "done")
        _, second, *_ = self.phase(old, self.goals(goals), *cats, out, "--supersede", at=k.T2)
        self.assertEqual(second["not_carried"][0]["why"], "done-by-record")
        self.assertEqual(second["not_carried"][0]["by"], "out-1")
        self.assertEqual(k.steps(second), [])

    def test_a_plan_does_not_revise_and_supersede_or_incorporate_what_it_revises(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"]}])
        _, first, *_ = self.phase(g)
        old = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(first))
        code, data, text, err = self.phase(g, old, "--incorporate", old, at=k.T2)       # D10: a plan handed in to be incorporated is never revised from
        self.assertEqual((code, data["revised_from"], [i["name"] for i in data["incorporates"]]), (0, None, [old.name]))
        self.assertNotIn({"name": old.name, "why": "an earlier document of this module", "fault": False, "role": "earlier"}, data["unused"])
        for extra in (["--supersede", old, "--incorporate", old],):
            code, data, text, err = self.phase(g, old, *extra, at=k.T2)
            self.assertEqual((code, data), (2, None), extra)
            self.assertIn("never both", err)
        code, _, _, err = self.phase(g, "--supersede", at=k.T2)       # nothing to supersede
        self.assertEqual(code, 2)
        code, _, _, err = self.phase(g, "--incorporate", g)           # not a plan
        self.assertEqual(code, 2)

    def test_incorporate_takes_in_the_steps_that_serve_a_goal_and_lists_the_rest_with_why(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "harden:M1", "clear:T1"]}, {"id": "GOAL-LOE-0009-E-01", "concerns": ["harden:M2"]}]
        cats = self.cats(hunt={"T1": "H"}, harden={"M1": "R", "M2": "R2"}, clear={"T1": "C"})
        _, other, *_ = self.make(goals, cats, "2026-12-13T09:00:00Z")
        b = write(self.d, "PLANS_20261213T090000Z.md", phasedoc.render(other))
        done = k.outcome(self.d, k.by_detail(other, "GOAL-LOE-0001-E-01", "clear:T1"), "done")
        mine = self.goals(goals[:1])
        _, a, *_ = self.phase(mine, cats[0], at=k.T1)
        a_file = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(a))
        cats2 = self.cats(hunt={"T1": "H"}, harden={}, clear={"T1": "C"})
        _, data, text, _ = self.phase(a_file, mine, cats2[0], cats2[1], cats2[2], done, "--incorporate", b, at=k.T2)
        self.assertEqual(data["incorporates"], [{"name": b.name, "sha256": other["sha256"]}])
        taken = [s for s in k.steps(data) if any(r["label"] == "From" for r in s["shown"])]
        harden = k.by_detail(data, "GOAL-LOE-0001-E-01", "harden:M1") if any(s["detail"] == "harden:M1" for s in taken) else None
        self.assertIsNone(harden)       # its library item is no longer in the (emptied) catalogue
        notin = {r["why"] for r in data["not_taken_in"]}          # D10, in place of the `ASM-notin-*` assumptions
        self.assertEqual(notin, {"no-longer-in-the-catalogue", "serves-no-goal", "done-by-record"})
        self.assertTrue(all(r["from"] == other["sha256"] and r["text"] for r in data["not_taken_in"]))
        self.assertEqual([a["id"] for a in data["assumptions"] if a["id"].startswith("ASM-notin")], [])
        self.assertEqual({d["detail"] for d in taken}, {"hunt:T1"})       # the one it also derived itself: the same step, now resting on the plan too

    def test_incorporate_adds_each_taken_step_resting_on_the_plan_it_came_from_and_shows_from(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "harden:M1"]}]
        _, other, *_ = self.make(goals, self.cats(harden={"M1": "R"}), "2026-12-13T09:00:00Z")
        b = write(self.d, "PLANS_20261213T090000Z.md", phasedoc.render(other))
        hunt = self.cats(hunt={"T1": "H"})[0]
        g = self.goals(goals)
        _, a, *_ = self.phase(g, hunt, at=k.T1)
        a_file = write(self.d, "PLANS_20261214T090000Z.md", phasedoc.render(a))
        _, data, *_ = self.phase(a_file, g, hunt, "--incorporate", b, at=k.T2)
        step = k.by_detail(data, "GOAL-LOE-0001-E-01", "harden:M1")
        old = k.by_detail(other, "GOAL-LOE-0001-E-01", "harden:M1")
        self.assertIn({"input": other["sha256"], "id": old["id"]}, step["rests_on"])
        self.assertIn({"label": "From", "text": b.name}, step["shown"])
        self.assertEqual(step["text"], old["text"])
        self.assertEqual(data["changes"][0]["cause"], {"kind": "upstream-item", "input": other["sha256"], "id": old["id"], "name": b.name})


class Gaps(Base):
    def test_handed_nothing_it_says_what_it_needs(self):
        code, data, text, _ = self.phase()
        self.assertEqual(code, 0)
        self.assertTrue(data["headline"].startswith("Nothing was handed in"))
        self.assertIn("no GOALS document was handed in", k.gap_texts(data))

    def test_handed_only_a_goals_document_every_reference_is_a_gap_and_each_says_what_closes_it(self):
        code, data, *_ = k.run([k.INPUTS / "goals" / "GOALS_20261212T090000Z.md"])
        self.assertEqual(code, 0)
        self.assertEqual([t for t in k.gap_texts(data) if t.startswith("no catalogue")], ["no catalogue of clear was handed in", "no catalogue of harden was handed in", "no catalogue of hunt was handed in"])
        self.assertTrue(all(g["closes"] for g in data["gaps"]))

    def test_a_goals_document_that_is_not_there_is_a_gap_for_the_hub(self):
        _, data, *_ = self.phase(self.cats(hunt={"T1": "H"})[0])
        gap = next(g for g in data["gaps"] if g["text"] == "no GOALS document was handed in")
        self.assertEqual(gap["for"], "hub")

    def test_the_complete_case_has_no_matching_gap(self):
        i = k.INPUTS
        code, data, *_ = k.run([i / "goals" / "GOALS_20261212T090000Z.md", i / "strat2task" / "S2T_20261210T090000Z.md", i / "catalogues" / "hunt.json",
                                i / "catalogues" / "clear.json", i / "catalogues" / "harden.json", i / "limits.toml", "--case", "C-EXAMPLE", "--made-at", k.T1])
        self.assertEqual(code, 0)
        self.assertEqual(data["gaps"], [])
        self.assertTrue(all(s.get("recommended") or any(r["label"] == "Deferred by" for r in s["shown"]) for s in k.steps(data)))

    def test_every_gap_for_a_person_is_listed_once_in_what_a_person_does(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01"}])
        _, data, *_ = self.phase(g)
        self.assertEqual({r["id"] for r in data["for_a_person"]}, {x["id"] for x in data["gaps"] if x["for"] == "person"})


if __name__ == "__main__":
    unittest.main()
