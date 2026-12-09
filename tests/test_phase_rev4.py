"""Revision 4 of the phase-document contract, as PLANS follows it: who does a step, the lane of a done step, headings and wording a person can
read, a rejected step that stays rejected, `not_taken_in`, limits from the owner's own text, hand-written work, `for` of a lesson, and the
real catalogues of the siblings as inputs."""
import json
import os
import subprocess
import sys
import time
import unittest

from planslib.spine import phasedoc

from . import phasekit as k
from .support import REPO, tmp, write
from .test_phase_spec import Base

LANE = "Already done by record"


def decision(folder, step, result="reject", ident="dec-1", made_at="2026-12-16T10:00:00Z", reason="Not wanted."):
    body = ['schema = "phase-decision/1"', f'id = "{ident}"', f'decision = "{result}"'] + ([f'reason = "{reason}"'] if reason else []) + \
           ['by = "person:a.rivera"', f'made_at = "{made_at}"', "", "[about]", 'library = "plans"', f'item = "{step["id"]}"', f'item_sha256 = "{step["sha256"]}"']
    return write(folder, f"{ident}.toml", "\n".join(body) + "\n")


def as_file(folder, data, name):
    return write(folder, name, phasedoc.render(data))


class Roles(Base):
    """Who does a step: the role of the task under the goal's effect whose own concerns hold the step's reference."""

    def setUp(self):
        super().setUp()
        self.s2t = k.s2t_doc(self.d, [{"id": "T-01", "concerns": ["hunt:T1", "clear:T1"], "role": "Threat Analysis"},
                                      {"id": "T-02", "concerns": ["hunt:T1"], "role": "Incident Response"},
                                      {"id": "T-03", "concerns": ["harden:M1"], "role": "Elsewhere"}])
        self.sha = phasedoc.parse(self.s2t.read_text(encoding="utf-8"))[0]["sha256"]
        self.goal = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1", "harden:M1", "assess:A1"], "tasks": ["T-01", "T-02"]}]
        self.cs = self.cats_all()

    def cats_all(self):
        return self.cats_of(hunt={"T1": "H"}, clear={"T1": "C"}, harden={"M1": "R"}, assess={"A1": "A"})

    def cats_of(self, **libs):
        return [k.catalogue(self.d, lib, items) for lib, items in libs.items()]

    def roles(self, data):
        return {s["detail"]: {r["label"]: r["text"] for r in s["shown"]}.get("Role") for s in k.steps(data)}

    def test_a_step_takes_the_role_of_the_task_whose_own_concerns_hold_its_reference_and_two_tasks_give_both_in_task_id_order(self):
        g = k.goals_doc(self.d, [{**self.goal[0], "tasks": ["T-02", "T-01"]}], s2t=self.sha)
        _, data, *_ = self.phase(g, self.s2t, *self.cs)
        roles = self.roles(data)
        self.assertEqual(roles["hunt:T1"], "Threat Analysis; Incident Response")        # T-01 then T-02, not the roles in the order of the names
        self.assertEqual(roles["clear:T1"], "Threat Analysis")
        step = k.by_detail(data, "GOAL-LOE-0001-E-01", "hunt:T1")
        self.assertEqual(sorted(r["id"] for r in step["rests_on"] if r["id"].startswith("T-")), ["T-01", "T-02"])
        self.assertNotIn("GAP-role", [x["id"] for x in data["gaps"]])

    def test_a_reference_only_the_effect_names_has_no_role_and_says_so(self):
        g = k.goals_doc(self.d, self.goal, s2t=self.sha)
        _, data, *_ = self.phase(g, self.s2t, *self.cs)
        roles = self.roles(data)
        self.assertEqual((roles["harden:M1"], roles["assess:A1"]), ("no task names it", "no task names it"))    # T-03 is not under this goal's effect
        self.assertEqual(roles["measure:" + "m-one"] if "measure:m-one" in roles else None, None)

    def test_without_the_strat2task_document_there_is_no_role_and_one_gap_for_a_person_not_one_for_each_step(self):
        g = k.goals_doc(self.d, self.goal, s2t=self.sha)
        _, data, *_ = self.phase(g, *self.cs)
        self.assertEqual(set(self.roles(data).values()), {None})
        gaps = [x for x in data["gaps"] if "role does each step" in x["text"] or "role does each step" in x["closes"]]
        self.assertEqual(len(gaps), 1)
        self.assertEqual((gaps[0]["for"], gaps[0]["closes"]), ("person", "hand in the Strat2Task document to see which role does each step"))
        self.assertIn(gaps[0]["id"], [r["id"] for r in data["for_a_person"]])

    def test_the_shipped_example_gives_the_clear_step_its_role(self):
        i = k.INPUTS
        _, data, *_ = self.phase(i / "goals" / "GOALS_20261212T090000Z.md", i / "strat2task" / "S2T_20261210T090000Z.md", i / "catalogues" / "hunt.json",
                                 i / "catalogues" / "clear.json", i / "catalogues" / "harden.json")
        clear = k.by_detail(data, "GOAL-LOE-0001-E-01", "clear:T1053.005")
        self.assertEqual({r["label"]: r["text"] for r in clear["shown"]}["Role"], "Incident Response")
        self.assertEqual(clear["text"], "Scheduled Task (clear:T1053.005)")
        both = k.by_detail(data, "GOAL-LOE-0002-E-02", "hunt:T1003.001")
        self.assertEqual({r["label"]: r["text"] for r in both["shown"]}["Role"], "Infrastructure Support; Threat Analysis")


