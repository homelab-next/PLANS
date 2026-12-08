"""The read commands over the shipped examples: get, list, gaps, catalogue, template, describe; the exits and the shapes."""
import json
import unittest

from .support import inproc, run, run_json, tmp


class Read(unittest.TestCase):
    def test_get_an_item_and_its_sections(self):
        code, found, _ = inproc(["get", "PLN-0004", "--as-of", "2026-06-01"])
        self.assertEqual(code, 0)
        data = found["data"]
        self.assertEqual((data["state"], data["flags"]), ("blocked", ["overdue"]))
        self.assertEqual(data["sections"], ["summary", "ranking", "links", "gaps"])
        self.assertEqual(found["trust"]["status"], "drafted")
        code, found, _ = inproc(["get", "PLN-0004", "--section", "ranking"])
        self.assertIn("3×5 + 2×4 − 1×3 = 20", found["data"]["text"])
        code, found, _ = inproc(["get", "PLN-0004", "--section", "nonsense"])
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-section"))

    def test_an_unknown_id_names_the_nearest(self):
        code, found, _ = inproc(["get", "PLN-0099"])
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-id"))
        self.assertTrue(found["error"]["nearest"])

    def test_the_four_kinds_can_be_got(self):
        for ident in ("PLN-0001", "CRT-0002", "OUT-0003", "DEC-0004"):
            code, found, _ = inproc(["get", ident])
            self.assertEqual((code, found["ok"]), (0, True), ident)

    def test_a_blocked_outcome_makes_the_item_blocked_and_says_so(self):
        _, found, _ = inproc(["get", "PLN-0002"])
        self.assertEqual(found["data"]["state"], "blocked")
        self.assertIn("OUT-0003 says blocked (stated: a claim written in a file)", found["data"]["text"])
        self.assertIn("stated: this outcome is a claim written in a file, not an authenticated record", found["notes"])

    def test_list_filters(self):
        _, found, _ = inproc(["list", "--state", "blocked"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["PLN-0002", "PLN-0004", "PLN-0005", "PLN-0013"])
        _, found, _ = inproc(["list", "--kind", "collection"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["PLN-0006", "PLN-0007"])
        _, found, _ = inproc(["list", "--kind", "outcome", "--limit", "2"])
        self.assertEqual((len(found["data"]["items"]), found["data"]["more"], found["cut"]), (2, 1, True))
        _, found, _ = inproc(["list", "--query", "dashboard"])
        self.assertEqual({r["id"] for r in found["data"]["items"]}, {"PLN-0004", "PLN-0011", "PLN-0012"})
        self.assertEqual(inproc(["list", "--state", "nope"])[0], 2)
        self.assertEqual(inproc(["list", "--limit", "0"])[0], 2)

    def test_gaps_never_changes_the_exit_code(self):
        code, found, _ = inproc(["gaps", "--as-of", "2026-06-01"])
        self.assertEqual(code, 0)
        self.assertGreater(found["data"]["gaps"], 5)

    def test_a_bad_as_of_is_exit_2(self):
        self.assertEqual(inproc(["gaps", "--as-of", "June"])[0], 2)

    def test_templates_read_no_folder_and_unknown_kind_is_exit_2(self):
        for kind in ("item", "criteria", "outcome"):
            code, found, _ = inproc(["template", kind])
            self.assertEqual(code, 0)
            self.assertIn(f"plans-{kind}/1", found["data"]["text"])
        self.assertEqual(inproc(["template", "decision"])[0], 2)

    def test_a_template_filled_in_is_accepted(self):
        for kind in ("item", "criteria", "outcome"):
            _, found, _ = inproc(["template", kind])
            src, root = tmp(self), tmp(self)
            path = src / "t.toml"
            path.write_text(found["data"]["text"], encoding="utf-8")
            code, added, _ = inproc(["add", kind, path, "--date", "2026-01-02", "--data", root])
            self.assertIn(code, (0, 3), added)
            self.assertEqual(added["data"]["stored"], 1)

    def test_the_catalogue_lists_every_record_and_recomputes(self):
        from planslib.canon import sha256
        code, out, _ = run(["catalogue", "--json"])
        found = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(found["content_sha256"], sha256({k: v for k, v in found.items() if k not in ("content_sha256", "taken")}))
        self.assertEqual(len(found["items"]), 22)

    def test_describe_lists_every_command_and_tool_and_reads_no_folder(self):
        code, found, _ = run_json(["describe"], env={"HOME": "/nonexistent"})
        self.assertEqual(code, 0)
        self.assertEqual({c["name"] for c in found["commands"]},
                         {"describe", "catalogue", "get", "list", "gaps", "plan", "template", "scenarios", "add", "approve", "reject", "check", "phase"})
        self.assertEqual({t["name"] for t in found["tools"]},
                         {"plans_describe", "plans_get", "plans_list", "plans_find", "plans_gaps", "plans_plan", "plans_phase"})

    def test_a_bad_command_line_and_a_missing_data_folder(self):
        code, out, err = run(["frobnicate", "--json"])
        self.assertEqual((code, json.loads(out)["error"]["code"]), (2, "unknown-argument"))
        code, found, _ = inproc(["list", "--data", "/nonexistent-plans-folder"])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))

    def test_a_damaged_folder_is_served_with_exit_3_and_never_a_traceback(self):
        root = tmp(self)
        (root / "items").mkdir()
        (root / "items" / "PLN-0001.json").write_text("{", encoding="utf-8")
        code, out, err = run(["plan", "--data", root, "--json"])
        self.assertEqual(code, 3)
        self.assertNotIn("Traceback", out + err)
        self.assertTrue(any("left out" in n for n in json.loads(out)["notes"]))

    def test_the_text_form_of_the_plan_prints_the_arithmetic(self):
        code, out, _ = run(["plan", "--as-of", "2026-06-01"])
        self.assertEqual(code, 0)
        self.assertIn("3×4 + 2×5 − 1×2 = 20", out)
        self.assertIn("ranked items:", out)
        code, out, _ = run(["plan", "--document"])
        self.assertEqual(json.loads(out)["schema"], "plans-plan/1")


if __name__ == "__main__":
    unittest.main()
