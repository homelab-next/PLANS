"""Revision 5 (patch 1) of the phase-document contract, as PLANS follows it: a lesson that is `for` this module is read whatever its state
and becomes a `proposed` row, a person's decision about the lesson applies it or rejects it, a model's counts for nothing, what "done"
means, a carried item, one row for rows that say the same, and the layout of 4.1. Every document is also judged by HUB's independent
checker where HUB is beside this repository."""
import unittest

from planslib.spine import phasedoc

from . import phasekit as k
from .support import write
from .test_phase_rev4 import LANE, as_file
from .test_phase_spec import Base

PERSON, MODEL = "person:a.rivera", "model:helper"
NA_LANE = "Not applicable by record"
GOAL = "GOAL-LOE-0001-E-01"


def learn_doc(folder, items, name="LEARN_20261216T090000Z.md", made_at="2026-12-16T09:00:00Z"):
    """A LEARN-shaped document: (text, the module it is for, its state, its kind) as LEARN writes its items; returns (the path, the data)."""
    rows = [{"carried": True, "id": f"PRP-{n:04d}", "kind": kind, "state": state, "text": text, "rests_on": [], "for": to, "asks": "change"}
            for n, (text, to, state, kind) in enumerate(items, 1)]
    data = {"library": "learn", "version": "0.1.0", "case": k.CASE, "made_at": made_at, "headline": "invented", "built_from": [], "revised_from": None,
            "items": rows, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [], "unused": [],
            "suggested_timing": []}
    data, _ = phasedoc.prepare(data)
    return write(folder, name, phasedoc.render(data)), data


def decision(folder, about, word="accept", by=PERSON, ident="dec-1", made_at="2026-12-17T10:00:00Z", library="learn", sha=None, proposal=None):
    lines = ['schema = "phase-decision/1"', f'id = "{ident}"', f'decision = "{word}"'] + (['reason = "Not wanted."'] if word == "reject" else []) + \
            [f'by = "{by}"', f'made_at = "{made_at}"', "", "[about]",
             f'library = "{library}"', f'item = "{about["id"]}"', f'item_sha256 = "{sha or about["sha256"]}"']
    if proposal:
        lines.append(f'proposal = "{proposal}"')
    return write(folder, f"{ident}.toml", "\n".join(lines) + "\n")


def read_of(data, kind):
    return sorted((r["id"], r["effect"]) for r in data["read"] if r["kind"] == kind)


class Base5(Base):
    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": GOAL, "concerns": ["hunt:T1", "hunt:T2"]}])
        self.cat = self.cats(hunt={"T1": "One", "T2": "Two"})[0]
        _, self.first, *_ = self.phase(self.g, self.cat)
        self.old = as_file(self.d, self.first, "PLANS_20261214T090000Z.md")
        self.t1, self.t2 = k.by_detail(self.first, GOAL, "hunt:T1"), k.by_detail(self.first, GOAL, "hunt:T2")
        self.texts = [f"Add to the prerequisites of {self.t1['id']}: The directory team had not been asked.",
                      f"Plan first, before {self.t2['id']}: The backup host was down.",
                      f"Reword {self.t1['id']}: It is not said which weekdays.",
                      f"Add to the prerequisites of {self.t2['id']}: Wait for {self.t1['id']} to report."]

    def lessons(self, *rows, **kw):
        return learn_doc(self.d, rows, **kw)

    def cycle2(self, *extra, base=None, at=k.T2):
        """(the data, the text) of the second document, judged by HUB's independent checker with its inputs."""
        paths = [base or self.old, self.g, self.cat, *extra]
        _, data, text, err = self.phase(*paths, at=at)
        self.assertIsNotNone(data, err)
        k.hub_check(self, text, paths, name="PLANS_" + at.replace("-", "").replace(":", "") + ".md")
        return data, text

    def proposed_by_lesson(self, data):
        return [r for r in data["proposed"] if r["cause"]["kind"] == "lesson"]