class Lane(Base):
    """A step whose latest record says done is listed apart, and its item is not edited."""

    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "clear:T1", "harden:M1"]}])
        self.cats_ = self.cats(hunt={"T1": "H"}, clear={"T1": "C"}, harden={"M1": "R"})
        self.lim = k.limits(self.d, "max_steps_per_goal = 2\n")
        _, self.first, *_ = self.phase(self.g, *self.cats_, self.lim)
        self.old = as_file(self.d, self.first, "PLANS_20261214T090000Z.md")

    def test_the_done_step_keeps_its_item_and_its_recommendation_and_only_the_lane_says_it_is_done(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        out = k.outcome(self.d, step, "done")
        _, data, text, _ = self.phase(self.old, self.g, *self.cats_, self.lim, out, at=k.T2)
        now = k.item(data, step["id"])
        self.assertEqual((now["sha256"], now["recommended"], now["because"]), (step["sha256"], True, step["because"]))
        self.assertEqual(now["lane"], LANE)
        self.assertEqual([b["label"] for b in now["beside"]], ["Outcome"])          # the record is named beside it
        self.assertNotIn(step["id"], [c["item"] for c in data["changes"]])
        self.assertIn(f"*{LANE}*", text)
        self.assertIn("1 already done by record", data["headline"])
        self.assertEqual(phasedoc.verify_changes(self.first, data, data["changes"]), [])

    def test_a_cap_freed_by_a_done_step_lets_a_deferred_step_become_planned_with_the_outcome_as_the_cause(self):
        deferred = next(s for s in k.steps(self.first) if any(r["label"] == "Deferred by" for r in s["shown"]))
        self.assertFalse(deferred.get("recommended"))
        first = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        out = k.outcome(self.d, first, "done", ident="out-freed")
        _, data, *_ = self.phase(self.old, self.g, *self.cats_, self.lim, out, at=k.T2)
        now = k.item(data, deferred["id"])
        self.assertNotIn("Deferred by", {r["label"] for r in now["shown"]})
        self.assertTrue(now["recommended"])
        self.assertNotIn("lane", now)
        [row] = [c for c in data["changes"] if c["item"] == deferred["id"]]
        self.assertEqual((row["change"], row["cause"]["kind"], row["cause"]["id"]), ("changed", "outcome", "out-freed"))
        self.assertEqual([c["item"] for c in data["changes"]], [deferred["id"]])
        self.assertEqual(phasedoc.verify_changes(self.first, data, data["changes"]), [])

    def test_a_done_step_that_was_deferred_stays_as_it_was(self):
        deferred = next(s for s in k.steps(self.first) if any(r["label"] == "Deferred by" for r in s["shown"]))
        out = k.outcome(self.d, deferred, "done")
        _, data, *_ = self.phase(self.old, self.g, *self.cats_, self.lim, out, at=k.T2)
        self.assertEqual(k.item(data, deferred["id"])["sha256"], deferred["sha256"])
        self.assertEqual(k.item(data, deferred["id"])["lane"], LANE)
        self.assertEqual(data["changes"], [])

    def test_the_lane_is_carried_to_the_next_cycle_with_no_record_handed_in_again(self):
        step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        out = k.outcome(self.d, step, "done")
        _, second, *_ = self.phase(self.old, self.g, *self.cats_, self.lim, out, at=k.T2)
        file2 = as_file(self.d, second, "PLANS_20261215T090000Z.md")
        _, third, *_ = self.phase(file2, self.g, *self.cats_, self.lim, at="2026-12-22T09:00:00Z")
        self.assertEqual((k.item(third, step["id"])["lane"], third["changes"]), (LANE, []))


class Headings(Base):
    def test_a_goal_whose_words_fit_are_the_heading_with_its_id_in_brackets_and_nothing_is_added_to_a_reason(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "text": "Known tasks", "concerns": ["hunt:T1"]}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}))
        [step] = k.steps(data)
        self.assertEqual(step["group"], "Known tasks [GOAL-LOE-0001-E-01]")
        self.assertNotIn("Known tasks", step["because"])
        self.assertIn("**Known tasks [GOAL-LOE-0001-E-01]**", k.run([g, *self.cats(hunt={"T1": "H"}), "--made-at", k.T1])[2])

    def test_a_long_goal_is_the_heading_whole_up_to_the_contracts_160_characters_and_is_not_cut_with_dots(self):
        words = "By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained."
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "text": words, "concerns": ["hunt:T1"], "measure": k.measure()}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}))
        for step in k.steps(data):
            self.assertEqual(step["group"], f"{words} [GOAL-LOE-0001-E-01]")                 # 4.1 (E3): the goal's own words, whole
            self.assertNotIn("...", step["group"])
            self.assertLessEqual(len(step["group"]), 160)
        hunt = k.by_detail(data, "GOAL-LOE-0001-E-01", "hunt:T1")
        self.assertNotIn(words, hunt["because"])                                        # the heading says it whole: the reason names only the ID

    def test_only_a_goal_that_cannot_fit_the_160_characters_of_a_heading_is_cut_and_then_its_whole_text_is_carried_in_the_reason(self):
        words = "Every new scheduled task on a workstation is known and explained. " * 3
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "text": words.strip(), "concerns": ["hunt:T1"], "measure": k.measure()}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "H"}))
        for step in k.steps(data):
            self.assertLessEqual(len(step["group"]), 160)
            self.assertTrue(step["group"].endswith("... [GOAL-LOE-0001-E-01]"), step["group"])
        self.assertIn(words.strip(), k.by_detail(data, "GOAL-LOE-0001-E-01", "hunt:T1")["because"])

    def test_the_words_of_a_step_are_the_title_and_the_reference_or_record_the_indicator(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"], "measure": k.measure()}])
        _, data, *_ = self.phase(g, *self.cats(hunt={"T1": "Scheduled Task"}))
        self.assertEqual(sorted(s["text"] for s in k.steps(data)), ["Record count at the weekly check", "Scheduled Task (hunt:T1)"])
        self.assertTrue(all("toward" not in s["text"] and "GOAL-" not in s["text"] for s in k.steps(data)))

    def test_at_most_four_shown_columns_and_the_reason_is_on_the_line_under_the_table(self):
        i = k.INPUTS
        _, data, text, _ = self.phase(i / "goals" / "GOALS_20261212T090000Z.md", i / "strat2task" / "S2T_20261210T090000Z.md", i / "catalogues" / "hunt.json",
                                      i / "catalogues" / "clear.json", i / "catalogues" / "harden.json", i / "limits.toml")
        for step in k.steps(data):
            self.assertLessEqual(len({r["label"] for r in step["shown"]}), 4)
            self.assertNotIn("Goal", {r["label"] for r in step["shown"]})
        self.assertIn("| ID | What | Concerns | Module | Role | Order | Deferred by |", text)
        self.assertIn("STEP-0005: Why: hand it to HUNT next", text)
        self.assertNotIn("| Why |", text)


class Rejected(Base):
    """A step a person rejected must not come back under a new ID when its goal is derived again."""

    def setUp(self):
        super().setUp()
        self.goals_ = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "hunt:T2"]}]
        self.cats_ = self.cats(hunt={"T1": "H", "T2": "H2"})
        self.g = self.goals(self.goals_)
        _, self.first, *_ = self.phase(self.g, *self.cats_)
        self.old = as_file(self.d, self.first, "PLANS_20261214T090000Z.md")
        self.step = k.by_detail(self.first, "GOAL-LOE-0001-E-01", "hunt:T1")
        self.dec = decision(self.d, self.step)
        _, self.second, *_ = self.phase(self.old, self.g, *self.cats_, self.dec, at=k.T2)
        self.file2 = as_file(self.d, self.second, "PLANS_20261215T090000Z.md")

    def newer_goals(self):
        return self.goals(self.goals_, name="GOALS_20261218T090000Z.md", made_at="2026-12-18T09:00:00Z")

    def test_the_rejection_retires_the_step_and_lays_the_decision_beside_it(self):
        now = k.item(self.second, self.step["id"])
        self.assertEqual(now["state"], "retired")
        self.assertEqual([(b["label"], b["text"], b["id"]) for b in now["beside"]], [("Decision", "rejected: Not wanted.", "dec-1")])
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"]) for c in self.second["changes"]], [(self.step["id"], "retired", "decision")])
        self.assertNotIn("GAP-rejected-" + self.step["id"], [g["id"] for g in self.second["gaps"]])         # a person has just decided it

    def test_a_new_goals_document_that_names_the_concern_afresh_does_not_bring_it_back_and_says_so(self):
        _, third, *_ = self.phase(self.file2, self.newer_goals(), *self.cats_, at="2026-12-22T09:00:00Z")
        self.assertEqual(k.item(third, self.step["id"])["state"], "retired")
        self.assertEqual([s["detail"] for s in k.steps(third)], ["hunt:T2"])                  # no new step for hunt:T1
        self.assertEqual(sorted(i["id"] for i in third["items"] if i["kind"] == "step"), ["STEP-0001", "STEP-0002"])
        gap = next(g for g in third["gaps"] if g["id"] == "GAP-rejected-" + self.step["id"])
        self.assertEqual((gap["text"], gap["for"]), (f"{self.step['id']} was rejected and its goal still names it: decide again", "person"))
        self.assertIn(gap["id"], [r["id"] for r in third["for_a_person"]])
        asm = next(a for a in third["assumptions"] if a["id"] == "ASM-rejected")
        self.assertIn("new GOALS document", asm["text"])
        self.assertEqual(third["changes"], [])

    def test_it_stays_retired_when_the_decision_is_handed_in_again_or_not(self):
        for extra in ([self.dec], []):
            _, third, *_ = self.phase(self.file2, self.newer_goals(), *self.cats_, *extra, at="2026-12-22T09:00:00Z")
            self.assertEqual([i["state"] for i in third["items"] if i["id"] == self.step["id"]], ["retired"])
            self.assertEqual(sum(1 for i in third["items"] if i.get("detail") == "hunt:T1"), 1)

    def test_a_later_decision_to_accept_plans_it_anew_under_a_new_id_and_the_old_one_stays_retired(self):
        again = decision(self.d, self.step, "accept", ident="dec-2", made_at="2026-12-20T10:00:00Z", reason="")
        _, third, *_ = self.phase(self.file2, self.newer_goals(), *self.cats_, self.dec, again, at="2026-12-22T09:00:00Z")
        self.assertEqual(k.item(third, self.step["id"])["state"], "retired")
        [new] = [s for s in k.steps(third) if s["detail"] == "hunt:T1"]
        self.assertNotEqual(new["id"], self.step["id"])
        [row] = [c for c in third["changes"] if c["item"] == new["id"]]
        self.assertEqual((row["change"], row["cause"]["kind"], row["cause"]["id"]), ("added", "decision", "dec-2"))
        self.assertIn({"kind": "decision", "input": row["cause"]["input"], "id": "dec-2", "effect": "applied"}, third["read"])
        self.assertNotIn("GAP-rejected-" + self.step["id"], [g["id"] for g in third["gaps"]])

    def test_a_changed_title_in_the_catalogue_lets_the_step_go(self):
        cats = self.cats(hunt={"T1": "Hunt, retitled", "T2": "H2"})
        _, third, *_ = self.phase(self.file2, self.newer_goals(), *cats, at="2026-12-22T09:00:00Z")
        [new] = [s for s in k.steps(third) if s["detail"] == "hunt:T1"]
        self.assertNotEqual(new["id"], self.step["id"])
        self.assertEqual(new["text"], "Hunt, retitled (hunt:T1)")

    def test_the_cycles_pass_the_independent_checker(self):
        third = self.phase(self.file2, self.newer_goals(), *self.cats_, at="2026-12-22T09:00:00Z")[2]
        k.hub_check(self, self.second_text(), [self.old, self.g, *self.cats_, self.dec], name="PLANS_20261221T090000Z.md")
        k.hub_check(self, third, [self.file2, self.newer_goals(), *self.cats_], name="PLANS_20261222T090000Z.md")

    def second_text(self):
        return phasedoc.render(self.second)


