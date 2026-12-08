"""Asking PATH: the one place a process is started, and what it may be given (contract 17.10)."""
import ast
import json
import shlex
import sys
import unittest

from planslib import ask

from .support import REPO, tmp, write

ANSWER = {"ok": True, "explore": {"starts": [{"type": "address", "values": []}], "goals": [], "routes": [], "complete": True}}
FAKE = """
import json, sys
mode = {mode!r}
open({log!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
if mode == "ok":
    print(json.dumps({answer!r}))
elif mode == "float":
    print('{{"ok": true, "explore": {{"weight": 0.01, "routes": []}}}}')
elif mode == "fail":
    sys.stderr.write("SECRET-TEXT-OF-THE-COMMAND")
    print("SECRET-TEXT-OF-THE-COMMAND")
    sys.exit(4)
elif mode == "slow":
    import time
    time.sleep(30)
elif mode == "big":
    sys.stdout.write("x" * 3000000)
elif mode == "junk":
    print("not json SECRET-TEXT-OF-THE-COMMAND")
elif mode == "twice":
    print('{{"ok": true, "ok": true, "explore": {{}}}}')
elif mode == "refused":
    print('{{"ok": false, "reasons": ["SECRET-TEXT-OF-THE-COMMAND"]}}')
"""


class Ask(unittest.TestCase):
    def fake(self, mode):
        folder = tmp(self)
        log = folder / "argv.log"
        script = write(folder, "path.py", FAKE.format(mode=mode, log=str(log), answer=ANSWER))
        return f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}", log

    def test_the_arguments_are_only_routes_starts_and_a_goal_of_plain_type_tokens(self):
        self.assertEqual(ask.arguments(["address", "host"], "account"), ["routes", "--start", "address", "--start", "host", "--goal", "account"])
        for bad in ("", "A", "a b", "a;b", "$(x)", "a/b", "é", "a" * 65, "--goal", None, 3):
            with self.subTest(bad=bad):
                self.assertIsNone(ask.arguments([bad], "account"))
                self.assertIsNone(ask.arguments(["address"], bad))
        self.assertIsNone(ask.arguments([], "account"))

    def test_a_good_answer_is_read_and_only_the_planned_arguments_were_passed(self):
        command, log = self.fake("ok")
        found, why = ask.ask(command, ["address", "host"], "account")
        self.assertIsNone(why)
        self.assertEqual(found, ANSWER)
        self.assertEqual(json.loads(log.read_text().strip()), ["routes", "--start", "address", "--start", "host", "--goal", "account"])

    def test_a_type_that_is_not_plain_is_never_passed(self):
        command, log = self.fake("ok")
        found, why = ask.ask(command, ["address; rm -rf x"], "account")
        self.assertEqual((found, why), (None, ask.FIXED["type"]))
        self.assertFalse(log.exists())

    def test_no_shell_so_a_metacharacter_in_the_command_is_only_a_word(self):
        folder = tmp(self)
        marker = folder / "made"
        found, why = ask.ask(f"{shlex.quote(sys.executable)} -c pass ; touch {shlex.quote(str(marker))}", ["a"], "b")
        self.assertFalse(marker.exists())
        self.assertIsNone(found)

    def test_a_failure_is_a_gap_with_fixed_words_never_the_commands_own_text(self):
        for mode, want in (("fail", "failed"), ("big", "big"), ("junk", "unreadable"), ("twice", "unreadable"), ("refused", "unreadable")):
            with self.subTest(mode):
                command, _ = self.fake(mode)
                found, why = ask.ask(command, ["address"], "account", limit=1 << 20)
                self.assertIsNone(found)
                self.assertEqual(why, ask.FIXED[want])
                self.assertNotIn("SECRET", why)

    def test_a_slow_command_is_cut_at_the_time_limit(self):
        command, _ = self.fake("slow")
        found, why = ask.ask(command, ["address"], "account", timeout=0.5)
        self.assertEqual((found, why), (None, ask.FIXED["slow"]))

    def test_a_command_that_does_not_exist_or_is_empty_is_a_fixed_gap(self):
        self.assertEqual(ask.ask("/nonexistent-command-x", ["a"], "b"), (None, ask.FIXED["start"]))
        for bad in ("", "   ", "a 'b", None, "a\x00b", 7):
            self.assertEqual(ask.ask(bad, ["a"], "b"), (None, ask.FIXED["command"]))

    def test_a_number_with_a_fraction_is_kept_as_its_text(self):
        command, _ = self.fake("float")
        found, why = ask.ask(command, ["address"], "account")
        self.assertIsNone(why)
        self.assertEqual(found["explore"]["weight"], "0.01")

    def test_no_other_module_imports_subprocess_and_ask_uses_no_shell(self):
        for path in sorted((REPO / "planslib").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                mods = ([a.name for a in node.names] if isinstance(node, ast.Import)
                        else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
                if "subprocess" in [m.split(".")[0] for m in mods]:
                    self.assertEqual(path.name, "ask.py", f"{path.name} imports subprocess")
                if isinstance(node, ast.Attribute) and node.attr in ("system", "popen", "spawn", "spawnl", "execv", "execl", "run", "check_output", "call"):
                    base = node.value.id if isinstance(node.value, ast.Name) else ""
                    self.assertFalse(base in ("os", "subprocess", "pty"), f"{path.name}:{node.lineno} starts a process")
        tree = ast.parse((REPO / "planslib" / "ask.py").read_text(encoding="utf-8"))
        shells = [kw.value.value for node in ast.walk(tree) if isinstance(node, ast.Call) for kw in node.keywords
                  if kw.arg == "shell" and isinstance(kw.value, ast.Constant)]
        self.assertEqual(shells, [False])
        self.assertEqual(len([n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "Popen"]), 1)


if __name__ == "__main__":
    unittest.main()
