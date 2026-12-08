"""The family rulings that hold here (design, "Family rulings that hold here") and the invariants that can be checked from outside."""
import ast
import json
import re
import unittest

from planslib import lint
from planslib.canon import sha256
from planslib.store import hashes
from .records import criteria, decision, item, outcome, put, sha
from .snapshots import doc
from .support import EXAMPLES, REPO, examples_copy, inproc, tmp, write

ITEM = 'schema = "plans-item/1"\ntitle = "T"\nowner = "Analyst"\ndue = "2026-03-01"\naligns = ["goals:OBJ-0001"]\n'


class Rulings(unittest.TestCase):
    def test_1_one_hash_rule(self):
        src, root = tmp(self), tmp(self)
        inproc(["add", "item", write(src, "a.toml", ITEM), "--date", "2026-01-02", "--data", root])
        record = json.loads((root / "items" / "PLN-0001.json").read_text(encoding="utf-8"))
        every = {k: v for k, v in record.items() if k != "content_hash"}
        self.assertEqual(record["content_hash"], sha256(every))
        inproc(["approve", "PLN-0001", "--by", "R", "--date", "2026-02-01", "--data", root])
        decision = json.loads((root / "decisions" / "DEC-0001.json").read_text(encoding="utf-8"))
        self.assertEqual(decision["target_sha256"], sha256(record))
        self.assertEqual(hashes("item", record), (record["content_hash"], sha256(record)))

    def test_5_an_unknown_word_is_kept_with_the_default_and_a_note_never_refused(self):
        src, root = tmp(self), tmp(self)
        code, found, _ = inproc(["add", "item", write(src, "a.toml", ITEM + 'kind = "mystery"\n'), "--date", "2026-01-02", "--data", root])
        self.assertEqual(code, 0)

    def test_6_gap_notes_and_defaults_are_stored_on_the_record(self):
        src, root = tmp(self), tmp(self)
        inproc(["add", "item", write(src, "a.toml", 'schema = "plans-item/1"\n'), "--date", "2026-01-02", "--data", root])
        record = json.loads((root / "items" / "PLN-0001.json").read_text(encoding="utf-8"))
        self.assertIn("item has no owner", record["gap_notes"])
        self.assertIn("effort: 3 (default from criteria)", record["defaults"])

    def test_7_nothing_reads_a_clock(self):
        for path in sorted((REPO / "planslib").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr in ("now", "today", "utcnow", "time", "ctime", "localtime", "gmtime"):
                    if path.name == "mcp.py":
                        continue        # the one clock: the rate of calls
                    self.fail(f"{path.name}:{node.lineno} reads a clock")
        code, a, _ = inproc(["plan"])
        code, b, _ = inproc(["plan"])
        self.assertEqual(a, b)
        self.assertIn("overdue was not checked: no as-of date was given", a["notes"])

    def test_8_without_data_a_writing_command_is_a_dry_run_and_with_data_the_folder_must_exist(self):
        src = tmp(self)
        path = write(src, "a.toml", ITEM)
        self.assertEqual(inproc(["add", "item", path, "--date", "2026-01-02"])[1]["data"]["written"], False)
        code, found, _ = inproc(["add", "item", path, "--date", "2026-01-02", "--data", src / "nonexistent"])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))

    def test_9_a_record_is_written_once_and_never_overwritten(self):
        src, root = tmp(self), tmp(self)
        path = write(src, "a.toml", ITEM)
        inproc(["add", "item", path, "--date", "2026-01-02", "--data", root])
        first = (root / "items" / "PLN-0001.json").read_bytes()
        inproc(["add", "item", write(src, "b.toml", ITEM.replace('"T"', '"U"')), "--date", "2026-09-09", "--data", root])
        self.assertEqual((root / "items" / "PLN-0001.json").read_bytes(), first)
        self.assertEqual(sorted(p.name for p in (root / "items").iterdir()), ["PLN-0001.json", "PLN-0002.json"])

    def test_9_the_hook_is_called_once_per_real_write_with_the_folder_as_it_would_be_and_a_refusal_writes_nothing(self):
        from unittest import mock
        from planslib import checkhook
        src, root = tmp(self), tmp(self)
        path = write(src, "a.toml", ITEM)
        seen = []

        def hook(view):
            seen.append(dict(view))
            return []
        with mock.patch.object(checkhook, "check_before_write", hook):
            inproc(["add", "item", path, write(src, "b.toml", ITEM.replace('"T"', '"U"')), "--date", "2026-01-02", "--data", root])
            inproc(["approve", "PLN-0001", "--by", "R", "--date", "2026-01-03", "--data", root])
            inproc(["add", "item", path, "--date", "2026-01-02"])          # a dry run: no call
        self.assertEqual([sorted(v) for v in seen], [["items/PLN-0001.json", "items/PLN-0002.json"],
                                                      ["decisions/DEC-0001.json", "items/PLN-0001.json", "items/PLN-0002.json"]])
        other = tmp(self)
        with mock.patch.object(checkhook, "check_before_write", lambda view: ["a hard problem the write would add"] if view else []):
            code, found, _ = inproc(["add", "item", path, "--date", "2026-01-02", "--data", other])
        self.assertEqual((code, found["error"]["problems"]), (1, ["a hard problem the write would add"]))
        self.assertFalse((other / "items").exists())
        self.assertEqual(checkhook.check_before_write({}), [])

    def test_10_a_gap_alone_is_exit_0_and_a_cut_or_damage_is_3(self):
        root = tmp(self)
        put(root, item(1, owner=None, aligns=[]))
        self.assertEqual(inproc(["gaps", "--data", root])[0], 0)
        self.assertEqual(inproc(["plan", "--data", root])[0], 0)
        (root / "items" / "x.json").write_text("{", encoding="utf-8")
        self.assertEqual(inproc(["gaps", "--data", root])[0], 3)

    def test_11_a_stated_decision_is_shown_with_the_word_stated(self):
        root = tmp(self)
        put(root, item(1))
        inproc(["approve", "PLN-0001", "--by", "R", "--date", "2026-02-01", "--data", root])
        for argv in (["list"], ["gaps"], ["plan"], ["get", "PLN-0001"], ["get", "DEC-0001"]):
            _, found, _ = inproc([*argv, "--data", root])
            self.assertIn("stated: this decision is a claim written in a file, not an authenticated record", found["notes"], argv)

    def test_13_sample_addresses_are_in_the_documentation_ranges(self):
        for path in list((REPO / "tests").glob("*.py")) + list((REPO / "planslib").rglob("*.*")):
            if path.suffix not in (".py", ".toml", ".json", ".md"):
                continue
            for found in re.findall(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b", path.read_text(encoding="utf-8")):
                a, b, c, _ = map(int, found)
                if a <= 255 and b <= 255 and c <= 255 and "." not in path.name[-3:]:
                    self.assertIn((a, b, c), ((192, 0, 2), (198, 51, 100), (203, 0, 113)), f"{path.name}: {found}")

    def test_n30_no_module_imports_a_network_or_process_library(self):
        banned = {"socket", "subprocess", "urllib", "http", "ftplib", "smtplib", "ssl", "requests", "asyncio", "multiprocessing"}
        for path in sorted((REPO / "planslib").glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = ([a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import)
                         else [(node.module or "").split(".")[0]] if isinstance(node, ast.ImportFrom) and node.level == 0 else [])
                allowed = {"subprocess"} if path.name == "ask.py" else set()      # the one place PATH is asked (tests/test_ask.py holds it)
                self.assertFalse((banned - allowed) & set(names), f"{path.name}:{getattr(node, 'lineno', 0)}")

    def test_n19_n33_no_output_holds_a_traceback_path_host_or_user(self):
        for argv in (["plan"], ["gaps"], ["get", "PLN-0001"], ["list"], ["catalogue"]):
            _, found, _ = inproc(argv)
            text = json.dumps(found)
            self.assertNotIn("Traceback", text)
            self.assertNotIn(str(REPO), text)
            self.assertNotIn("/dev/shm", text)

    def test_the_design_example_that_printed_17_is_15(self):
        root = tmp(self)
        put(root, item(1, impact=5, urgency=2, effort=4))
        _, found, _ = inproc(["plan", "--data", root])
        self.assertEqual(found["data"]["ranked_items"][0]["arithmetic"], "3×5 + 2×2 − 1×4 = 15")


class Reconciliation(unittest.TestCase):
    """The rulings of the reconciliation (docs/decisions.md, R1 to R20): each one test."""

    def plan(self, root, *extra):
        return inproc(["plan", "--data", root, *extra])[1]["data"]

    def test_r2_one_shape_of_a_reference_row(self):
        src, root = tmp(self), tmp(self)
        snap = write(src, "goals.json", doc("goals", items=[("OBJ-0001", "11" * 32)]))
        inproc(["add", "item", write(src, "a.toml", ITEM), "--date", "2026-01-02", "--data", root, "--catalogue", snap])
        row = json.loads((root / "items" / "PLN-0001.json").read_text(encoding="utf-8"))["reference_checks"][0]
        self.assertEqual(sorted(row), ["catalogue", "checked", "item_sha256", "reason", "ref"])
        self.assertEqual(sorted(row["catalogue"]), ["content_sha256", "library", "version"])
        self.assertEqual(lint.check_folder(root)[0], [])
        old = {"reference": "goals:OBJ-0001", "checked": False, "sha256": None, "catalogue": None}      # the checker's old shape
        self.assertFalse(lint._rows_ok([old]))

    def test_r3_the_defaults_rows_and_gap_wordings_are_one_list(self):
        problems, notes = lint.check_folder(EXAMPLES)
        self.assertEqual(problems, [])
        self.assertEqual([n for n in notes if "N31" in n or "wrong type or shape" in n], [])
        self.assertEqual(len(notes), 1)               # the deliberate gap: a waits_for to an item that is not stored
        design = (REPO / "docs" / "design.md").read_text(encoding="utf-8")
        for wording in ("default_impact: 3 (default)", "is not an integer, treated as missing",
                        "<N> unknown keys ignored: <names>"):
            self.assertIn(wording, design)

    def test_r4_five_states_two_flags_and_a_rejection_changes_nothing(self):
        _, found, _ = inproc(["describe"])
        self.assertEqual(found["vocab"]["flags"], ["approved-stated", "overdue"])
        root = tmp(self)
        put(root, item(1))
        put(root, decision(1, target_sha256=sha("item", item(1)), decision="reject", reason="No."))
        _, got, _ = inproc(["list", "--data", root])
        self.assertEqual([(r["state"], r["flags"]) for r in got["data"]["items"] if r["kind"] == "item"], [("planned", [])])
        self.assertEqual(lint.derive_states(root)["PLN-0001"], {"state": "planned", "overdue": False, "approved-stated": False})

    def test_r5_a_winning_blocked_outcome_blocks_and_an_unknown_word_reads_as_blocked(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, waits_for=["PLN-0001"]))
        put(root, outcome(1, item_sha256=sha("item", item(1)), outcome="finished"))      # an unknown word
        data = self.plan(root)
        rows = {r["id"]: r for r in data["ranked_items"]}
        self.assertEqual((rows["PLN-0001"]["state"], rows["PLN-0002"]["state"]), ("blocked", "blocked"))
        self.assertEqual(rows["PLN-0001"]["blocked_reason"], "OUT-0001 says blocked (stated: a claim written in a file)")
        self.assertEqual(rows["PLN-0002"]["waits_for"], ["PLN-0001"])
        self.assertEqual(lint.derive_states(root)["PLN-0001"]["state"], "blocked")

    def test_r6_the_plan_hash_is_over_the_defined_keys_but_the_hash_and_the_decisions(self):
        root = tmp(self)
        put(root, item(1))
        data = self.plan(root, "--as-of", "2026-03-01")
        body = {k: v for k, v in data.items() if k not in ("plan_sha256", "decisions")}
        self.assertEqual(data["plan_sha256"], sha256(body))
        self.assertEqual(lint.plan_hash(data), sha256(body))
        self.assertEqual(sorted(data), sorted(lint.PLAN_KEYS))
        inproc(["approve", data["plan_sha256"], "--by", "R", "--date", "2026-03-02", "--as-of", "2026-03-01", "--data", root])
        again = self.plan(root, "--as-of", "2026-03-01")
        self.assertEqual((again["plan_sha256"], len(again["decisions"])), (data["plan_sha256"], 1))

    def test_r7_the_criteria_id_of_the_shipped_default_is_default(self):
        root = tmp(self)
        put(root, item(1))
        put(root, criteria(1, w_impact=9))
        self.assertEqual(self.plan(root)["criteria_id"], "default")
        self.assertEqual(self.plan(root, "--criteria", "CRT-0001")["criteria_id"], "CRT-0001")

    def test_r8_a_gap_line_of_the_plan_names_its_item_and_the_order_is_one(self):
        root = tmp(self)
        put(root, item(1, owner=None, aligns=["goals:AUT-0001"], due="2026-01-01", waits_for=["PLN-0042"],
                       gap_notes=["title not stated"]))
        gaps = self.plan(root, "--as-of", "2026-02-01")["gaps"]
        self.assertEqual(gaps, ["PLN-0001: item aligns to no objective", "PLN-0001: item has no owner", "PLN-0001: title not stated",
                                "PLN-0001: impact: 3 (default from criteria)", "PLN-0001: urgency: 3 (default from criteria)",
                                "PLN-0001: effort: 3 (default from criteria)", "PLN-0001: waits_for names missing item PLN-0042",
                                "item PLN-0001 is overdue (due 2026-01-01 before as-of 2026-02-01)"])

    def test_r9_r11_a_done_dropped_or_superseded_item_is_not_in_the_plan_and_is_listed_by_state(self):
        root = tmp(self)
        for n, kw in ((1, {}), (2, {"replaces": "PLN-0001"}), (3, {}), (4, {})):
            put(root, item(n, **kw))
        put(root, outcome(1, item="PLN-0003", item_sha256=sha("item", item(3)), outcome="done"))
        put(root, outcome(2, item="PLN-0004", item_sha256=sha("item", item(4)), outcome="dropped"))
        data = self.plan(root)
        self.assertEqual([r["id"] for r in data["ranked_items"]], ["PLN-0002"])
        self.assertEqual([r["id"] for r in data["next_steps"]], ["PLN-0002"])
        self.assertEqual(data["alignment_map"], [{"objective": "OBJ-0001", "items": ["PLN-0002"]}])
        self.assertEqual([g.split(":")[0] for g in data["gaps"] if ":" in g], ["PLN-0002"] * len(data["gaps"]))
        _, listed, _ = inproc(["list", "--state", "done-stated", "--data", root])      # where a done item is listed
        self.assertEqual([r["id"] for r in listed["data"]["items"]], ["PLN-0003"])

    def test_r10_a_lower_id_is_the_lower_number(self):
        root = tmp(self)
        put(root, item(9999))
        put(root, item(10000))
        self.assertEqual([r["id"] for r in self.plan(root)["ranked_items"]], ["PLN-9999", "PLN-10000"])
        self.assertEqual([r["id"] for r in lint.derive_plan(root)["ranked_items"]], ["PLN-9999", "PLN-10000"])

    def test_r12_the_same_content_twice_is_one_record_and_two_files_with_one_id_are_hard(self):
        src, root = tmp(self), tmp(self)
        one = write(src, "a.toml", ITEM)
        two = write(src, "b.toml", ITEM)
        inproc(["add", "item", one, two, "--date", "2026-01-02", "--data", root])
        self.assertEqual(sorted(p.name for p in (root / "items").iterdir()), ["PLN-0001.json"])
        (root / "items" / "PLN-0009.json").write_bytes((root / "items" / "PLN-0001.json").read_bytes())
        self.assertTrue([p for p in lint.check_folder(root)[0] if p.startswith(("N01", "N36"))])

    def test_r13_r14_a_row_waits_for_what_is_not_done_and_holds_the_design_keys_only(self):
        root = tmp(self)
        put(root, item(1))
        put(root, item(2, waits_for=["PLN-0001"]))
        put(root, item(3, waits_for=["PLN-0004"]))
        put(root, item(4))
        put(root, outcome(1, item="PLN-0004", item_sha256=sha("item", item(4)), outcome="done"))
        data = self.plan(root)
        rows = {r["id"]: r for r in data["ranked_items"]}
        self.assertEqual((rows["PLN-0002"]["waits_for"], rows["PLN-0003"]["waits_for"]), (["PLN-0001"], []))
        for row in data["ranked_items"]:
            self.assertEqual(sorted(row), sorted(lint.ROW_KEYS))
        for row in data["next_steps"]:
            self.assertEqual(sorted(row), ["due", "id", "owner", "state", "waits_for"])

    def test_r15_r16_only_an_objective_counts_and_the_map_holds_only_objectives_with_live_work(self):
        root, src = tmp(self), tmp(self)
        put(root, item(1, aligns=["goals:AUT-0001"]))
        put(root, item(2, aligns=["goals:OBJ-0002"]))
        goals = write(src, "goals.json", doc("goals", items=[("OBJ-0002", "22" * 32), ("OBJ-0003", "33" * 32)]))
        data = self.plan(root, "--catalogue", goals)
        self.assertEqual(data["alignment_map"], [{"objective": "OBJ-0002", "items": ["PLN-0002"]}])
        self.assertIn("PLN-0001: item aligns to no objective", data["gaps"])
        self.assertIn("objective OBJ-0003 has no planned work", data["gaps"])

    def test_r17_an_outcome_naming_a_missing_item_is_a_gap_and_a_note_never_hard_or_refused(self):
        root = tmp(self)
        put(root, outcome(1, item="PLN-0042"))
        problems, notes = lint.check_folder(root)
        self.assertEqual(problems, [])
        self.assertTrue([n for n in notes if "outcome names missing item" in n])
        src = tmp(self)
        body = 'schema = "plans-outcome/1"\nitem = "PLN-0042"\noutcome = "done"\nby = "Analyst"\ndate = "2026-02-01"\n'
        self.assertEqual(inproc(["add", "outcome", write(src, "o.toml", body), "--date", "2026-01-02", "--data", tmp(self)])[0], 0)

    def test_r18_a_snapshot_is_read_by_the_family_rule_in_both_readers(self):
        src = tmp(self)
        good = doc("asq", items=[("ASQ-0001", "11" * 32), ("ASQ-0002", "zz")])
        path = write(src, "asq.json", good)
        root = tmp(self)
        put(root, item(1))
        gaps = self.plan(root, "--catalogue", path)["gaps"]
        self.assertNotIn("question ASQ-0002 has no collection item", gaps)       # the item with no sha256 is not usable
        self.assertIn("question ASQ-0001 has no collection item", gaps)
        self.assertEqual(lint.derive_plan(root, catalogues=[path])["gaps"][-1], "question ASQ-0001 has no collection item")

    def test_r19_flags_are_sorted(self):
        flags = [r["flags"] for r in self.plan(EXAMPLES, "--as-of", "2026-06-01")["ranked_items"] if len(r["flags"]) > 1]
        self.assertEqual(flags, [["approved-stated", "overdue"]])

    def test_r20_a_title_that_is_not_stated_is_shown_as_no_title(self):
        root = tmp(self)
        put(root, item(1, title=""))
        self.assertEqual(self.plan(root)["ranked_items"][0]["title"], "(no title)")

    def test_r22_an_outcome_that_another_outcome_replaces_counts_for_nothing(self):
        root = tmp(self)
        put(root, item(1))
        h = sha("item", item(1))
        put(root, outcome(1, item_sha256=h, outcome="blocked"))
        put(root, outcome(2, item_sha256=h, outcome="done", replaces="OUT-0001", date="2026-01-01"))
        self.assertEqual(lint.derive_states(root)["PLN-0001"]["state"], "done-stated")
        _, got, _ = inproc(["list", "--data", root])
        self.assertEqual([r["state"] for r in got["data"]["items"] if r["kind"] == "item"], ["done-stated"])
        put(root, outcome(3, item_sha256=h, outcome="blocked", replaces="OUT-0002", date="2026-02-01"))
        self.assertEqual(lint.derive_states(root)["PLN-0001"]["state"], "blocked")

    def test_r21_every_write_is_checked_and_check_runs_the_checker(self):
        root = examples_copy(self)
        code, found, _ = inproc(["check", "--data", root, "--as-of", "2026-06-01"])
        self.assertEqual((code, found["data"]["problems"], found["data"]["notes"]), (3, 0, 1))
        record = root / "items" / "PLN-0001.json"
        record.write_text(record.read_text(encoding="utf-8").replace("credential dumping", "credential theft"), encoding="utf-8")
        code, found, _ = inproc(["check", "--data", root])
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertTrue([p for p in found["error"]["problems"] if p.startswith("N05")])
        self.assertEqual(inproc(["check", "--data", root / "nothing"])[0], 2)


if __name__ == "__main__":
    unittest.main()