class NotTakenIn(Base):
    def test_a_newer_plan_may_be_incorporated_and_is_in_built_from_never_unused_and_the_rest_is_listed_with_its_why(self):
        goals = [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}, {"id": "GOAL-LOE-0009-E-01", "concerns": ["harden:M2"]}]
        cats = self.cats(hunt={"T1": "H"}, harden={"M2": "R2"})
        _, older, *_ = self.phase(self.goals(goals[:1]), cats[0], at=k.T1)
        older_file = as_file(self.d, older, "PLANS_20261214T090000Z.md")
        _, newer, *_ = self.phase(self.goals(goals, name="GOALS_20261213T090000Z.md"), *cats, at=k.T2)
        newer_file = as_file(self.d, newer, "PLANS_20261221T090000Z.md")
        mine = self.goals(goals[:1], name="GOALS_20261214T090000Z.md")
        _, data, text, _ = self.phase(older_file, newer_file, mine, cats[0], "--incorporate", newer_file, at="2026-12-23T09:00:00Z")
        self.assertEqual(data["revised_from"]["name"], older_file.name)             # the newest plan it does not incorporate
        self.assertEqual([r["name"] for r in data["incorporates"]], [newer_file.name])
        self.assertIn(newer_file.name, [b["name"] for b in data["built_from"]])
        self.assertFalse([u for u in data["unused"] if u["name"] == newer_file.name])
        self.assertIn(f"### Not taken in from {newer_file.name}", text)
        rows = {r["item"]: r["why"] for r in data["not_taken_in"]}
        self.assertEqual(rows["STEP-0003"] if "STEP-0003" in rows else None, None)
        self.assertIn("serves-no-goal", rows.values())
        k.hub_check(self, text, [older_file, newer_file, mine, cats[0]], name="PLANS_20261223T090000Z.md")

    def test_incorporating_with_nothing_left_out_is_an_empty_list(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}])
        cat = self.cats(hunt={"T1": "H"})[0]
        _, other, *_ = self.phase(g, cat, at="2026-12-13T09:00:00Z")
        b = as_file(self.d, other, "PLANS_20261213T090000Z.md")
        _, data, *_ = self.phase(g, cat, "--incorporate", b)
        self.assertEqual(data["not_taken_in"], [])