class Reading(Base5):
    def test_every_item_for_plans_is_read_whatever_its_state_and_becomes_its_own_proposed_row_caused_by_the_lesson(self):
        learn, doc = self.lessons((self.texts[0], "plans", "proposed", "proposal"), ("Look into one.", "plans", "current", "lead"),
                                  ("Gone.", "plans", "retired", "proposal"), ("For another module.", "goals", "proposed", "proposal"))
        data, text = self.cycle2(learn)
        rows = self.proposed_by_lesson(data)
        self.assertEqual(sorted(r["cause"]["id"] for r in rows), ["PRP-0001", "PRP-0002"])        # proposed and current; a retired one is withdrawn
        for row in rows:
            self.assertEqual((row["item"], row["change"], row["cause"]["input"], row["cause"]["name"]), (None, "added", doc["sha256"], learn.name))
            self.assertEqual(k.item(data, row["id"])["state"], "proposed")
        self.assertEqual(read_of(data, "lesson"), [("PRP-0001", "proposed"), ("PRP-0002", "proposed"), ("PRP-0003", "nothing-to-change")])
        self.assertEqual(data["changes"], [])                                        # a lesson only proposes: nothing is changed
        self.assertNotIn("PRP-0004", [r["id"] for r in data["read"]])
        self.assertEqual(sorted(r["id"] for r in rows), sorted(r["id"] for r in data["for_a_person"] if r["kind"] == "proposal"))
        self.assertFalse([u for u in data["unused"] if u["name"] == learn.name])       # a LEARN document with a lesson for PLANS is never unused
        self.assertIn("Take or leave:", text)

    def test_a_learn_document_with_nothing_for_plans_is_one_row_none_for_this_module_and_is_not_unused(self):
        learn, doc = self.lessons(("For goals.", "goals", "proposed", "proposal"))
        data, _ = self.cycle2(learn)
        self.assertEqual([r for r in data["read"] if r["kind"] == "lesson"],
                         [{"kind": "lesson", "input": doc["sha256"], "id": learn.name, "effect": "none-for-this-module"}])
        self.assertEqual(self.proposed_by_lesson(data), [])
        self.assertFalse([u for u in data["unused"] if u["name"] == learn.name])

    def test_a_lesson_is_proposed_once_and_the_row_is_carried_while_nobody_decides(self):
        learn, _ = self.lessons((self.texts[0], "plans", "proposed", "proposal"))
        data, _ = self.cycle2(learn)
        again, _ = self.cycle2(learn, base=as_file(self.d, data, "PLANS_20261221T090000Z.md"), at="2026-12-22T09:00:00Z")
        self.assertEqual((again["proposed"], again["changes"]), (data["proposed"], []))
        self.assertEqual(read_of(again, "lesson"), [("PRP-0001", "proposed")])


