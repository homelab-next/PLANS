"""The phase documents against HUB: the independent checker (alone, with the inputs, with the registry), the conformance kit, and the
shipped examples made again by running the library. Skipped where HUB (or GOALS, Strat2Task) is not beside this repository."""
import json
import re
import shutil
import sys
import unittest
from pathlib import Path

from planslib import describe, phasereg
from planslib.spine import phasedoc

from . import make_phase_examples as make
from . import phasekit as k
from .support import REPO, run_json, tmp, write

ROOT = make.ROOT
GOALS = REPO.parent / "GOALS" / "goalslib" / "data" / "phase-examples"
S2T = REPO.parent / "Strat2Task"


class Examples(unittest.TestCase):
    def made(self):
        work = tmp(self)
        shutil.copytree(ROOT / "inputs", work / "inputs", ignore=shutil.ignore_patterns("derived"))
        runs = make.make(work)
        return work, runs

    def test_the_documents_are_made_again_by_running_the_library_byte_for_byte(self):
        work, _ = self.made()
        got, want = make.tree(work), make.tree(ROOT)
        self.assertEqual(sorted(got), sorted(want))
        for name in want:
            with self.subTest(name):
                self.assertEqual(got[name], want[name])

    def test_every_example_passes_the_independent_checker_alone_and_with_its_inputs(self):
        work, runs = self.made()
        self.assertEqual(len(runs), 8)
        for name, doc, inputs in runs:
            with self.subTest(name):
                extra = [next((work / "documents" / "incorporate-b").iterdir())] if name == "incorporate" else []
                k.hub_check(self, doc.read_text(encoding="utf-8"), [*inputs, *extra], name=doc.name)

    def test_the_documents_say_what_the_examples_are_for(self):
        data = {p.parent.name: phasedoc.parse(p.read_text(encoding="utf-8"))[0] for p in (ROOT / "documents").rglob("*.md")}
        self.assertEqual(data["complete"]["gaps"], [])
        self.assertEqual(data["complete"]["changes"], [])
        deg = data["degraded"]
        self.assertIn("no catalogue of harden was handed in", [g["text"] for g in deg["gaps"]])
        self.assertIn("PATH was not asked: hand in its answer, or name its command", [g["text"] for g in deg["gaps"]])
        self.assertIn("goal GOAL-LOE-0001-E-04 names nothing a catalogue holds", [g["text"] for g in deg["gaps"]])
        self.assertTrue([i for i in deg["items"] if i["kind"] == "step"])          # the rest is still planned
        self.assertTrue([i for i in data["path"]["items"] if i["kind"] == "collection"])
        two = data["cycle-2"]
        self.assertEqual(two["revised_from"]["sha256"], data["complete"]["sha256"])
        kept = [i["id"] for i in two["items"] if i["id"] in {j["id"]: j for j in data["complete"]["items"]} and i["sha256"] == {j["id"]: j for j in data["complete"]["items"]}[i["id"]]["sha256"]]
        self.assertGreaterEqual(len(kept), 6)
        self.assertEqual(phasedoc.verify_changes(data["complete"], two, two["changes"]), [])
        self.assertEqual(data["supersede"]["revised_from"], None)
        self.assertTrue(data["supersede"]["not_carried"])
        self.assertTrue(all(r["why"] in phasedoc.WHY_NOT_CARRIED for r in data["supersede"]["not_carried"]))
        self.assertEqual(len(data["incorporate"]["incorporates"]), 1)

    def test_the_documents_are_short_enough_for_two_screens_or_say_so_in_a_note(self):
        for p in (ROOT / "documents").rglob("*.md"):
            with self.subTest(p.parent.name):
                text = p.read_text(encoding="utf-8")
                self.assertLessEqual(phasedoc.screens(text), 3.0)

    def test_the_shipped_goals_and_strat2task_documents_equal_the_siblings_where_they_are_beside(self):
        if not GOALS.is_dir():
            self.skipTest("GOALS is not beside this repository")
        for name in ("GOALS_20261212T090000Z.md", "GOALS_20261218T090000Z.md"):
            self.assertEqual((ROOT / "inputs" / "goals" / name).read_bytes(), (GOALS / "documents" / name).read_bytes(), name)
        for name in ("S2T_20261210T090000Z.md", "S2T_20261217T090000Z.md"):
            self.assertEqual((ROOT / "inputs" / "strat2task" / name).read_bytes(), (GOALS / "upstream" / name).read_bytes(), name)
        self.assertEqual((ROOT / "inputs" / "ledger.toml").read_bytes(), (GOALS / "inputs" / "ledger.toml").read_bytes())
        self.assertEqual((ROOT / "inputs" / "learn" / "LEARN_20261216T090000Z.md").read_bytes(), (GOALS / "inputs" / "LEARN_20261216T090000Z.md").read_bytes())

    def test_a_catalogue_snapshot_is_sealed_by_the_family_rule_and_holds_public_ids_only(self):
        from planslib.spine.canon import sha256
        for p in sorted((ROOT / "inputs" / "catalogues").glob("*.json")):
            doc = json.loads(p.read_text())
            self.assertEqual(doc["content_sha256"], sha256({k_: v for k_, v in doc.items() if k_ != "content_sha256"}), p.name)
            self.assertLessEqual(len(doc["items"]), 4)
            for item in doc["items"]:
                self.assertRegex(item["id"], r"^(T\d{4}(\.\d{3})?|M\d{4}|(detect|state):.+)$")

    def test_the_path_answers_are_wrapped_captures_of_the_routes_command(self):
        for name in ("answer-account", "answer-account-email"):
            doc = json.loads((ROOT / "inputs" / "path" / f"{name}.json").read_text())
            self.assertEqual((doc["schema"], doc["library"], doc["ok"]), ("library-answer/1", "path", True))
            self.assertEqual(sorted(doc["data"]), ["explore", "ok"])

    def test_no_example_names_a_machine_a_home_folder_or_a_private_address(self):
        patterns = ("/" + "home" + "/", "/" + "Users" + "/", r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}", r"\." + "local" + r"\b",
                    r"\." + "internal" + r"\b", "ansi" + "ble", "petes" + "ampras")
        for p in sorted(ROOT.rglob("*")):
            if p.is_file():
                text = p.read_text(encoding="utf-8")
                for pattern in patterns:
                    self.assertIsNone(re.search(pattern, text), f"{p.name}: {pattern}")