class OwnerLimits(Base):
    """A plain text of limits becomes a limit only through a proposal a person took."""

    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1"]}])
        self.cat = self.cats(hunt={"T1": "H"})[0]
        self.text = write(self.d, "limits.txt", "Nothing runs on a Friday afternoon.\nTwo analysts at most work on one step.\nA third line nobody turned into anything.\n")

    def proposal(self, line, ident, taken=True, becomes_id=None):
        by = 'taken_by = "person:a.rivera"\n' if taken else ""
        bid = f'id = "{becomes_id}"\n' if becomes_id else ""
        return write(self.d, f"{ident}.toml", f'schema = "phase-proposal/1"\nid = "{ident}"\nby = "model:drafter"\n{by}\n[source]\nfile = "limits.txt"\ntext = "{line}"\n\n'
                                              f'[becomes]\nlibrary = "plans"\nkind = "limit"\n{bid}text = "{line}"\n')

    def test_without_a_proposal_the_lines_are_one_gap_with_the_count(self):
        _, data, *_ = self.phase(self.g, self.cat, self.text)
        self.assertEqual([i for i in data["items"] if i["kind"] == "limit"], [])
        gap = next(x for x in data["gaps"] if x["id"] == "GAP-lines-limits.txt")
        self.assertEqual((gap["text"], gap["for"]), ("3 lines of limits.txt were not turned into a limit.", "person"))

    def test_a_taken_proposal_makes_a_current_limit_resting_on_the_line_and_a_model_s_untaken_one_is_proposed(self):
        taken = self.proposal("Nothing runs on a Friday afternoon.", "prop-a")
        untaken = self.proposal("Two analysts at most work on one step.", "prop-b", taken=False)
        _, data, text, _ = self.phase(self.g, self.cat, self.text, taken, untaken)
        [now] = [i for i in data["items"] if i["kind"] == "limit" and i["state"] == "current"]
        [prop] = [i for i in data["items"] if i["kind"] == "limit" and i["state"] == "proposed"]
        from planslib.spine import inputs
        self.assertEqual(now["rests_on"], [{"input": next(b["sha256"] for b in data["built_from"] if b["name"] == "limits.txt"), "id": inputs.line_id("Nothing runs on a Friday afternoon.")}])
        self.assertEqual((now["text"], now["group"]), ("Nothing runs on a Friday afternoon.", "Limits in force"))
        self.assertEqual([p["id"] for p in data["proposed"]], [prop["id"]])
        self.assertIn(prop["id"], [r["id"] for r in data["for_a_person"]])
        self.assertIn("ASM-owner-limits", [a["id"] for a in data["assumptions"]])
        gap = next(x for x in data["gaps"] if x["id"] == "GAP-lines-limits.txt")
        self.assertTrue(gap["text"].startswith("1 line of limits.txt was not turned"))
        self.assertEqual({r["cause"]["kind"] for r in data["proposed"]}, {"proposal"})
        k.hub_check(self, text, [self.g, self.cat, self.text, taken, untaken])

    def test_the_person_taking_it_later_makes_it_current_with_the_proposal_as_the_cause(self):
        untaken = self.proposal("Two analysts at most work on one step.", "prop-b", taken=False)
        _, first, *_ = self.phase(self.g, self.cat, self.text, untaken)
        old = as_file(self.d, first, "PLANS_20261214T090000Z.md")
        taken = self.proposal("Two analysts at most work on one step.", "prop-b", taken=True)
        taken.rename(untaken)
        _, second, *_ = self.phase(old, self.g, self.cat, self.text, untaken, at=k.T2)
        [lim] = [i for i in second["items"] if i["kind"] == "limit"]
        self.assertEqual((lim["state"], lim["id"]), ("current", [i for i in first["items"] if i["kind"] == "limit"][0]["id"]))
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"]) for c in second["changes"]], [(lim["id"], "added", "proposal")])
        self.assertEqual(second["proposed"], [])

    def test_a_proposal_for_a_line_the_file_no_longer_holds_is_not_used_and_a_limit_without_a_proposal_is_never_made(self):
        gone = self.proposal("A line the file does not hold.", "prop-x")
        _, data, *_ = self.phase(self.g, self.cat, self.text, gone)
        self.assertEqual([i for i in data["items"] if i["kind"] == "limit"], [])
        self.assertTrue(any(u["name"] == "prop-x.toml" for u in data["unused"]))


