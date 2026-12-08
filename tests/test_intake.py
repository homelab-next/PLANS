"""Intake (design 2): TOML or JSON read as hostile input; only an unreadable file is turned away; the readings and their notes."""
import json
import unittest

from .support import inproc, tmp, write

ITEM = 'schema = "plans-item/1"\ntitle = "T"\nowner = "Analyst"\ndue = "2026-03-01"\naligns = ["goals:OBJ-0001"]\n'


def add(test, kind, files, *extra, root=None):
    src, root = tmp(test), root or tmp(test)
    paths = [write(src, name, body) for name, body in files.items()]
    code, found, err = inproc(["add", kind, *paths, "--date", "2026-01-02", "--data", root, *extra])
    return code, found, root


def stored(root, ident, folder="items"):
    return json.loads((root / folder / f"{ident}.json").read_text(encoding="utf-8"))


class Items(unittest.TestCase):
    def test_a_good_item_is_stored_with_ids_in_file_order_and_the_hashes_that_recompute(self):
        code, found, root = add(self, "item", {"b.toml": ITEM + "impact = 4\n", "a.toml": ITEM.replace('"T"', '"First"')})
        self.assertEqual((code, found["data"]["stored"]), (0, 2))
        self.assertEqual(stored(root, "PLN-0001")["title"], "First")
        record = stored(root, "PLN-0002")
        self.assertEqual((record["impact"], record["created"], record["schema"]), (4, "2026-01-02", "plans-item/1"))
        from planslib.store import hashes
        self.assertEqual(record["content_hash"], hashes("item", record)[0])
        self.assertNotIn("state", record)

    def test_a_ranking_input_outside_1_to_5_or_not_an_integer_is_read_as_missing_with_a_gap_note(self):
        body = ITEM + 'impact = 9\nurgency = 3.5\neffort = "2"\n'
        code, found, root = add(self, "item", {"a.toml": body, "b.json": json.dumps({"title": "J", "impact": True, "urgency": 0})})
        self.assertEqual(code, 0)
        a = stored(root, "PLN-0001")
        self.assertEqual((a["impact"], a["urgency"], a["effort"]), (None, None, None))
        for note in ("impact out of range, treated as missing", "urgency is not an integer, treated as missing",
                     "effort is not an integer, treated as missing"):
            self.assertIn(note, a["gap_notes"])
        for row in ("impact: 3 (default from criteria)", "urgency: 3 (default from criteria)", "effort: 3 (default from criteria)"):
            self.assertIn(row, a["defaults"])
        b = stored(root, "PLN-0002")
        self.assertIn("impact is not an integer, treated as missing", b["gap_notes"])      # True is not 1
        self.assertIn("urgency out of range, treated as missing", b["gap_notes"])

    def test_the_gap_notes_of_the_design_table(self):
        code, found, root = add(self, "item", {"a.toml": 'schema = "plans-item/1"\nkind = "oddkind"\n',
                                               "b.toml": 'schema = "plans-item/1"\nkind = "collection"\ntitle = "C"\n'})
        a, b = stored(root, "PLN-0001"), stored(root, "PLN-0002")
        self.assertEqual(a["kind"], "work")
        for note in ("kind not in the known list, kept as work", "title not stated", "item has no owner", "item aligns to no objective"):
            self.assertIn(note, a["gap_notes"])
        self.assertEqual(b["kind"], "collection")
        for note in ("collection item has no question", "collection item has no source", "collection item has no collector",
                     "collection item has no collect_by date"):
            self.assertIn(note, b["gap_notes"])

    def test_an_unquoted_toml_date_is_read_as_a_date(self):
        code, found, root = add(self, "item", {"a.toml": 'schema = "plans-item/1"\ntitle = "T"\ndue = 2026-03-01\n'})
        self.assertEqual(stored(root, "PLN-0001")["due"], "2026-03-01")

    def test_the_wrong_type_of_any_field_is_a_note_never_a_refusal(self):
        body = ('schema = "plans-item/1"\ntitle = 5\nlinks = "x"\naligns = [1, "goals:OBJ-0001"]\nowner = []\ndue = "June"\n'
                'waits_for = ["PLN-1", "PLN-0002", "PLN-0002"]\nby_model = "yes"\nreplaces = "x"\nstate = "done-stated"\n')
        code, found, root = add(self, "item", {"a.toml": body})
        self.assertEqual(code, 0)
        record = stored(root, "PLN-0001")
        self.assertEqual((record["title"], record["links"], record["aligns"], record["owner"], record["due"]),
                         ("", [], ["goals:OBJ-0001"], None, None))
        self.assertEqual((record["waits_for"], record["by_model"], record["replaces"]), (["PLN-0002"], False, None))
        self.assertNotIn("state", record)
        self.assertTrue(any("1 unknown key ignored: state" in n for n in record["gap_notes"]))

    def test_only_an_unreadable_file_is_turned_away_and_the_rest_are_stored_with_exit_3(self):
        code, found, root = add(self, "item", {"a.toml": ITEM, "b.toml": "x = [", "c.toml": "[1, 2]", "d.toml": 'schema = "plans-outcome/1"\n'})
        self.assertEqual((code, found["data"]["stored"], found["data"]["unreadable"]), (3, 1, 3))
        self.assertEqual(len([n for n in found["notes"] if n.startswith("file ")]), 3)

    def test_no_readable_file_is_exit_2(self):
        code, found, root = add(self, "item", {"a.toml": "x = ["})
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))
        self.assertFalse((root / "items").exists())

    def test_the_same_content_twice_is_one_record(self):
        code, found, root = add(self, "item", {"a.toml": ITEM, "b.toml": ITEM})
        self.assertEqual((found["data"]["stored"], found["data"]["duplicates"]), (1, 1))
        code, found, _ = add(self, "item", {"a.toml": ITEM}, root=root)
        self.assertEqual(found["data"]["duplicates"], 1)

    def test_caps_are_cut_and_counted(self):
        links = ", ".join(f'"hunt:T{n}"' for n in range(60))
        code, found, root = add(self, "item", {"a.toml": ITEM + f"links = [{links}]\nwaits_for = []\n"})
        self.assertEqual(code, 3)
        self.assertTrue(found["cut"])
        self.assertEqual(len(stored(root, "PLN-0001")["links"]), 50)
        self.assertTrue(any(n.startswith("cut: file 1") and "10 links not stored" in n for n in found["notes"]))

    def test_a_text_over_1000_characters_is_cut_and_a_hidden_character_is_taken_out(self):
        code, found, root = add(self, "item", {"a.toml": ITEM.replace('"T"', '"' + "ab " * 400 + '"') + 'impact_reason = "a\\u200bb"\n'})
        record = stored(root, "PLN-0001")
        self.assertEqual(len(record["title"]), 1000)
        self.assertEqual(record["impact_reason"], "ab")
        self.assertIn("impact_reason: invisible or control characters were removed", record["gap_notes"])

    def test_a_waits_for_cycle_is_refused_with_nothing_stored(self):
        code, found, root = add(self, "item", {"a.toml": ITEM + 'waits_for = ["PLN-0002"]\n', "b.toml": ITEM.replace('"T"', '"U"') + 'waits_for = ["PLN-0001"]\n'})
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertIn("waits_for would make a cycle: PLN-0001, PLN-0002", found["error"]["problems"])
        self.assertFalse((root / "items").exists())

    def test_waiting_for_itself_or_closing_a_cycle_through_a_stored_item_is_refused(self):
        code, _, root = add(self, "item", {"a.toml": ITEM})
        code, found, _ = add(self, "item", {"b.toml": ITEM.replace('"T"', '"U"') + 'waits_for = ["PLN-0002"]\n'}, root=root)
        self.assertEqual(code, 1)
        code, found, _ = add(self, "item", {"b.toml": ITEM.replace('"T"', '"U"') + 'waits_for = ["PLN-0001"]\n'}, root=root)
        self.assertEqual(code, 0)

    def test_a_waits_for_naming_a_missing_item_is_stored_and_is_a_gap(self):
        code, found, root = add(self, "item", {"a.toml": ITEM + 'waits_for = ["PLN-0042"]\n'})
        self.assertEqual(code, 0)
        _, gaps, _ = inproc(["gaps", "--data", root])
        self.assertIn("waits_for names missing item PLN-0042", json.dumps(gaps))

    def test_without_data_it_is_a_dry_run(self):
        src = tmp(self)
        path = write(src, "a.toml", ITEM)
        code, found, _ = inproc(["add", "item", path, "--date", "2026-01-02"])
        self.assertEqual((code, found["data"]["written"], found["data"]["files"][0]["result"]), (0, False, "would-store"))
        self.assertIn("nothing was stored", " ".join(found["notes"]))

    def test_a_bad_date_or_kind_is_exit_2(self):
        src = tmp(self)
        path = write(src, "a.toml", ITEM)
        self.assertEqual(inproc(["add", "item", path, "--date", "June"])[0], 2)
        self.assertEqual(inproc(["add", "widget", path, "--date", "2026-01-02"])[0], 2)

    def test_a_link_and_a_symbolic_link_are_not_followed(self):
        src, root = tmp(self), tmp(self)
        real = write(src, "real.toml", ITEM)
        (src / "link.toml").symlink_to(real)
        code, found, _ = inproc(["add", "item", src / "link.toml", "--date", "2026-01-02", "--data", root])
        self.assertEqual(code, 2)
        self.assertIn("symbolic link", json.dumps(found))