class Excerpt(unittest.TestCase):
    def test_the_excerpt_in_docs_phase_document_is_held_to_the_shipped_documents(self):
        text = (REPO / "docs" / "phase-document.md").read_text(encoding="utf-8")
        lines = re.search(r"```json\n(.*?)```", text, re.S).group(1).strip().splitlines()
        self.assertEqual(len(lines), 3)
        for line, doc in zip(lines, ("complete", "cycle-2", "cycle-2")):
            shown = json.loads(line)
            data = phasedoc.parse(next((ROOT / "documents" / doc).glob("*.md")).read_text(encoding="utf-8"))[0]
            real = {i["id"]: i for i in data["items"]}[shown["id"]]
            for key, value in shown.items():
                if key == "beside":
                    self.assertEqual([{**b, "input": b["input"][:8] + "..."} for b in real["beside"]], value)
                else:
                    self.assertEqual(real[key], value, key)
            self.assertEqual(set(real) - set(shown), {"rests_on", "sha256", "carried"})

    def test_the_lesson_lines_in_docs_phase_document_are_held_to_the_shipped_cycle_2_document(self):
        text = (REPO / "docs" / "phase-document.md").read_text(encoding="utf-8")
        lines = re.search(r"```json lesson\n(.*?)```", text, re.S).group(1).strip().splitlines()
        data = phasedoc.parse(next((ROOT / "documents" / "cycle-2").glob("*.md")).read_text(encoding="utf-8"))[0]

        def cut(value):
            if isinstance(value, dict):
                return {k: (v[:8] + "..." if k == "input" and isinstance(v, str) and len(v) == 64 else cut(v)) for k, v in value.items()}
            return [cut(v) for v in value] if isinstance(value, list) else value
        change = next(c for c in data["changes"] if c["cause"]["kind"] == "decision" and c["also"][0]["kind"] == "lesson")
        row = next(r for r in data["proposed"] if r["cause"]["kind"] == "lesson" and r["text"].startswith("Plan first"))
        reads = [r for r in data["read"] if r["id"] in ("PRP-0003", "PRP-0004", "dec-lesson-owner", "dec-lesson-model")]
        self.assertEqual([json.loads(line) for line in lines], [cut(change), cut(row), *map(cut, reads)])
        self.assertEqual({r["id"]: r["effect"] for r in reads}, {"PRP-0003": "applied", "PRP-0004": "proposed", "dec-lesson-owner": "applied",
                                                                 "dec-lesson-model": "counts-for-nothing"})

    def test_every_kind_the_document_describes_is_one_describe_lists(self):
        text = (REPO / "docs" / "phase-document.md").read_text(encoding="utf-8")
        for kind, shape in describe.PHASE["id_shape"].items():
            self.assertIn(f"`{kind}`", text)