class HandWritten(Base):
    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": "GOAL-LOE-0001-E-01", "text": "Known tasks", "concerns": ["hunt:T1"]}])
        self.cat = self.cats(hunt={"T1": "H"})[0]
        self.folder = self.d / "work"
        write(self.folder, "PLN-0001.json", {"schema": "plans-item/1", "id": "PLN-0001", "kind": "work", "title": "Write the detection for credential dumping",
                                              "aligns": ["goals:GOAL-LOE-0001-E-01"], "links": ["hunt:T1"], "impact": 5, "urgency": 4, "effort": 2})
        write(self.folder, "PLN-0002.json", {"schema": "plans-item/1", "id": "PLN-0002", "kind": "work", "title": "Tidy the wiki", "aligns": ["goals:OBJ-0003"]})

    def test_a_work_record_is_a_step_marked_hand_written_ranked_and_resting_on_its_record(self):
        _, data, text, _ = self.phase(self.g, self.cat, self.folder)
        step = k.by_detail(data, "GOAL-LOE-0001-E-01", "item:PLN-0001")
        shown = {r["label"]: r["text"] for r in step["shown"]}
        self.assertEqual((shown["From"], shown["Module"], step["text"], step["group"]), ("hand-written", "HUNT", "Write the detection for credential dumping", "Known tasks [GOAL-LOE-0001-E-01]"))
        self.assertIn("5", shown["Order"])
        folder = next(b for b in data["built_from"] if b["name"] == "work")
        member = next(r for r in step["rests_on"] if r["id"] == "PLN-0001")
        self.assertEqual((member["input"], len(member["member"])), (folder["sha256"], 64))
        self.assertTrue(step["recommended"])
        self.assertEqual(step["concerns"], ["hunt:T1"])

    def test_a_record_that_aligns_to_no_goal_is_listed_apart_with_a_gap(self):
        _, data, text, _ = self.phase(self.g, self.cat, self.folder)
        step = k.by_detail(data, None, "item:PLN-0002") if False else next(i for i in data["items"] if i.get("detail") == "item:PLN-0002")
        self.assertEqual(step["group"], "Not aligned to a goal")
        self.assertFalse(any(r["id"].startswith("GOAL-") for r in step["rests_on"]))
        gap = next(x for x in data["gaps"] if x["id"] == "GAP-aligns-PLN-0002")
        self.assertEqual((gap["text"], gap["for"]), ("PLN-0002 aligns to no goal of this document", "person"))

    def test_the_document_passes_the_independent_checker_and_a_revise_keeps_the_steps(self):
        _, data, text, _ = self.phase(self.g, self.cat, self.folder)
        k.hub_check(self, text, [self.g, self.cat, self.folder])
        old = as_file(self.d, data, "PLANS_20261214T090000Z.md")
        _, second, text2, _ = self.phase(old, self.g, self.cat, self.folder, at=k.T2)
        self.assertEqual(second["changes"], [])
        self.assertEqual({i["id"]: i["sha256"] for i in second["items"]}, {i["id"]: i["sha256"] for i in data["items"]})
        k.hub_check(self, text2, [old, self.g, self.cat, self.folder], name="PLANS_20261221T090000Z.md")

    def test_a_collection_record_or_one_with_no_id_is_not_used(self):
        write(self.folder, "x.json", {"schema": "plans-item/1", "kind": "work", "title": "No id"})
        write(self.folder, "PLN-0003.json", {"schema": "plans-item/1", "id": "PLN-0003", "kind": "collection", "title": "Collect", "aligns": []})
        _, data, *_ = self.phase(self.g, self.cat, self.folder)
        self.assertEqual(sorted(i["detail"] for i in data["items"] if i["kind"] == "step" and str(i["detail"]).startswith("item:")), ["item:PLN-0001", "item:PLN-0002"])
        self.assertEqual(len([u for u in data["unused"] if u["name"] in ("x.json", "PLN-0003.json")]), 2)


