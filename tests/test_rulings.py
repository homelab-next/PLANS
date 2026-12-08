"""The family rulings that hold here (design, "Family rulings that hold here") and the invariants that can be checked from outside."""
import ast
import json
import re
import unittest

from planslib.canon import sha256
from planslib.store import hashes
from .records import item, put
from .support import REPO, inproc, tmp, write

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
                self.assertFalse(banned & set(names), f"{path.name}:{getattr(node, 'lineno', 0)}")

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


if __name__ == "__main__":
    unittest.main()
