"""Patch 5.2 of the phase-document contract, as PLANS follows it (H1): an item for `plans` becomes PLANS's own `proposed` row only when it says
`asks: change`; one that asks for attention, or says nothing, is one `read` row `noted` and a line under `### For your attention`, and a decision
about it changes nothing. Decisions about another module's items are one `unused` row. Every document is judged by HUB's independent checker."""
import unittest

from planslib.spine import phasedoc

from . import phasekit as k
from .support import write
from .test_phase_rev5 import Base5, GOAL, MODEL, PERSON, decision, read_of

LEAD = "Look into how often the weekly check is really made."


def mixed_doc(folder, rows, name="LEARN_20261216T090000Z.md"):
    """A LEARN-shaped document: (id, kind, text, asks or None) for `plans`, as LEARN writes them from patch 5.2; returns (the path, the data)."""
    items = []
    for ident, kind, text, asks in rows:
        item = {"carried": True, "id": ident, "kind": kind, "state": "proposed" if asks == "change" else "current", "text": text, "rests_on": [], "for": "plans"}
        if asks:
            item["asks"] = asks
        items.append(item)
    data = {"library": "learn", "version": "0.1.0", "case": k.CASE, "made_at": "2026-12-16T09:00:00Z", "headline": "invented", "built_from": [],
            "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [], "read": [],
            "unused": [], "suggested_timing": []}
    data, _ = phasedoc.prepare(data)
    return write(folder, name, phasedoc.render(data)), data


class Attention(Base5):
    def doc(self, *extra):
        return mixed_doc(self.d, [("PRP-0001", "proposal", f"Add to the prerequisites of {self.t1['id']}: The directory team had not been asked.", "change"),
                                  ("LED-0002", "lead", LEAD, "attention"), *extra])

    def test_an_item_that_asks_for_attention_is_one_noted_row_and_a_line_and_no_proposed_or_changes_row(self):
        learn, doc = self.doc()
        data, text = self.cycle2(learn)
        self.assertEqual(read_of(data, "lesson"), [("LED-0002", "noted"), ("PRP-0001", "proposed")])
        [row] = [r for r in data["read"] if r["id"] == "LED-0002"]
        self.assertEqual((row["from"], row["text"]), ("learn", LEAD))
        self.assertEqual([r["cause"]["id"] for r in self.proposed_by_lesson(data)], ["PRP-0001"])
        self.assertEqual(data["changes"], [])
        self.assertNotIn(phasedoc.NO_ASKS, [a["stands_for"] for a in data["assumptions"]])      # it said what it asks
        self.assertEqual([r for r in data["for_a_person"] if r["kind"] == "attention"], [{"kind": "attention", "id": "LED-0002", "from": "learn", "text": LEAD}])
        above = text.split("## 3. What to do")[0]
        self.assertTrue(above.rstrip().endswith(f"### For your attention\n\nlearn LED-0002: {LEAD}"))
        self.assertFalse([u for u in data["unused"] if u["name"] == learn.name])

    def test_an_item_with_for_and_no_asks_is_read_as_attention_with_one_assumption_however_many(self):
        learn, _ = self.doc(("LED-0003", "lead", "Look at the second note.", None), ("LED-0004", "lead", "Look at the third note.", None))
        data, text = self.cycle2(learn)
        self.assertEqual(read_of(data, "lesson"), [("LED-0002", "noted"), ("LED-0003", "noted"), ("LED-0004", "noted"), ("PRP-0001", "proposed")])
        self.assertEqual([a["stands_for"] for a in data["assumptions"]].count(phasedoc.NO_ASKS), 1)
        self.assertEqual(len(self.proposed_by_lesson(data)), 1)
        self.assertEqual(text.count("### For your attention"), 1)

    def test_a_proposal_with_no_asks_is_not_put_up_for_a_decision(self):
        learn, _ = mixed_doc(self.d, [("PRP-0001", "proposal", self.texts[0], None)])
        data, _ = self.cycle2(learn)
        self.assertEqual((self.proposed_by_lesson(data), data["changes"]), ([], []))
        self.assertEqual(read_of(data, "lesson"), [("PRP-0001", "noted")])

    def test_a_decision_about_an_item_that_asks_for_attention_changes_nothing_and_is_read(self):
        learn, doc = self.doc()
        items = {i["id"]: i for i in doc["items"]}
        dec = decision(self.d, items["LED-0002"])
        data, _ = self.cycle2(learn, dec)
        self.assertEqual(dict(read_of(data, "decision")), {"dec-1": "nothing-to-change"})
        self.assertEqual(data["changes"], [])
        self.assertEqual(read_of(data, "lesson"), [("LED-0002", "noted"), ("PRP-0001", "proposed")])
        self.assertFalse([u for u in data["unused"] if u["name"] == dec.name])
        model = decision(self.d, items["LED-0002"], by=MODEL, ident="dec-m")
        data, _ = self.cycle2(learn, model)
        self.assertEqual(dict(read_of(data, "decision")), {"dec-m": "counts-for-nothing"})

    def test_a_persons_accept_of_the_proposal_still_adds_the_limit_with_the_decision_as_cause_and_the_lesson_in_also(self):
        learn, doc = self.doc()
        items = {i["id"]: i for i in doc["items"]}
        dec = decision(self.d, items["PRP-0001"])
        data, text = self.cycle2(learn, dec)
        [limit] = [i for i in data["items"] if i["kind"] == "limit" and i["state"] == "current" and "waits for" in i["text"]]
        self.assertEqual(limit["text"], f"{self.t1['id']} waits for: The directory team had not been asked.")
        [row] = [c for c in data["changes"] if c["item"] == limit["id"]]
        self.assertEqual((row["change"], row["cause"]["kind"], row["cause"]["id"]), ("added", "decision", "dec-1"))
        self.assertEqual([(a["kind"], a["id"], a["input"]) for a in row["also"]], [("lesson", "PRP-0001", doc["sha256"])])
        self.assertEqual(self.proposed_by_lesson(data), [])
        self.assertEqual(dict(read_of(data, "lesson")), {"LED-0002": "noted", "PRP-0001": "applied"})
        self.assertEqual(len([c for c in data["changes"] if c["cause"]["kind"] == "lesson"]), 0)       # the lead made no change
        self.assertIn("learn LED-0002", text)                                                          # and it is still shown for attention

    def test_decisions_about_another_modules_items_are_one_unused_row(self):
        learn, _ = self.doc()
        paths = [decision(self.d, {"id": f"T-0{n}", "sha256": "ab" * 32}, ident=f"dec-s{n}", library="goals") for n in (1, 2, 3)]
        data, _ = self.cycle2(learn, *paths)
        [row] = [u for u in data["unused"] if u["why"] == "a decision about another module"]
        self.assertEqual((row["count"], row["fault"], row["name"]), (3, False, "3 decisions"))
        self.assertEqual(row["names"], sorted(p.name for p in paths))
        one, _ = self.cycle2(learn, paths[0])
        self.assertEqual([u["name"] for u in one["unused"] if u["why"] == "a decision about another module"], [paths[0].name])


if __name__ == "__main__":
    unittest.main()
