"""The caps of the design, held in time and in size. At each cap the work is done and nothing is lost silently; one past it, the cut
is counted. Each time budget is 3 times what the work takes on a slow machine, so a slow run does not fail it but a loop that
grew too long does."""
import json
import time
import unittest

from planslib import mcp
from .records import item, put
from .snapshots import doc
from .support import inproc, tmp, write

ITEM = 'schema = "plans-item/1"\ntitle = "T"\nowner = "Analyst"\ndue = "2026-03-01"\naligns = ["goals:OBJ-0001"]\n'


class Timed:
    def __enter__(self):
        self.start = time.monotonic()
        return self

    def __exit__(self, *exc):
        self.seconds = time.monotonic() - self.start


class Folders(unittest.TestCase):
    def test_2000_items_are_listed_200_at_a_time_with_the_rest_counted(self):
        root = tmp(self)
        for n in range(1, 2001):
            put(root, item(n, title=f"item {n}", impact=1 + n % 5))
        with Timed() as took:
            code, found, _ = inproc(["list", "--data", root])
        self.assertEqual((len(found["data"]["items"]), found["data"]["more"], found["data"]["total"]), (200, 1800, 2000))
        self.assertTrue(found["cut"])
        self.assertLess(took.seconds, 3 * 10)
        with Timed() as took:
            code, found, _ = inproc(["plan", "--data", root, "--as-of", "2026-06-01"])
        self.assertEqual((code, len(found["data"]["ranked_items"])), (0, 2000))
        self.assertLess(took.seconds, 3 * 10)
        with Timed() as took:
            code, found, _ = inproc(["gaps", "--data", root])
        self.assertEqual((code, len(found["data"]["items"])), (0, 200))
        self.assertLess(took.seconds, 3 * 10)

    def test_a_chain_of_2000_waiting_items_and_a_cycle_of_2000_are_read_without_recursion(self):
        root = tmp(self)
        for n in range(1, 2001):
            put(root, item(n, waits_for=[f"PLN-{n % 2000 + 1:04d}"]))
        with Timed() as took:
            code, found, _ = inproc(["plan", "--data", root])
        self.assertEqual(code, 3)
        self.assertTrue(any(n.startswith("waits_for cycle: PLN-0001, PLN-0002") for n in found["notes"]))
        self.assertLess(took.seconds, 3 * 10)


class Snapshots(unittest.TestCase):
    def test_a_snapshot_of_20000_items_is_read_and_one_more_is_counted(self):
        root, data = tmp(self), tmp(self)
        put(data, item(1, aligns=["goals:OBJ-00001"]))
        found = doc("goals", items=[(f"OBJ-{n:05d}", "11" * 32) for n in range(20000)])
        path = write(root, "big.json", found)
        with Timed() as took:
            code, answer, _ = inproc(["gaps", "--data", data, "--catalogue", str(path)])
        self.assertEqual(code, 0)
        self.assertEqual([n for n in answer["notes"] if n.startswith("cut:")], [])
        self.assertLess(took.seconds, 3 * 5)
        more = doc("goals", items=[(f"OBJ-{n:05d}", "11" * 32) for n in range(20001)])
        path = write(root, "bigger.json", more)
        code, answer, _ = inproc(["gaps", "--data", data, "--catalogue", str(path)])
        self.assertEqual(code, 3)
        self.assertTrue(any(n.startswith("cut:") for n in answer["notes"]), answer["notes"])
        self.assertTrue(answer["cut"])


class Intake(unittest.TestCase):
    def test_100_files_are_stored_and_the_101st_is_counted(self):
        src, root = tmp(self), tmp(self)
        paths = [write(src, f"{n:03d}.toml", ITEM.replace('"T"', f'"T{n}"')) for n in range(101)]
        with Timed() as took:
            code, found, _ = inproc(["add", "item", *paths, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["data"]["stored"], found["cut"]), (3, 100, True))
        self.assertIn("cut: 1 files not processed", found["notes"])
        self.assertLess(took.seconds, 3 * 10)

    def test_a_record_file_over_a_megabyte_is_left_out_not_read(self):
        src, root = tmp(self), tmp(self)
        path = write(src, "big.toml", ITEM + "# " + "x" * (1 << 20) + "\n")
        code, found, _ = inproc(["add", "item", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual(code, 2)
        self.assertIn("larger than", json.dumps(found))

    def test_a_text_at_the_cap_is_whole_and_one_past_it_is_cut_and_counted(self):
        src, root = tmp(self), tmp(self)
        word = "a" * 1000
        write(src, "a.toml", ITEM.replace('"T"', f'"{word}"'))
        code, found, _ = inproc(["add", "item", src / "a.toml", "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["cut"]), (0, False))
        write(src, "b.toml", ITEM.replace('"T"', f'"{word}a"'))
        code, found, _ = inproc(["add", "item", src / "b.toml", "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["cut"]), (3, True))

    def test_a_record_whose_every_text_is_at_the_cap_is_served_cut_and_counted(self):
        root = tmp(self)
        put(root, item(1, title="ab " * 2000))
        code, found, _ = inproc(["get", "PLN-0001", "--data", root])
        self.assertEqual(len(found["data"]["title"]), 1000)
        self.assertTrue(found["cut"] and found["data"]["more"] >= 1)

    def test_a_deeply_nested_input_is_unreadable_not_a_crash(self):
        src, root = tmp(self), tmp(self)
        path = write(src, "a.json", b"[" * 100000)
        code, found, _ = inproc(["add", "item", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual(code, 2)


class Mcp(unittest.TestCase):
    def test_mcp_text_and_message_caps(self):
        root = tmp(self)
        put(root, item(1, gap_notes=["x" * 1000] * 100, defaults=["y" * 1000] * 100))
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "plans_get", "arguments": {"id": "PLN-0001"}}})
        with Timed() as took:
            reply = mcp.Server(str(root)).answer(line.encode("utf-8"))
        self.assertLessEqual(len(reply["result"]["content"][0]["text"]), mcp.TEXT_CAP + 200)
        self.assertLess(len(json.dumps(reply).encode("utf-8")), 1_000_000)
        self.assertLess(took.seconds, 3 * 2)


if __name__ == "__main__":
    unittest.main()