class Kit(unittest.TestCase):
    def run_kit(self, ask):
        from hublib import conformance, registry
        work = tmp(self)
        reg = registry.load(REPO / "planslib" / "spine" / "data" / "registry.toml")
        i = ROOT / "inputs"
        # a limits record that HAS a cap, so that a done step frees a slot for a deferred one (D5) while the kit hands in its outcomes
        body = 'have = ["address"]\nmax_steps_per_goal = 1\nrank = [{ goal = "GOAL-LOE-0002-E-02", impact = 5, urgency = 4, effort = 2 }]\n'
        lim = k.limits(work, body, name="kit-limits.toml")
        if ask:           # a small invented set: the kit wants two screens (only reported), and a step with a Route beside it is the case below
            first = [k.goals_doc(work / "a", [{"id": "GOAL-LOE-0001-E-01", "concerns": ["path:account"]}]), k.catalogue(work / "a", "hunt", {"T1": "Scheduled Task"}), lim]
            changed = [k.goals_doc(work / "b", [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "path:account"]}], made_at="2026-12-18T09:00:00Z"),
                       k.catalogue(work / "a", "hunt", {"T1": "Scheduled Task"}), lim]
            fake = write(work, "fake-path.py", "import json\nprint(json.dumps(json.loads(open(%r).read())['data']))\n" % str(i / "path" / "answer-account.json"))
            words = ["--ask", f"path={sys.executable} {fake}"]
        else:
            words = None
            first = [i / "goals" / "GOALS_20261212T090000Z.md", i / "catalogues" / "hunt.json", i / "catalogues" / "harden.json", lim]
            changed = [i / "goals" / "GOALS_20261218T090000Z.md", i / "catalogues" / "hunt.json", i / "catalogues" / "harden.json", lim]
        kit = work / "kit"
        kit.mkdir()
        results = conformance.run(["python3", "-B", "-m", "planslib"], first, kit, changed=changed, registry=reg, env={"PYTHONPATH": str(REPO)}, ask=words)
        self.assertEqual([str(r) for r in results if not r.ok], [])
        return results

    def test_the_conformance_kit_passes_against_plans_phase(self):
        if k.hub_lint() is None:
            self.skipTest("HUB is not beside this repository")
        results = self.run_kit(False)
        self.assertIn("beside-does-not-edit-an-item", [r.name for r in results])
        self.assertIn("supersede-lists-what-it-left-out", [r.name for r in results])
        for rule in ("a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it", "a-models-decision-about-a-lesson-counts-for-nothing",
                     "a-catalogue-is-an-input", "phase-help-works"):
            self.assertIn(rule, [r.name for r in results if r.ok and "not run" not in r.detail])         # E1, E8: run, and passed
        self.assertTrue(all("not run" not in r.detail for r in results if r.name in ("supersede-lists-what-it-left-out", "changes-are-exact")))
        for rule in ("a-delegates-decision-counts-under-an-entry-at-the-level-in-force", "a-delegates-decision-below-the-level-counts-for-nothing",   # revision 6: run, and passed
                     "a-restraint-overrides-an-action", "a-list-no-person-issued-counts-for-nothing", "a-persons-decision-counts-whatever-the-list-says"):
            self.assertIn(rule, [r.name for r in results if r.ok and "not run" not in r.detail])
        [same] = [r for r in results if r.name == "rows-about-the-same-item-are-named-beside-each-other"]        # PLANS's rows have no `item` (they are new items): the kit finds nothing to name
        self.assertTrue(same.ok, same)

    def test_the_kit_rule_a_saved_answer_replays_exactly_is_run_with_ask_words_and_passes(self):
        if k.hub_lint() is None:
            self.skipTest("HUB is not beside this repository")
        results = self.run_kit(True)
        [rule] = [r for r in results if r.name == "a-saved-answer-replays-exactly"]
        self.assertNotIn("not run", rule.detail)
        self.assertTrue(rule.ok, rule)


    def test_a_route_beside_a_step_for_an_answer_asked_for_is_accepted_by_both_checkers(self):
        """D9 says both checkers accept a `beside` row that names an answer asked for directly. Before HUB's 4.1 (E1) only the independent checker
        did; now HUB's own `phasedoc.check` does too, so the kit rule `checkers-agree` passes for a module that asks and lays the route beside a step."""
        lint = k.hub_lint()
        if lint is None:
            self.skipTest("HUB is not beside this repository")
        from hublib import phasedoc as hub_phasedoc
        work = tmp(self)
        i = ROOT / "inputs"
        g = k.goals_doc(work, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "path:account"]}])
        cat = k.catalogue(work, "hunt", {"T1": "Scheduled Task"})
        fake = write(work, "fake-path.py", "import json\nprint(json.dumps(json.loads(open(%r).read())['data']))\n" % str(i / "path" / "answer-account.json"))
        out = work / "out"
        out.mkdir()
        code, _, _, err = k.run([g, cat, "--have", "address", "--ask", f"path={sys.executable} {fake}", "--case", k.CASE, "--made-at", k.T1, "--out", out])
        self.assertEqual((code, err), (0, ""))
        doc = out / "PLANS_20261214T090000Z.md"
        reg = REPO / "planslib" / "spine" / "data" / "registry.toml"
        self.assertEqual(lint.check_with_inputs(str(doc), [str(g), str(cat)], str(reg))[0], [])
        self.assertEqual(hub_phasedoc.check(str(doc), [str(g), str(cat)], registry=None)[0], [])
        saved = out / "PLANS_20261214T090000Z.answer-ASK-path-account.json"
        self.assertEqual(lint.check_with_inputs(str(doc), [str(g), str(cat), str(saved)], str(reg))[0], [])         # handed in, both are content
        self.assertEqual(hub_phasedoc.check(str(doc), [str(g), str(cat), str(saved)], registry=None)[0], [])