class Deciding(Base5):
    def setUp(self):
        super().setUp()
        self.learn, self.doc = self.lessons(*((t, "plans", "proposed", "proposal") for t in self.texts))
        self.items = {i["id"]: i for i in self.doc["items"]}

    def test_a_persons_accept_of_add_to_the_prerequisites_makes_a_limit_with_the_decision_as_cause_and_the_lesson_in_also(self):
        dec = decision(self.d, self.items["PRP-0001"])
        data, _ = self.cycle2(self.learn, dec)
        [limit] = [i for i in data["items"] if i["kind"] == "limit" and "waits for" in i["text"] and i["state"] == "current"]
        self.assertEqual((limit["state"], limit["text"]), ("current", f"{self.t1['id']} waits for: The directory team had not been asked."))
        [row] = [c for c in data["changes"] if c["item"] == limit["id"]]
        self.assertEqual((row["change"], row["cause"]["kind"], row["cause"]["id"]), ("added", "decision", "dec-1"))
        self.assertEqual([(a["kind"], a["id"], a["input"]) for a in row["also"]], [("lesson", "PRP-0001", self.doc["sha256"])])
        self.assertNotIn(limit["id"], [r["id"] for r in data["proposed"]])                      # the row goes
        self.assertEqual(dict(read_of(data, "lesson"))["PRP-0001"], "applied")
        self.assertEqual(dict(read_of(data, "decision")), {"dec-1": "applied"})
        self.assertEqual(self.first["items"] and [i["sha256"] for i in k.steps(data)], [self.t1["sha256"], self.t2["sha256"]])       # no step is edited

    def test_a_wait_that_names_another_step_orders_the_step_after_it(self):
        dec = decision(self.d, self.items["PRP-0004"])
        data, _ = self.cycle2(self.learn, dec)
        order = [i["id"] for i in data["items"] if i["kind"] == "step" and i["state"] == "current"]
        self.assertEqual(order, [self.t1["id"], self.t2["id"]])
        shown = {r["label"]: r["text"] for r in k.item(data, self.t2["id"])["shown"]}
        self.assertTrue(shown["Order"].endswith(f"after {self.t1['id']}"), shown)
        [row] = [c for c in data["changes"] if c["item"] == self.t2["id"]]
        self.assertEqual((row["change"], row["cause"]["kind"]), ("changed", "decision"))

    def test_a_persons_accept_of_plan_first_is_a_new_hand_written_step_from_a_lesson_ordered_before_the_step(self):
        dec = decision(self.d, self.items["PRP-0002"])
        data, text = self.cycle2(self.learn, dec)
        new = next(i for i in data["items"] if i["kind"] == "step" and i["id"] not in (self.t1["id"], self.t2["id"]) and i["state"] == "current")
        self.assertEqual(new["text"], self.texts[1])
        shown = {r["label"]: r["text"] for r in new["shown"]}
        self.assertEqual(shown["From"], "lesson")
        order = [i["id"] for i in data["items"] if i["kind"] == "step" and i["state"] == "current"]
        self.assertLess(order.index(new["id"]), order.index(self.t2["id"]))
        [row] = [c for c in data["changes"] if c["item"] == new["id"]]
        self.assertEqual((row["cause"]["kind"], row["cause"]["id"], row["also"][0]["kind"]), ("decision", "dec-1", "lesson"))
        self.assertTrue(f"after {new['id']}" in {r["label"]: r["text"] for r in k.item(data, self.t2["id"])["shown"]}["Order"])
        self.assertEqual(self.proposed_by_lesson(data) and [r for r in data["proposed"] if r["id"] == new["id"]], [])

    def test_an_accept_of_reword_leaves_the_row_waiting_and_says_this_module_does_not_know_how_to_apply_it(self):
        dec = decision(self.d, self.items["PRP-0003"])
        data, _ = self.cycle2(self.learn, dec)
        [row] = [r for r in data["proposed"] if r["cause"]["id"] == "PRP-0003"]
        self.assertIn("accepted, and this module does not know how to apply it: a person edits the input", row["text"])
        self.assertEqual(k.item(data, row["id"])["state"], "proposed")
        self.assertEqual((dict(read_of(data, "lesson"))["PRP-0003"], dict(read_of(data, "decision"))["dec-1"]), ("nothing-to-change", "nothing-to-change"))
        self.assertEqual([i["text"] for i in k.steps(data)], ["One (hunt:T1)", "Two (hunt:T2)"])           # the step's words come from the catalogue

    def test_a_reject_removes_the_row_and_the_lesson_is_not_proposed_again_while_its_hash_is_unchanged(self):
        dec = decision(self.d, self.items["PRP-0001"], "reject")
        data, _ = self.cycle2(self.learn, dec)
        self.assertNotIn("PRP-0001", [r["cause"]["id"] for r in data["proposed"]])
        self.assertEqual(dict(read_of(data, "lesson"))["PRP-0001"], "rejected")
        [row] = [c for c in data["changes"] if c["cause"]["kind"] == "decision"]
        self.assertEqual((row["change"], row["also"][0]["id"]), ("retired", "PRP-0001"))
        retired = k.item(data, row["item"])
        self.assertEqual(retired["state"], "retired")
        later = as_file(self.d, data, "PLANS_20261221T090000Z.md")
        data3, _ = self.cycle2(self.learn, dec, base=later, at="2026-12-22T09:00:00Z")
        self.assertNotIn("PRP-0001", [r["cause"]["id"] for r in data3["proposed"]])
        self.assertEqual((dict(read_of(data3, "lesson"))["PRP-0001"], data3["changes"]), ("rejected", []))
        data4, _ = self.cycle2(self.learn, base=later, at="2026-12-22T09:00:00Z")                  # the decision need not be handed in again
        self.assertNotIn("PRP-0001", [r["cause"]["id"] for r in data4["proposed"]])
        self.assertEqual(data4["changes"], [])

    def test_a_model_or_persona_decision_about_a_lesson_counts_for_nothing_and_the_row_stays(self):
        for by in (MODEL, "persona:analyst"):
            dec = decision(self.d, self.items["PRP-0001"], by=by, ident="dec-m")
            data, _ = self.cycle2(self.learn, dec)
            self.assertEqual(dict(read_of(data, "decision"))["dec-m"], "counts-for-nothing")
            self.assertEqual(dict(read_of(data, "lesson"))["PRP-0001"], "proposed")
            self.assertIn("PRP-0001", [r["cause"]["id"] for r in data["proposed"]])
            self.assertEqual(data["changes"], [])
            self.assertEqual([u for u in data["unused"] if u["name"] == "dec-m.toml"], [{"name": "dec-m.toml", "why": "counts for nothing: a decision counts only when a person made it", "fault": False}])

    def test_a_decision_whose_hash_is_not_the_lessons_is_stale_and_changes_nothing(self):
        dec = decision(self.d, self.items["PRP-0001"], sha="0" * 64, ident="dec-s")
        data, _ = self.cycle2(self.learn, dec)
        self.assertEqual(dict(read_of(data, "decision"))["dec-s"], "stale")
        self.assertEqual((data["changes"], dict(read_of(data, "lesson"))["PRP-0001"]), ([], "proposed"))

    def test_a_person_may_decide_on_plans_own_proposed_row_and_it_applies_the_same_way(self):
        data, _ = self.cycle2(self.learn)
        row = next(r for r in data["proposed"] if r["cause"]["id"] == "PRP-0001")
        item = k.item(data, row["id"])
        dec = decision(self.d, item, library="plans", proposal=row["id"], ident="dec-own", made_at="2026-12-22T10:00:00Z")
        later = as_file(self.d, data, "PLANS_20261221T090000Z.md")
        data2, _ = self.cycle2(self.learn, dec, base=later, at="2026-12-23T09:00:00Z")
        applied = k.item(data2, row["id"])
        self.assertEqual((applied["state"], applied["kind"]), ("current", "limit"))
        [change] = data2["changes"]
        self.assertEqual((change["item"], change["cause"]["kind"], change["cause"]["id"], change["also"][0]["id"]), (row["id"], "decision", "dec-own", "PRP-0001"))
        self.assertEqual(dict(read_of(data2, "lesson"))["PRP-0001"], "applied")

    def test_what_a_decision_applied_stays_applied_and_changes_nothing_when_the_documents_are_handed_in_again(self):
        decs = [decision(self.d, self.items["PRP-0001"]), decision(self.d, self.items["PRP-0002"], ident="dec-2")]
        data, _ = self.cycle2(self.learn, *decs)
        later = as_file(self.d, data, "PLANS_20261221T090000Z.md")
        for extra in ((self.learn, *decs), (self.learn,), ()):
            again, _ = self.cycle2(*extra, base=later, at="2026-12-22T09:00:00Z")
            self.assertEqual(again["changes"], [], [type(e) for e in extra])
            self.assertEqual(sorted(i["sha256"] for i in again["items"] if i["state"] == "current"), sorted(i["sha256"] for i in data["items"] if i["state"] == "current"))

    def test_a_lesson_whose_words_changed_is_a_new_lesson_and_is_proposed_again(self):
        dec = decision(self.d, self.items["PRP-0001"], "reject")
        data, _ = self.cycle2(self.learn, dec)
        learn2, _ = self.lessons((self.texts[0] + " Twice.", "plans", "proposed", "proposal"), name="LEARN_20261220T090000Z.md", made_at="2026-12-20T09:00:00Z")
        data2, _ = self.cycle2(learn2, base=as_file(self.d, data, "PLANS_20261221T090000Z.md"), at="2026-12-22T09:00:00Z")
        self.assertEqual([r["cause"]["id"] for r in data2["proposed"]].count("PRP-0001"), 1)            # the rejected words stay rejected; these are new


