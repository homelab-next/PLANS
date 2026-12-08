"""The private overlay: only plans/ of the private folder; roles refuse names, criteria are used only when asked for, snapshots
fill what the command line did not; an answer that used it is private. It adds caution only."""
import json
import unittest

from .records import item, put
from .snapshots import doc
from .support import inproc, tmp, write


def private(test, **files):
    base = tmp(test)
    for name, body in files.items():
        write(base, "plans/" + name.replace("__", "/"), body)
    return base


class Overlay(unittest.TestCase):
    def data(self):
        root = tmp(self)
        put(root, item(1, impact=1, urgency=5, effort=5))
        put(root, item(2, impact=5, urgency=1, effort=1))
        return root

    def test_roles_refuse_a_name_that_holds_no_role_and_never_admit_one_otherwise_refused(self):
        root = self.data()
        ctx = private(self, **{"roles.toml": '[roles]\n"Security Lead" = ["Alex Example"]\n'})
        argv = ["approve", "PLN-0001", "--date", "2026-02-01", "--data", root, "--context", ctx]
        code, found, _ = inproc([*argv, "--by", "Someone Else"])
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertFalse((root / "decisions").exists())
        code, found, _ = inproc([*argv, "--by", "alex example"])
        self.assertEqual((code, found["data"]["written"], found["private"]), (0, True, True))
        self.assertIn("still a claim written in a file", " ".join(found["notes"]))
        # with no roles file anyone may be named: the overlay only adds the refusal
        code, found, _ = inproc(["reject", "PLN-0002", "--by", "Anyone", "--reason", "No.", "--date", "2026-02-01", "--data", root])
        self.assertEqual(code, 0)

    def test_a_roles_file_that_cannot_be_read_allows_no_one_until_fixed(self):
        root = self.data()
        ctx = private(self, **{"roles.toml": "x = ["})
        code, found, _ = inproc(["approve", "PLN-0001", "--by", "A", "--date", "2026-02-01", "--data", root, "--context", ctx])
        self.assertEqual(code, 1)

    def test_private_criteria_are_used_only_when_asked_for(self):
        root = self.data()
        ctx = private(self, **{"criteria.toml": "w_impact = 0\nw_urgency = 10\nw_effort = 0\n"})
        code, found, _ = inproc(["plan", "--data", root, "--context", ctx])
        self.assertEqual((found["data"]["criteria_id"], [r["id"] for r in found["data"]["ranked_items"]]), ("default", ["PLN-0002", "PLN-0001"]))
        self.assertTrue(found["private"])
        code, found, _ = inproc(["plan", "--data", root, "--context", ctx, "--criteria", "private"])
        self.assertEqual((found["data"]["criteria_id"], [r["id"] for r in found["data"]["ranked_items"]]), ("private", ["PLN-0001", "PLN-0002"]))
        code, found, _ = inproc(["plan", "--data", root, "--criteria", "private"])
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-id"))

    def test_an_overlay_snapshot_fills_a_library_the_command_line_gave_none_for(self):
        root = tmp(self)
        put(root, item(1, aligns=["goals:OBJ-0001"]))
        ctx = private(self, **{"catalogues__goals.json": doc("goals", items=[("OBJ-0001", "11" * 32), ("OBJ-0002", "22" * 32)])})
        code, found, _ = inproc(["plan", "--data", root, "--context", ctx])
        self.assertIn("objective OBJ-0002 has no planned work", found["data"]["gaps"])
        other = write(tmp(self), "g.json", doc("goals", items=[("OBJ-0001", "11" * 32)]))
        code, found, _ = inproc(["plan", "--data", root, "--context", ctx, "--catalogue", other])
        self.assertNotIn("objective OBJ-0002 has no planned work", found["data"]["gaps"])      # the command line wins

    def test_what_is_wrong_in_the_overlay_is_a_note_and_no_path_is_shown(self):
        root = self.data()
        ctx = private(self, **{"catalogues__goals.json": "nonsense", "catalogues__other.txt": "x"})
        code, found, _ = inproc(["plan", "--data", root, "--context", ctx])
        self.assertEqual(code, 3)
        self.assertTrue(any("catalogues/goals.json" in n for n in found["notes"]))
        self.assertNotIn(str(ctx), json.dumps(found))
        code, found, _ = inproc(["plan", "--data", root, "--context", "/nonexistent-plans-private"])
        self.assertEqual(code, 3)
        self.assertTrue(found["private"])

    def test_an_answer_that_read_no_overlay_and_no_data_folder_of_its_own_is_not_private(self):
        code, found, _ = inproc(["template", "item"])
        self.assertFalse(found["private"])


if __name__ == "__main__":
    unittest.main()
