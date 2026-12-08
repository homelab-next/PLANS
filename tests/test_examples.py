"""The shipped examples are made BY RUNNING THE LIBRARY (tests/make_examples.py) and compared byte for byte; they cover every
state, flag and gap the design names, and hold nothing private."""
import json
import unittest

from .make_examples import AS_OF, SNAPS, build
from .support import CATALOGUES, EXAMPLES, KINDS, inproc, tmp


def files(root):
    return {f"{kind}/{p.name}": p.read_bytes() for kind in KINDS for p in sorted((root / kind).glob("*")) if (root / kind).is_dir()}


class Shipped(unittest.TestCase):
    def test_making_the_examples_again_gives_the_shipped_bytes(self):
        work = tmp(self)
        build(work / "again")
        self.assertEqual(files(work / "again"), files(EXAMPLES))

    def test_the_shipped_catalogues_hash_to_their_content(self):
        from planslib.canon import sha256
        for path in sorted(CATALOGUES.glob("*.json")):
            found = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(found["content_sha256"], sha256({k: v for k, v in found.items() if k != "content_sha256"}), path.name)

    def test_every_state_flag_gap_and_label_is_there(self):
        code, listed, _ = inproc(["list", "--as-of", AS_OF])
        states = {r["state"] for r in listed["data"]["items"] if r["kind"] == "item"}
        self.assertEqual(states, {"planned", "blocked", "done-stated", "dropped-stated", "superseded"})
        flags = {f for r in listed["data"]["items"] for f in r["flags"]}
        self.assertEqual(flags, {"overdue", "approved-stated"})
        code, found, _ = inproc(["plan", "--as-of", AS_OF, *SNAPS])
        data = found["data"]
        self.assertEqual(code, 0)
        scores = [r["score"] for r in data["ranked_items"] if r["state"] == "planned"]
        self.assertGreater(len(scores), len(set(scores)))     # equal scores: the tie is there
        self.assertIn("suggested", {r["label"] for r in data["ranked_items"]})
        self.assertIn("stated", {r["label"] for r in data["ranked_items"]})
        self.assertEqual(len(data["collection_plan"]), 2)
        self.assertTrue([r for r in data["ranked_items"] if r["state"] == "blocked" and r["waiting_on"]])
        for gap in ("item aligns to no objective", "objective OBJ-0004 has no planned work", "question ASQ-0003 has no collection item",
                    "collection item has no source", "item has no owner", "item has no due date",
                    "waits_for names missing item PLN-0099", "impact: 3 (default from criteria)",
                    "impact out of range, treated as missing"):
            self.assertTrue(any(gap in g for g in data["gaps"]), gap)
        self.assertEqual([d["word"] for d in data["decisions"]], ["approved-stated"])

    def test_the_chain_ranks_the_blocked_item_after_every_ready_one(self):
        _, found, _ = inproc(["plan", "--as-of", AS_OF])
        states = [r["state"] for r in found["data"]["ranked_items"]]
        self.assertEqual(states, sorted(states, key={"planned": 0, "blocked": 1, "done-stated": 2}.get))

    def test_an_example_holds_no_private_looking_text(self):
        import re
        text = "\n".join(p.read_text(encoding="utf-8") for p in EXAMPLES.rglob("*.json"))
        for pattern in ("/" + "home" + "/", r"\b\d{1,3}(?:\.\d{1,3}){3}\b", r"[\w.]+@[\w.]+\.\w+"):
            self.assertIsNone(re.search(pattern, text), pattern)


if __name__ == "__main__":
    unittest.main()