class Done(Base):
    """E6: what "done" means for planning."""

    def setUp(self):
        super().setUp()
        self.g = self.goals([{"id": GOAL, "concerns": ["hunt:T1", "clear:T1", "harden:M1", "assess:A1"]}])
        self.cs = self.cats(hunt={"T1": "H"}, clear={"T1": "C"}, harden={"M1": "R"}, assess={"A1": "A"})
        _, self.first, *_ = self.phase(self.g, *self.cs)
        self.old = as_file(self.d, self.first, "PLANS_20261214T090000Z.md")

    def second(self, results):
        outs = []
        for n, (detail, result) in enumerate(results.items()):
            step = k.by_detail(self.first, GOAL, detail)
            outs.append(k.outcome(self.d, step, result, what="Done another way." if result in ("done-differently", "partly") else None, ident=f"out-{n}"))
        _, data, text, _ = self.phase(self.old, self.g, *self.cs, *outs, at=k.T2)
        k.hub_check(self, text, [self.old, self.g, *self.cs, *outs], name="PLANS_20261221T090000Z.md")
        return data

    def test_done_and_done_differently_are_already_done_not_applicable_is_its_own_lane_and_partly_and_not_done_stay_planned(self):
        data = self.second({"hunt:T1": "done", "clear:T1": "done-differently", "harden:M1": "not-applicable", "assess:A1": "partly"})
        lanes = {i["detail"]: i.get("lane") for i in k.steps(data)}
        self.assertEqual(lanes, {"hunt:T1": LANE, "clear:T1": LANE, "harden:M1": NA_LANE, "assess:A1": None})
        differently = k.by_detail(data, GOAL, "clear:T1")
        self.assertEqual([(b["label"], b["text"]) for b in differently["beside"]], [("Outcome", "done-differently: Done another way.")])        # the difference is shown
        for detail in ("hunt:T1", "clear:T1", "harden:M1", "assess:A1"):
            self.assertEqual(k.by_detail(data, GOAL, detail)["sha256"], k.by_detail(self.first, GOAL, detail)["sha256"])       # no hash changes
        self.assertEqual(data["changes"], [])
        self.assertIn("2 already done by record, 1 not applicable by record", data["headline"])

    def test_not_done_stays_planned_with_the_record_beside_it(self):
        data = self.second({"hunt:T1": "not-done"})
        step = k.by_detail(data, GOAL, "hunt:T1")
        self.assertEqual(("lane" in step, step["beside"][0]["text"][:8]), (False, "not-done"))