class Learn(Base):
    def test_a_lesson_is_read_by_the_key_for_and_an_older_document_by_the_shown_label(self):
        g = self.goals([{"id": "GOAL-LOE-0001-E-01", "concerns": ["w"]}])
        for form, new in (("key", True), ("label", False)):
            item = {"carried": True, "id": "PRP-0001", "kind": "proposal", "state": "current", "text": "Add the second approver.", "rests_on": []}
            if new:
                item["for"] = "plans"
                item["asks"] = "change"
            else:
                item["shown"] = [{"label": "For", "text": "plans"}]
            other = {"carried": True, "id": "PRP-0002", "kind": "proposal", "state": "current", "text": "Not for plans.", "rests_on": []}
            if new:
                other["for"] = "goals"
            data = {"library": "learn", "version": "0.1.0", "case": None, "made_at": "2026-12-16T09:00:00Z", "headline": "invented", "built_from": [],
                    "revised_from": None, "items": [item, other], "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
                    "read": [], "unused": [], "suggested_timing": []}
            learn = write(self.d, f"LEARN_{form}.md", phasedoc.render(phasedoc.prepare(data)[0]))
            _, out, *_ = self.phase(g, learn)
            self.assertEqual([i["text"] for i in out["items"] if i["state"] == "proposed"], ["Add the second approver."], form)