class References(unittest.TestCase):
    def snap(self, root, library, ids):
        from planslib.canon import sha256
        doc = {"schema": "library-catalogue/1", "library": library, "version": "1.0.0",
               "items": [{"id": i, "sha256": sha256(i)} for i in ids], "vocab": {}}
        doc["content_sha256"] = sha256(doc)
        return write(root, f"{library}.json", doc)

    def test_a_reference_is_checked_against_a_snapshot_and_stored_as_a_row(self):
        src = tmp(self)
        goals, hunt = self.snap(src, "goals", ["OBJ-0001"]), self.snap(src, "hunt", ["T1003"])
        body = ITEM.replace('["goals:OBJ-0001"]', '["goals:OBJ-0001", "goals:OBJ-0099"]') + 'links = ["hunt:T1003", "hunt:T9", "clear:X", "plain"]\n'
        code, found, root = add(self, "item", {"a.toml": body}, "--catalogue", goals, "--catalogue", hunt)
        record = stored(root, "PLN-0001")
        rows = {r["ref"]: r for r in record["reference_checks"]}
        self.assertTrue(rows["goals:OBJ-0001"]["checked"] and rows["hunt:T1003"]["checked"])
        self.assertFalse(rows["goals:OBJ-0099"]["checked"])
        self.assertIn("names no item of the goals catalogue", record["gap_notes"])
        self.assertIn("names no item of the hunt catalogue", record["gap_notes"])
        self.assertIn("references: not checked (no catalogue for clear)", record["defaults"])
        self.assertIn("references: not checked (an entry is not of the form <token>:<id>)", record["defaults"])
        for key in ("references_checked", "catalogue", "item_sha256"):
            self.assertNotIn(key, record)

    def test_a_snapshot_that_cannot_be_read_is_named_and_the_answer_is_exit_3(self):
        src = tmp(self)
        bad = write(src, "bad.json", "nonsense")
        code, found, root = add(self, "item", {"a.toml": ITEM}, "--catalogue", bad)
        self.assertEqual((code, found["data"]["stored"]), (3, 1))
        self.assertTrue(any("catalogue 1 (bad.json)" in n for n in found["notes"]))

    def test_staleness_is_known_only_with_a_snapshot_on_the_read(self):
        src = tmp(self)
        goals = self.snap(src, "goals", ["OBJ-0001"])
        code, found, root = add(self, "item", {"a.toml": ITEM}, "--catalogue", goals)
        _, none, _ = inproc(["get", "PLN-0001", "--data", root])
        self.assertEqual(none["data"]["staleness"], "not-known")
        self.assertEqual(inproc(["get", "PLN-0001", "--data", root, "--catalogue", goals])[1]["data"]["staleness"], "fresh")
        gone = self.snap(tmp(self), "goals", ["OBJ-0002"])
        code, stale, _ = inproc(["get", "PLN-0001", "--data", root, "--catalogue", gone])
        self.assertEqual((code, stale["data"]["staleness"]), (3, "stale"))
        self.assertIn("stale: the item is no longer in the goals catalogue", stale["notes"])