class Carried(Base):
    def test_a_limit_that_appears_again_under_the_same_id_is_carried_and_is_not_a_row_of_not_carried(self):
        g = self.goals([{"id": GOAL, "concerns": ["hunt:T1", "hunt:T2"]}])
        cat = self.cats(hunt={"T1": "One", "T2": "Two"})[0]
        lim = k.limits(self.d, 'have = ["address"]\nmax_steps_per_goal = 1\n')
        _, first, *_ = self.phase(g, cat, lim)
        old = as_file(self.d, first, "PLANS_20261214T090000Z.md")
        _, second, text, _ = self.phase(old, g, cat, lim, "--supersede", at=k.T2)
        limits = [i["id"] for i in first["items"] if i["kind"] == "limit"]
        self.assertTrue(limits)
        self.assertEqual([i["id"] for i in second["items"] if i["kind"] == "limit"], limits)
        self.assertEqual([r["item"] for r in second["not_carried"] if r["item"] in limits], [])
        k.hub_check(self, text, [old, g, cat, lim], name="PLANS_20261221T090000Z.md")


class Noise(Base):
    def test_outcomes_for_no_step_are_one_unused_row_with_a_count_and_the_first_five_names(self):
        g = self.goals([{"id": GOAL, "concerns": ["hunt:T1"]}])
        cat = self.cats(hunt={"T1": "One"})[0]
        _, first, *_ = self.phase(g, cat)
        old = as_file(self.d, first, "PLANS_20261214T090000Z.md")
        step = k.by_detail(first, GOAL, "hunt:T1")
        outs = [k.outcome(self.d, {"id": f"STEP-9{n:03d}", "sha256": "a" * 64}, "done", ident=f"out-{n}") for n in range(8)]
        _, data, text, _ = self.phase(old, g, cat, *outs, at=k.T2)
        [row] = [u for u in data["unused"] if "count" in u]
        self.assertEqual((row["count"], row["names"], row["fault"]), (8, [f"out-{n}.toml" for n in range(5)], False))
        self.assertEqual(row["name"], "8 outcomes")
        self.assertEqual(len([u for u in data["unused"] if u["name"].startswith("out-")]), 0)
        self.assertIn("8 outcomes (8 inputs: out-0.toml, out-1.toml, out-2.toml, out-3.toml, out-4.toml, ...)", text)
        self.assertIn(step["id"], [i["id"] for i in data["items"]])
        k.hub_check(self, text, [old, g, cat, *outs], name="PLANS_20261221T090000Z.md")

    def test_goals_with_the_same_gap_are_one_gap_that_lists_them_and_one_goal_keeps_its_own_words(self):
        g = self.goals([{"id": f"GOAL-LOE-0001-E-0{n}", "concerns": ["hunt:T1"]} for n in (1, 2, 3)])
        cat = self.cats(hunt={"T1": "One"})[0]
        _, data, text, _ = self.phase(g, cat)
        [gap] = [x for x in data["gaps"] if x["id"] == "GAP-nomeasure"]
        self.assertEqual(gap["items"], [f"GOAL-LOE-0001-E-0{n}" for n in (1, 2, 3)])
        self.assertFalse([x for x in data["gaps"] if x["id"].startswith("GAP-nomeasure-")])
        self.assertIn("goals have no measure: no step can show progress on them To close it: state a measure of effectiveness for the effect, in Strat2Task: "
                      "GOAL-LOE-0001-E-01, GOAL-LOE-0001-E-02, GOAL-LOE-0001-E-03", text)
        k.hub_check(self, text, [g, cat])
        one = self.goals([{"id": GOAL, "concerns": ["hunt:T1"]}], name="GOALS_20261215T090000Z.md")
        _, alone, *_ = self.phase(one, cat)
        self.assertIn(f"GAP-nomeasure-{GOAL}", [x["id"] for x in alone["gaps"]])


