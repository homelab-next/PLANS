"""Asking PATH (docs/phase-spec.md, contract 17.10): an answer handed in, an answer asked for, and what is never run."""
import json
import shlex
import sys
import unittest

from planslib.spine import phasedoc

from . import phasekit as k
from .support import tmp, write

ANSWER = json.loads((k.INPUTS / "path" / "answer-account.json").read_text())
TWO = json.loads((k.INPUTS / "path" / "answer-account-email.json").read_text())
SCRIPT = """
import json, sys
open({log!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
print(json.dumps({printed!r}))
"""


class Path(unittest.TestCase):
    def setUp(self):
        self.d = tmp(self)
        self.g = k.goals_doc(self.d, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["hunt:T1", "path:account"], "measure": k.measure()}])
        self.cat = k.catalogue(self.d, "hunt", {"T1": "H"})

    def run_phase(self, *args, at=k.T1):
        return k.run([self.g, self.cat, *args, "--case", k.CASE, "--made-at", at])

    def fake(self, printed=None, fail=False):
        log = self.d / "argv.log"
        script = write(self.d, "path.py", SCRIPT.format(log=str(log), printed=printed if printed is not None else ANSWER["data"]) + ("sys.exit(3)\n" if fail else ""))
        return f"path={shlex.quote(sys.executable)} {shlex.quote(str(script))}", log

    def test_each_path_concern_is_a_question_and_without_an_answer_it_is_a_gap_that_says_so(self):
        code, data, *_ = self.run_phase("--have", "address")
        self.assertEqual(code, 0)
        self.assertEqual(data["asked"], [{"id": "ASK-path-account", "module": "path", "question": "From the kinds of data we have (address), how is account reached?"}])
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-path-account")
        self.assertEqual((gap["text"], gap["for"], gap["question"]), ("PATH was not asked: hand in its answer, or name its command", "path", "ASK-path-account"))
        self.assertIn("--ask path=COMMAND", gap["closes"])
        self.assertEqual(data["answers"], [])

    def test_an_answer_handed_in_fills_answers_and_puts_the_route_beside_the_steps_of_the_goal(self):
        answer = k.INPUTS / "path" / "answer-account.json"
        code, data, *_ = self.run_phase(answer, "--have", "address")
        self.assertEqual(code, 0)
        row = next(b for b in data["built_from"] if b["name"] == "answer-account.json")
        self.assertEqual((row["kind"], data["answers"]), ("answer", [{"asked": "ASK-path-account", "input": row["sha256"]}]))
        self.assertNotIn("GAP-path-account", [g["id"] for g in data["gaps"]])
        route = "address_to_asset > asset_to_accounts (2 hops)"
        for step in k.steps(data):
            self.assertEqual([(b["label"], b["text"], b["input"]) for b in step["beside"] if b["label"] == "Route"], [("Route", "account: " + route, row["sha256"])])
        col = next(i for i in data["items"] if i["kind"] == "collection")
        self.assertEqual((col["text"], col["id"]), ("Reach account: " + route, "COL-0001"))
        self.assertEqual(col["rests_on"][0]["id"], "GOAL-LOE-0001-E-01")

    def test_an_answer_for_other_kinds_of_data_answers_no_question(self):
        code, data, *_ = self.run_phase(k.INPUTS / "path" / "answer-account.json", "--have", "email")
        self.assertIn("GAP-path-account", [g["id"] for g in data["gaps"]])
        self.assertIn({"name": "answer-account.json", "why": "an answer of PATH that answers no question of this plan", "fault": False}, data["unused"])

    def test_a_kind_of_data_path_cannot_reach_is_a_gap_with_its_reason(self):
        g = k.goals_doc(self.d, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["path:email"]}], name="GOALS_20261213T090000Z.md")
        _, data, *_ = k.run([g, k.INPUTS / "path" / "answer-account-email.json", "--have", "address"])
        gap = next(x for x in data["gaps"] if x["id"] == "GAP-unreach-email")
        self.assertEqual(gap["text"], "PATH cannot reach email: unknown type: email")
        self.assertTrue(gap.get("carried"))
        self.assertEqual([i for i in data["items"] if i["kind"] == "collection"], [])

    def test_a_command_the_hub_names_is_run_once_for_each_question_with_only_plain_arguments(self):
        ask, log = self.fake()
        g2 = k.goals_doc(self.d, [{"id": "GOAL-LOE-0001-E-01", "concerns": ["path:account"]}, {"id": "GOAL-LOE-0002-E-01", "concerns": ["path:account", "path:host"]}], name="GOALS_20261213T090000Z.md")
        code, data, *_ = k.run([g2, "--have", "address", "--ask", ask, "--case", k.CASE, "--made-at", k.T1])
        self.assertEqual(code, 0)
        calls = [json.loads(x) for x in log.read_text().splitlines()]
        self.assertEqual(calls, [["routes", "--start", "address", "--goal", "account"], ["routes", "--start", "address", "--goal", "host"]])
        self.assertEqual([a["asked"] for a in data["answers"]], ["ASK-path-account"])        # PATH's answer was for account; host is not in it
        self.assertEqual(next(b for b in data["built_from"] if b["kind"] == "answer")["name"], "ASK-path-account")
        self.assertIn("GAP-path-host", [x["id"] for x in data["gaps"]])
        self.assertEqual(next(x for x in data["gaps"] if x["id"] == "GAP-path-host")["text"], "PATH could not be asked: PATH did not give a plan of routes")

    def test_the_answers_hash_is_part_of_what_the_plan_was_built_from_and_a_saved_answer_replays_it(self):
        ask, _ = self.fake()
        save = tmp(self)
        code, first, text, _ = self.run_phase("--have", "address", "--ask", ask, "--save-answers", save)
        self.assertEqual(code, 0)
        [saved] = sorted(save.iterdir())
        self.assertEqual(saved.name, "ASK-path-account.json")
        code, replay, *_ = self.run_phase("--have", "address", saved)
        self.assertEqual(first["answers"], replay["answers"])
        self.assertEqual(first["gaps"], replay["gaps"])
        self.assertEqual({i["id"]: i["sha256"] for i in first["items"]}, {i["id"]: i["sha256"] for i in replay["items"]})
        again = self.run_phase("--have", "address", saved)[2]
        self.assertEqual(again, k.run([self.g, self.cat, "--have", "address", saved, "--case", k.CASE, "--made-at", k.T1])[2])     # the same answer, the same bytes

    def test_a_failure_is_a_gap_with_fixed_words_and_never_the_commands_own_text(self):
        ask, _ = self.fake(fail=True)
        code, data, *_ = self.run_phase("--have", "address", "--ask", ask)
        self.assertEqual(code, 0)
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-path-account")
        self.assertEqual(gap["text"], "PATH could not be asked: PATH's command did not finish well")

    def test_a_document_that_names_a_command_runs_nothing(self):
        marker = self.d / "ran"
        evil = {"schema": "library-answer/1", "ok": True, "library": "path", "command": f"touch {marker}", "ask": f"touch {marker}",
                "data": {"explore": {"starts": [{"type": "address"}], "goals": [], "routes": [], "command": f"touch {marker}"}}}
        record = write(self.d, "evil.json", evil)
        lim = k.limits(self.d, f'have = ["address"]\nask = "touch {marker}"\ncommand = "touch {marker}"\n')
        owner = write(self.d, "notes.txt", f"ask path=touch {marker}\n")
        code, data, *_ = self.run_phase(record, lim, owner, "--have", "address")
        self.assertFalse(marker.exists())
        self.assertIn("GAP-path-account", [g["id"] for g in data["gaps"]])        # still not asked: no command was given

    def test_the_overlay_may_name_the_command(self):
        ask, log = self.fake()
        private = tmp(self)
        write(private, "plans/ask.toml", f'path = {json.dumps(ask[len("path="):])}\n')
        code, data, *_ = self.run_phase("--have", "address", "--context", private)
        self.assertEqual(len(log.read_text().splitlines()), 1)
        self.assertEqual(len(data["answers"]), 1)

    def test_bad_ask_and_have_arguments_are_exit_2(self):
        for extra in (["--ask", "hunt=x"], ["--ask", "path"], ["--ask", "path="], ["--have", "Address"], ["--have", "a b"], ["--have", "-x"]):
            code, data, _, err = self.run_phase(*extra)
            self.assertEqual((code, data), (2, None), extra)
        code, data, _, _ = self.run_phase("--have", "address", "--ask", "path=/nonexistent-command")
        self.assertIn("could not be started", next(g for g in data["gaps"] if g["id"] == "GAP-path-account")["text"])

    def test_no_kinds_on_hand_is_a_gap_for_a_person(self):
        code, data, *_ = self.run_phase()
        self.assertIn("GAP-have", [g["id"] for g in data["gaps"]])
        self.assertEqual(next(g for g in data["gaps"] if g["id"] == "GAP-have")["for"], "person")

    def test_a_hostile_answer_is_never_a_traceback(self):
        for body in ({"schema": "library-answer/1", "library": "path", "ok": True, "data": {"explore": {"starts": "x", "goals": 3}}},
                     {"schema": "library-answer/1", "library": "path", "ok": True, "data": {"explore": {"starts": [{"type": "address"}], "goals": [{"goal": {"kind": "type", "type": "account"}, "routes": [5, None], "reason": {"a": 1}}], "routes": [{"id": 5, "hops": "x"}]}}},
                     {"schema": "library-answer/1", "library": "path", "ok": True, "data": None}):
            record = write(self.d, "answer.json", body)
            code, data, text, err = self.run_phase(record, "--have", "address")
            self.assertIn(code, (0, 3))
            self.assertNotIn("Traceback", text + err)


if __name__ == "__main__":
    unittest.main()
