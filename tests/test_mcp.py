"""The read-only MCP server: six tools, no tool records anything or takes a person's name, caps, rate."""
import json
import unittest

from planslib import mcp
from .records import item, put
from .support import tmp, EXAMPLES


def call(server, name, arguments=None, number=1):
    line = json.dumps({"jsonrpc": "2.0", "id": number, "method": "tools/call", "params": {"name": name, "arguments": arguments or {}}})
    return server.answer(line.encode("utf-8"))["result"]


class Tools(unittest.TestCase):
    def setUp(self):
        self.server = mcp.Server(str(EXAMPLES))

    def test_the_tools_are_the_six_read_only_ones(self):
        reply = self.server.answer(b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}')
        tools = reply["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["plans_describe", "plans_find", "plans_gaps", "plans_get", "plans_list", "plans_phase", "plans_plan"])
        for tool in tools:
            self.assertEqual(tool["annotations"], {"readOnlyHint": True, "openWorldHint": False})
            self.assertFalse(set(tool["inputSchema"]["properties"]) & {"by", "date", "reason", "name", "decision", "data", "context"})

    def test_no_tool_records_a_decision_an_outcome_or_an_item(self):
        names = {t["name"] for t in mcp.TOOL_LIST}
        self.assertFalse({n for n in names if any(w in n for w in ("add", "approve", "reject", "decide", "record"))})
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "plans_approve", "arguments": {}}})
        self.assertIn("error", self.server.answer(line.encode("utf-8")))

    def test_get_list_find_gaps_plan(self):
        got = call(self.server, "plans_get", {"id": "PLN-0004", "as_of": "2026-06-01"})
        self.assertFalse(got["isError"])
        self.assertEqual(got["structuredContent"]["data"]["state"], "blocked")
        listed = call(self.server, "plans_list", {"state": "done-stated"})
        self.assertEqual([r["id"] for r in listed["structuredContent"]["data"]["items"]], ["PLN-0009"])
        found = call(self.server, "plans_find", {"query": "dashboard"})
        self.assertEqual(len(found["structuredContent"]["data"]["items"]), 3)
        gaps = call(self.server, "plans_gaps", {"as_of": "2026-06-01"})
        self.assertFalse(gaps["isError"])
        plan = call(self.server, "plans_plan", {"as_of": "2026-06-01"})
        self.assertEqual(plan["structuredContent"]["data"]["schema"], "plans-plan/1")
        self.assertIn("3×4 + 2×5 − 1×2 = 20", plan["content"][0]["text"])

    def test_bad_arguments_are_refused_not_crashed(self):
        for name, arguments in (("plans_get", {}), ("plans_get", {"id": 5}), ("plans_get", {"id": "PLN-0001", "by": "x"}),
                                ("plans_list", {"limit": 0}), ("plans_plan", {"criteria": "CRT-0099"}), ("plans_gaps", {"as_of": "June"}),
                                ("plans_get", {"id": "PLN-9999"})):
            with self.subTest(name=name, arguments=arguments):
                result = call(self.server, name, arguments)
                self.assertTrue(result["isError"])
                self.assertNotIn("Traceback", json.dumps(result))

    def test_the_text_is_capped_and_the_rate_is_600_a_minute(self):
        root = tmp(self)
        put(root, item(1, gap_notes=["x" * 1000] * 100, defaults=["y" * 1000] * 100))
        reply = call(mcp.Server(str(root)), "plans_get", {"id": "PLN-0001"})
        self.assertLessEqual(len(reply["content"][0]["text"]), mcp.TEXT_CAP + 200)
        now = [0.0]
        server = mcp.Server(str(EXAMPLES), clock=lambda: now[0], rate=3)
        results = [call(server, "plans_describe") for _ in range(4)]
        self.assertEqual([bool(r.get("isError")) for r in results], [False, False, False, True])
        self.assertEqual(results[3]["structuredContent"]["error"]["code"], "rate-limited")
        now[0] = 61.0
        self.assertFalse(call(server, "plans_describe").get("isError"))
        self.assertEqual((mcp.RATE_CALLS, mcp.MESSAGE_CAP, mcp.TEXT_CAP), (600, 1_000_000, 60_000))

    def test_garbage_lines_never_crash(self):
        for line in (b"nonsense", b"[]", b'{"jsonrpc":"2.0","id":1,"method":5}',
                     b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"plans_get","arguments":[]}}'):
            self.assertIsNotNone(self.server.answer(line))


if __name__ == "__main__":
    unittest.main()
