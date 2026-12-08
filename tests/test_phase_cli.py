"""`plans phase` as a command: replay, input order, the file it writes, exit codes, hostile inputs, and the read-only MCP tool."""
import json
import unittest

from planslib import mcp
from planslib.spine import phasedoc

from . import phasekit as k
from .support import run, tmp, write
from .test_mcp import call


class Command(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)
        self.g = k.goals_doc(self.d, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "path:account"], "measure": k.measure()}])
        self.cat = k.catalogue(self.d, "hunt", {"T1": "H"})
        self.lim = k.limits(self.d)

    def phase(self, *args):
        return k.run([*args, "--case", k.CASE, "--made-at", k.T1])

    def test_the_same_inputs_case_time_and_arguments_give_the_same_bytes_in_any_order(self):
        a = self.phase(self.g, self.cat, self.lim, "--have", "address")[2]
        b = self.phase(self.lim, self.cat, self.g, "--have", "address")[2]
        c = self.phase(self.cat, self.g, self.g, self.lim, "--have", "address")[2]        # the same input twice is one input
        self.assertEqual(a, b)
        self.assertEqual(a, c)
        self.assertNotEqual(a, self.phase(self.g, self.cat, self.lim)[2])                 # an argument that changes what it says is recorded

    def test_the_text_is_rendered_from_the_data_and_the_data_hash_checks(self):
        _, data, text, _ = self.phase(self.g, self.cat)
        self.assertEqual(phasedoc.render(data), text)
        self.assertEqual(data["sha256"], phasedoc.data_hash(data))
        self.assertEqual(data["text_sha256"], phasedoc.text_hash(phasedoc.text_above(text)))

    def test_out_writes_the_named_file_prints_its_name_and_never_writes_over_one(self):
        out = tmp(self)
        code, _, text, _ = self.phase(self.g, "--out", out)
        self.assertEqual((code, text), (0, "PLANS_20261214T090000Z.md\n"))
        self.assertTrue((out / "PLANS_20261214T090000Z.md").is_file())
        before = (out / "PLANS_20261214T090000Z.md").read_bytes()
        code, _, text, err = self.phase(self.g, self.cat, "--out", out)
        self.assertEqual((code, text), (1, ""))
        self.assertEqual((out / "PLANS_20261214T090000Z.md").read_bytes(), before)
        self.assertNotIn(str(out), err)

    def test_out_needs_made_at_and_a_real_time_and_a_folder_that_exists(self):
        out = tmp(self)
        self.assertEqual(k.run([self.g, "--out", out])[0], 2)
        for bad in ("2026-12-14", "2026-13-01T00:00:00Z", "now", "2026-12-14T09:00:00"):
            self.assertEqual(k.run([self.g, "--made-at", bad])[0], 2, bad)
        self.assertEqual(self.phase(self.g, "--out", out / "missing")[0], 2)
        self.assertEqual(self.phase(out / "missing.md")[0], 2)

    def test_json_prints_only_the_data_block_as_one_line_also_with_out(self):
        out = tmp(self)
        code, _, text, _ = self.phase(self.g, "--json")
        data = json.loads(text)
        self.assertEqual(text.count("\n"), 1)
        self.assertEqual(data["library"], "plans")
        code, _, text2, _ = self.phase(self.g, "--json", "--out", out)
        self.assertEqual(text2, text)
        self.assertEqual(len(list(out.iterdir())), 1)

    def test_a_gap_is_not_a_fault_but_an_unusable_input_is_exit_3(self):
        self.assertEqual(self.phase(self.g)[0], 0)
        bad = write(self.d, "bad.json", {"schema": "no-such/1"})
        code, data, *_ = self.phase(self.g, bad)
        self.assertEqual(code, 3)
        self.assertEqual([u["fault"] for u in data["unused"] if u["name"] == "bad.json"], [True])
        self.assertNotIn("no-such", json.dumps(data))             # a reason never quotes an input
        code, data, *_ = self.phase(self.g, write(self.d, "junk.bin", b"\xff\xfe\x00\x01"))
        self.assertEqual(code, 3)

    def test_a_document_whose_text_was_edited_by_hand_is_used_and_a_fault_and_one_whose_data_was_is_unusable(self):
        _, data, text, _ = self.phase(self.g, self.cat)
        text_edit = write(self.d, "PLANS_20261213T090000Z.md", text.replace("# ", "# Edited ", 1))
        code, second, *_ = k.run([self.g, self.cat, text_edit, "--made-at", k.T2])
        self.assertEqual(code, 3)
        self.assertEqual(second["revised_from"]["sha256"], data["sha256"])
        data_edit = write(self.d, "PLANS_20261213T090000Z.md", text.replace('"headline":"', '"headline":"x', 1))
        code, third, *_ = k.run([self.g, self.cat, data_edit, "--made-at", k.T2])
        self.assertEqual((code, third["revised_from"]), (3, None))

    def test_the_document_holds_no_path_machine_or_clock_but_made_at(self):
        import getpass
        import os
        _, data, text, err = self.phase(self.g, self.cat, "--have", "address")
        for secret in (str(self.d), os.path.expanduser("~"), os.uname().nodename, getpass.getuser()):
            if len(secret) >= 4 and secret not in ("/", "/tmp"):
                self.assertNotIn(secret, text + err)
        import re
        self.assertEqual(set(re.findall(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", text)), {k.T1})

    def test_outcome_and_issue_forms_through_the_vendored_records(self):
        code, out, _ = run(["issue", "new", "--library", "plans", "--item", "STEP-0003", "--sha256", "b" * 64, "--phase", "plans"])
        self.assertEqual(code, 0)
        self.assertIn("STEP-0003", out)


class Mcp(unittest.TestCase):
    def setUp(self):
        self.server = mcp.Server()

    def test_plans_phase_is_listed_read_only_and_takes_no_command(self):
        tools = {t["name"]: t for t in mcp.TOOL_LIST}
        tool = tools["plans_phase"]
        self.assertTrue(tool["annotations"]["readOnlyHint"])
        self.assertEqual(sorted(tool["inputSchema"]["properties"]), ["case", "criteria", "documents", "have", "made_at"])
        self.assertNotIn("ask", tool["inputSchema"]["properties"])

    def test_documents_as_objects_in_the_data_out(self):
        goals = phasedoc.parse((k.INPUTS / "goals" / "GOALS_20261212T090000Z.md").read_text())[0]
        cat = json.loads((k.INPUTS / "catalogues" / "hunt.json").read_text())
        result = call(self.server, "plans_phase", {"documents": [goals, cat], "case": "C-MCP", "made_at": k.T1})
        data = result["structuredContent"]
        self.assertEqual((result["isError"], data["library"], data["case"]), (False, "plans", "C-MCP"))
        self.assertEqual(data["sha256"], phasedoc.data_hash(data))
        self.assertTrue([i for i in data["items"] if i["kind"] == "step"])
        same = k.run([k.INPUTS / "goals" / "GOALS_20261212T090000Z.md", k.INPUTS / "catalogues" / "hunt.json", "--case", "C-MCP", "--made-at", k.T1, "--json"])[2]
        self.assertEqual(json.loads(same)["items"], data["items"])

    def test_ask_is_not_reachable_from_the_mcp_server_and_a_document_that_names_a_command_runs_nothing(self):
        marker = tmp(self) / "ran"
        result = call(self.server, "plans_phase", {"documents": [], "ask": f"path=touch {marker}"})
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"]["error"]["code"], "unknown-argument")
        goals = phasedoc.parse((k.INPUTS / "goals" / "GOALS_20261212T090000Z.md").read_text())[0]
        evil = {"schema": "library-answer/1", "ok": True, "library": "path", "command": f"touch {marker}", "data": {"explore": {"starts": [{"type": "address"}]}}}
        result = call(self.server, "plans_phase", {"documents": [goals, evil], "have": ["address"]})
        self.assertFalse(marker.exists())
        self.assertFalse(result["isError"])

    def test_bad_arguments_are_errors_never_a_traceback(self):
        for args in ({"documents": "x"}, {"documents": [1]}, {"made_at": "now"}, {"have": "x"}, {"documents": [{}] * 101}):
            result = call(self.server, "plans_phase", args)
            self.assertTrue(result["isError"], args)


if __name__ == "__main__":
    unittest.main()