class Help(unittest.TestCase):
    def test_phase_help_prints_usage_and_exits_0_and_a_catalogue_is_a_positional_input(self):
        from .support import run
        code, out, err = run(["phase", "--help"])
        self.assertEqual(code, 0)
        self.assertIn("usage: plans phase", out)
        self.assertIn("[INPUT ...]", out)


class Forms(Base):
    def test_the_outcome_and_issue_forms_fill_themselves_in_from_the_document_and_a_limit_gets_a_first_comment_line(self):
        from planslib.spine.canon import sha256
        from .support import run
        g = self.goals([{"id": GOAL, "concerns": ["hunt:T1"]}])
        cat = self.cats(hunt={"T1": "One"})[0]
        lim = k.limits(self.d, "max_steps_per_goal = 1\n")
        _, data, text, _ = self.phase(g, cat, lim)
        doc = write(self.d, "PLANS_20261214T090000Z.md", text)
        step = k.steps(data)[0]
        code, out, err = run(["outcome", "new", str(doc), step["id"]])
        self.assertEqual(code, 0, err)
        self.assertIn(f'id = "out-{sha256(["plans", step["id"], step["sha256"]])[:8]}"', out)
        self.assertIn(f'sha256 = "{step["sha256"]}"', out)
        self.assertIn(f'document = "{data["sha256"]}"', out)
        self.assertFalse(out.startswith("# this kind of item"))
        limit = next(i for i in data["items"] if i["kind"] == "limit")
        code, out, _ = run(["outcome", "new", str(doc), limit["id"]])
        self.assertTrue(out.startswith("# this kind of item is not something an outcome is written against"))
        code, out, _ = run(["issue", "new", str(doc), step["id"]])
        self.assertIn(f'id = "iss-{sha256(["plans", step["id"], step["sha256"]])[:8]}"', out)
        self.assertEqual(run(["outcome", "new", str(doc), "STEP-9999"])[0], 2)
        self.assertEqual(run(["outcome", "new", str(doc)])[0], 2)


if __name__ == "__main__":
    unittest.main()
