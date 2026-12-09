"""The vendored spine (planslib/spine): HUB's phase-document code, unchanged. Where HUB is beside this repository the files are
held equal to it, the registry is a consistent part of its own and contract-17.md is equal while both say the same revision and patch of part 17
(HUB's docs/adopting.md section 10); where it is not beside, those tests are skipped. No network or process module is imported by the spine (17.12.27)."""
import ast
import json
import os
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from .support import REPO, tmp

SPINE = REPO / "planslib" / "spine"
HUB = REPO.parent / "HUB"
FILES = ("canon", "danger", "text", "registry", "phasedoc", "records", "inputs")
BANNED = {"socket", "http", "urllib", "ssl", "subprocess", "asyncio", "ftplib", "smtplib", "telnetlib", "xmlrpc", "multiprocessing"}


def registry_problems(copy, hub):
    """What is wrong with a library's registry copy against HUB's: every table or entry the copy holds must equal HUB's of the same
    name (a module entry is named by its token). HUB may hold more; an entry HUB lacks, or holds differently, is a problem."""
    problems = []
    for key, value in copy.items():
        if isinstance(value, list) and all(isinstance(item, dict) and "token" in item for item in value):
            held = {item.get("token"): item for item in hub.get(key, []) if isinstance(item, dict)}
            for item in value:
                if item["token"] not in held:
                    problems.append(f"{key} {item['token']}: HUB does not hold it")
                else:
                    for field, said in item.items():
                        there = held[item["token"]].get(field)
                        # a list or a table HUB's entry has grown (a new schema, alias or kind) still holds every item of the copy's
                        ok = (all(x in there for x in said) if isinstance(said, list) and isinstance(there, list)
                              else all(there.get(k) == v for k, v in said.items()) if isinstance(said, dict) and isinstance(there, dict)
                              else there == said)
                        if not ok:
                            problems.append(f"{key} {item['token']}: {field} differs from HUB's")
        elif key not in hub:
            problems.append(f"{key}: HUB does not hold it")
        elif hub[key] != value:
            problems.append(f"{key}: differs from HUB's")
    return problems


def part17_said(cwd, module):
    """(part17_revision, part17_patch) said by `describe --json` of `module`, run in `cwd` (no bytecode is written there)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-m", module, "describe", "--json"], cwd=cwd, env=env, capture_output=True, text=True, check=True)
    said = json.loads(out.stdout)
    return said.get("part17_revision"), said.get("part17_patch")


class Spine(unittest.TestCase):
    def test_the_spine_files_equal_hub_where_hub_is_beside(self):
        if not (HUB / "hublib").is_dir():
            self.skipTest("HUB is not beside this repository")
        for name in FILES:
            with self.subTest(name):
                self.assertEqual((SPINE / f"{name}.py").read_bytes(), (HUB / "hublib" / f"{name}.py").read_bytes())

    def test_the_registry_is_a_consistent_part_of_hubs(self):
        if not (HUB / "docs").is_dir():
            self.skipTest("HUB is not beside this repository")
        copy = tomllib.loads((SPINE / "data" / "registry.toml").read_text(encoding="utf-8"))
        hub = tomllib.loads((HUB / "hublib" / "data" / "registry.toml").read_text(encoding="utf-8"))
        self.assertEqual(registry_problems(copy, hub), [])

    def test_a_registry_entry_hub_lacks_or_holds_differently_fails(self):
        text = (SPINE / "data" / "registry.toml").read_text(encoding="utf-8")
        hub = tomllib.loads(text)
        folder = tmp(self)
        extra = folder / "extra.toml"
        extra.write_text(text + '\n[[module]]\ntoken = "zz-not-in-hub"\nname = "ZZ"\n', encoding="utf-8")
        self.assertEqual(len(registry_problems(tomllib.loads(extra.read_text(encoding="utf-8")), hub)), 1)
        changed = folder / "changed.toml"
        changed.write_text(text.replace('title = "', 'title = "Changed: ', 1), encoding="utf-8")
        self.assertEqual(len(registry_problems(tomllib.loads(changed.read_text(encoding="utf-8")), hub)), 1)
        grown = {"module": [dict(m, schemas=m["schemas"] + ["zz-new/1"]) if m["schemas"] else m for m in hub["module"]]}
        self.assertEqual(registry_problems(hub, grown), [])
        self.assertEqual(len(registry_problems(grown, hub)), sum(1 for m in hub["module"] if m["schemas"]))

    def test_contract_17_is_hubs_while_both_say_the_same_revision_and_patch(self):
        if not (HUB / "docs").is_dir():
            self.skipTest("HUB is not beside this repository")
        mine, theirs = part17_said(REPO, "planslib"), part17_said(HUB, "hublib")
        if mine != theirs:
            self.skipTest(f"contract-17.md not compared: this library says part 17 {mine}, HUB says {theirs}")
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

    def test_the_spine_reads_its_registry_and_says_revision_6_patch_2(self):
        from planslib.spine import phasedoc, registry
        self.assertEqual((phasedoc.REVISION, phasedoc.PATCH), (6, 2))
        self.assertIn("plans", registry.default().tokens())
        self.assertIn("goals", registry.default().tokens())


if __name__ == "__main__":
    unittest.main()