SIBLINGS = {"hunt": ("HUNT", "attackhunt"), "harden": ("HARDEN", "attackharden"), "assess": ("ASSESS", "attackassess"), "clear": ("CLEAR", "attackclear")}


class RealCatalogues(unittest.TestCase):
    def test_the_whole_catalogues_of_the_siblings_are_read_as_inputs_and_every_reference_of_the_example_goals_becomes_a_step_with_its_real_title(self):
        missing = [name for name, (folder, module) in SIBLINGS.items() if not (REPO.parent / folder / module).is_dir()]
        if missing:
            self.skipTest("a sibling is not beside this repository: " + ", ".join(missing))
        work = tmp(self)
        paths = []
        for name, (folder, module) in SIBLINGS.items():
            done = subprocess.run([sys.executable, "-B", "-m", module, "catalogue", "--json"], cwd=REPO.parent / folder, capture_output=True,
                                  env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, timeout=120)
            self.assertEqual(done.returncode, 0, name)
            paths.append(write(work, f"{name}.json", done.stdout))
        self.assertGreater(paths[0].stat().st_size, 200_000)                        # larger than a record: a catalogue may be 16 MiB
        inputs = [k.INPUTS / "goals" / "GOALS_20261212T090000Z.md", *paths]
        started = time.monotonic()
        code, data, text, err = k.run([*inputs, "--case", k.CASE, "--made-at", k.T1])
        took = time.monotonic() - started
        self.assertEqual((code, err), (0, ""))
        goals = phasedoc.parse(inputs[0].read_text(encoding="utf-8"))[0]
        wanted = {(g["id"], c) for g in goals["items"] if g["kind"] == "goal" for c in g["concerns"] if ":" in c}
        have = {(next(r["id"] for r in s["rests_on"] if r["id"].startswith("GOAL-")), s["detail"]) for s in k.steps(data) if ":" in s["detail"] and not s["detail"].startswith("measure:")}
        self.assertEqual(have, wanted)
        for step in k.steps(data):
            if not step["detail"].startswith("measure:"):
                self.assertTrue(step["text"].endswith(f"({step['detail']})") and len(step["text"]) > len(step["detail"]) + 3, step["text"])
        self.assertEqual([g for g in data["gaps"] if g["id"].startswith(("GAP-notin", "GAP-nocat"))], [])
        self.assertLess(took, 30)
        print(f"real catalogues: {len(k.steps(data))} steps, {took:.2f} s")
        assess = json.loads(paths[2].read_text(encoding="utf-8"))["items"]
        coloned = next(i for i in assess if ":" in i["id"])                          # an ASSESS ID such as `detect:T1001`: split at the FIRST colon
        g = k.goals_doc(work, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["assess:" + coloned["id"]]}], name="GOALS_20261213T090000Z.md")
        _, one, *_ = k.run([g, *paths, "--made-at", k.T1])
        [step] = k.steps(one)
        self.assertEqual((step["detail"], step["text"]), ("assess:" + coloned["id"], f"{coloned['title']} (assess:{coloned['id']})"))

    def test_an_id_with_colons_splits_at_the_first_colon(self):
        d = tmp(self)
        g = k.goals_doc(d, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["assess:state:T1:x", "assess:detect:T2"]}])
        cat = k.catalogue(d, "assess", {"state:T1:x": "A state check", "detect:T2": "A detection check"})
        _, data, *_ = k.run([g, cat, "--made-at", k.T1])
        self.assertEqual(sorted((s["detail"], s["text"]) for s in k.steps(data)), [("assess:detect:T2", "A detection check (assess:detect:T2)"),
                                                                                  ("assess:state:T1:x", "A state check (assess:state:T1:x)")])


if __name__ == "__main__":
    unittest.main()
