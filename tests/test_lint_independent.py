"""The checker shares nothing with the library: it imports the standard library only, and no planslib module."""
import ast
import os
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
LINT = REPO / "planslib" / "lint.py"


def imported_roots(tree):
    roots = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots += [(a.name.split(".")[0], 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            roots.append(((node.module or "").split(".")[0], node.level))
    return roots


class Independent(unittest.TestCase):
    def setUp(self):
        self.tree = ast.parse(LINT.read_text(encoding="utf-8"))

    def test_only_the_standard_library_is_imported(self):
        for name, level in imported_roots(self.tree):
            with self.subTest(name):
                self.assertEqual(level, 0, "a relative import")
                self.assertIn(name, sys.stdlib_module_names)
                self.assertNotEqual(name, "planslib")

    def test_no_import_is_hidden_in_a_call(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
                self.assertNotIn(name, ("__import__", "import_module", "exec", "eval"))

    def test_it_names_no_other_module_of_the_package(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotRegex(node.value, r"\bplanslib\.[a-z_]+\b(?<!planslib\.lint)")

    def test_it_reaches_no_network_or_process_library(self):
        for name, _ in imported_roots(self.tree):
            self.assertNotIn(name, ("socket_server", "subprocess", "urllib", "http", "requests", "multiprocessing", "ctypes"))
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
                self.assertNotIn(node.attr, ("system", "popen", "exec", "execv", "spawnv", "fork", "kill"))

    def test_it_reads_no_clock(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Attribute) and node.attr in ("today", "now", "utcnow", "time", "monotonic", "perf_counter"):
                self.fail(f"reads a clock: {node.attr}")

    def test_it_writes_no_file(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
                mode = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else "r"
                self.assertEqual(mode, "rb", "the checker only reads")

    def test_it_runs_without_importing_any_other_module_of_the_package(self):
        code = ("import sys; import planslib.lint; "
                "print(sorted(m for m in sys.modules if m.startswith('planslib.') and m != 'planslib.lint'))")
        env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO), "PATH": os.environ.get("PATH", "")}
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(REPO), capture_output=True, timeout=60, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode().strip(), "[]", "importing the checker pulled in the library")

    def test_the_public_names(self):
        import planslib.lint as lint
        for name in ("check_folder", "derive_states", "derive_plan", "check_answer", "check_plan", "main"):
            self.assertTrue(callable(getattr(lint, name)))


if __name__ == "__main__":
    unittest.main()