class Registry(unittest.TestCase):
    def test_hubs_registry_as_vendored_lists_what_plans_makes_and_the_checker_finds_nothing_to_note(self):
        lint = k.hub_lint()
        if lint is None:
            self.skipTest("HUB is not beside this repository")
        work = tmp(self)
        doc = write(work, "PLANS_20261214T090000Z.md", (ROOT / "documents" / "degraded" / "PLANS_20261214T090000Z.md").read_text(encoding="utf-8"))
        problems, notes = lint.check_file(str(doc), str(REPO / "planslib" / "spine" / "data" / "registry.toml"))
        self.assertEqual(problems, [])
        self.assertEqual([n for n in notes if "screen" not in n], [])        # no kind or schema the registry lacks; the length is only ever reported

    def test_describe_says_part_17_revision_6_patch_1_and_what_17_7_asks_for_phase(self):
        said = describe.build()
        self.assertEqual((said["part17_revision"], said["part17_patch"]), (6, 1))
        phase = said["phase"]
        self.assertEqual(phase["supersede"], {"option": "--supersede"})
        self.assertEqual(phase["siblings"], ["path"])
        self.assertEqual(phase["item_kinds"], ["step", "collection", "limit"])
        self.assertEqual(phase["kinds"], [{"kind": "step", "acts": True}, {"kind": "collection", "acts": True}, {"kind": "limit", "acts": False}])
        for row in phase["kinds"]:                                      # the flags are HUB's registry's own
            self.assertEqual(row["acts"], phasereg.default().acts("plans", row["kind"]))
        lint = k.hub_lint()
        if lint is not None:
            from hublib import describe as hub_describe
            self.assertEqual(hub_describe.phase_problems(said), [])
        reg = phasereg.default()
        self.assertEqual({kind: shape for kind, shape in phase["id_shape"].items()}, {kind: reg.modules["plans"]["kinds"][kind] for kind in phase["item_kinds"]})
        self.assertNotIn("registry_adds", phase)
        self.assertIn("plans-limits/1", reg.modules["plans"]["schemas"])

    def test_the_registry_the_library_reads_is_hubs_unchanged_with_nothing_added(self):
        from planslib.spine import registry
        self.assertEqual(phasereg.default().modules, registry.default().modules)
        for kind, shape in (("step", "STEP-[0-9]{4,}"), ("collection", "COL-[0-9]{4,}"), ("limit", "LIM-[0-9]{4,}")):
            self.assertEqual(registry.default().modules["plans"]["kinds"][kind], shape)
        self.assertFalse(hasattr(phasereg, "toml_text") or hasattr(phasereg, "extended"))


class Forms(unittest.TestCase):
    def test_the_two_forms_print_a_blank_record_the_vendored_code_accepts(self):
        from planslib.spine import records
        from .support import run
        for kind, schema in (("outcome", records.OUTCOME), ("issue", records.ISSUE)):
            code, out, err = run([kind, "new", "--library", "plans", "--item", "STEP-0001", "--sha256", "a" * 64])
            self.assertEqual(code, 0, err)
            self.assertIn(f'schema = "{schema}"', out)
            self.assertIn("STEP-0001", out)
        code, out, err = run(["outcome", "new", "--library", "nosuchlibrary", "--item", "X"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
