"""The vendored spine (planslib/spine): HUB's phase-document code, unchanged. Where HUB is beside this repository the files are
held equal to it; where it is not, those tests are skipped. No network or process module is imported by the spine (17.12.27)."""
import ast
import unittest
from pathlib import Path

from .support import REPO

SPINE = REPO / "planslib" / "spine"
HUB = REPO.parent / "HUB"
FILES = ("canon", "danger", "text", "registry", "phasedoc", "records", "inputs")
BANNED = {"socket", "http", "urllib", "ssl", "subprocess", "asyncio", "ftplib", "smtplib", "telnetlib", "xmlrpc", "multiprocessing"}


class Spine(unittest.TestCase):
    def test_the_spine_files_equal_hub_where_hub_is_beside(self):
        if not (HUB / "hublib").is_dir():
            self.skipTest("HUB is not beside this repository")
        for name in FILES:
            with self.subTest(name):
                self.assertEqual((SPINE / f"{name}.py").read_bytes(), (HUB / "hublib" / f"{name}.py").read_bytes())

    def test_the_registry_and_contract_17_equal_hubs_where_hub_is_beside(self):
        if not (HUB / "docs").is_dir():
            self.skipTest("HUB is not beside this repository")
        self.assertEqual((SPINE / "data" / "registry.toml").read_bytes(), (HUB / "hublib" / "data" / "registry.toml").read_bytes())
        self.assertEqual((REPO / "docs" / "contract-17.md").read_bytes(), (HUB / "docs" / "contract-17.md").read_bytes())

    def test_the_spine_imports_no_network_or_process_module(self):
        for name in FILES:
            tree = ast.parse((SPINE / f"{name}.py").read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                mods = ([a.name for a in node.names] if isinstance(node, ast.Import)
                        else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
                for mod in mods:
                    with self.subTest(name, mod=mod):
                        self.assertNotIn(mod.split(".")[0], BANNED)

    def test_the_spine_reads_its_registry_and_says_revision_5_patch_1(self):
        from planslib.spine import phasedoc, registry
        self.assertEqual((phasedoc.REVISION, phasedoc.PATCH), (5, 1))
        self.assertIn("plans", registry.default().tokens())
        self.assertIn("goals", registry.default().tokens())


if __name__ == "__main__":
    unittest.main()