class Criteria(unittest.TestCase):
    def test_weights_default_clamp_and_non_integers(self):
        body = 'schema = "plans-criteria/1"\nw_impact = 99\nw_urgency = "x"\ndefault_effort = 9\n'
        code, found, root = add(self, "criteria", {"a.toml": body})
        record = stored(root, "CRT-0001", "criteria")
        self.assertEqual((record["w_impact"], record["w_urgency"], record["w_effort"], record["default_effort"]), (10, 2, 1, 3))
        self.assertIn("w_impact out of range, clamped to 10", record["gap_notes"])
        self.assertIn("w_urgency is not an integer, default 2 used", record["gap_notes"])
        self.assertIn("w_effort: 1 (default)", record["defaults"])


class Outcomes(unittest.TestCase):
    def test_an_outcome_binds_to_the_items_hash_and_its_words_are_closed(self):
        _, _, root = add(self, "item", {"a.toml": ITEM})
        body = 'schema = "plans-outcome/1"\nitem = "PLN-0001"\noutcome = "finished"\nby = "Analyst"\ndate = "2026-02-01"\nevidence = ["/etc/passwd", "ticket:EX-1", "C:\\\\x"]\n'
        code, found, _ = add(self, "outcome", {"o.toml": body}, root=root)
        record = stored(root, "OUT-0001", "outcomes")
        self.assertEqual(record["outcome"], "blocked")
        self.assertIn("outcome not in the known list, kept as blocked", record["gap_notes"])
        self.assertEqual(record["evidence"], ["ticket:EX-1"])
        self.assertEqual(record["item_sha256"], stored(root, "PLN-0001") and __import__("planslib.store", fromlist=["x"]).hashes("item", stored(root, "PLN-0001"))[1])
        _, got, _ = inproc(["list", "--data", root])
        self.assertEqual([r["state"] for r in got["data"]["items"] if r["kind"] == "item"], ["blocked"])    # read as blocked

    def test_an_outcome_naming_a_missing_item_is_stored_with_a_gap(self):
        body = 'schema = "plans-outcome/1"\nitem = "PLN-0042"\noutcome = "done"\nby = "Analyst"\ndate = "2026-02-01"\n'
        root = tmp(self)
        code, found, _ = add(self, "outcome", {"o.toml": body}, root=root)
        self.assertEqual(code, 0)
        self.assertEqual(stored(root, "OUT-0001", "outcomes")["item_sha256"], None)
        _, gaps, _ = inproc(["gaps", "--data", root])
        self.assertIn("outcome names missing item PLN-0042", json.dumps(gaps))


if __name__ == "__main__":
    unittest.main()
