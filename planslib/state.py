"""Computed state, flags, trust, standing and gaps (design 4, 5): derived on every read from the records present, never read
from a file.

A hand-edited record cannot raise a state: only the stored records of the four kinds, and the hash of a record, decide it.
`derive` has no clock, no environment and writes nothing; the `--as-of` date is the only date it knows. A cycle (in `waits_for`
or `replaces`) is noted, never a crash.
"""

import re

from . import text
from .model import DECISION_WORDS, FLAGS, GAP, NOTES, RECORD_KINDS


OBJECTIVE = re.compile(r"goals:(OBJ-[0-9]{4,})")


def objectives(fields):
    """The objectives an item aligns to, each once: `goals:OBJ-NNNN` entries only (an authority or any other entry is not one)."""
    return list(dict.fromkeys(m.group(1) for entry in fields["aligns"] for m in [OBJECTIVE.fullmatch(entry)] if m))


def _number(ident):
    return int(ident.rsplit("-", 1)[1])


def cycles(edges):
    """The groups of IDs that lie on a cycle of {id: [ids it points at]} (a strongly connected group of two or more, or an
    ID that points at itself), each sorted, in order of their first ID. Iterative: no input makes it recurse."""
    index, low, on, stack, found, counter = {}, {}, set(), [], [], [0]
    for start in sorted(edges, key=_number):
        if start in index:
            continue
        work = [(start, iter(sorted((e for e in edges.get(start, ()) if e in edges), key=_number)))]
        index[start] = low[start] = counter[0]
        counter[0] += 1
        stack.append(start)
        on.add(start)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter[0]
                    counter[0] += 1
                    stack.append(child)
                    on.add(child)
                    work.append((child, iter(sorted((e for e in edges.get(child, ()) if e in edges), key=_number))))
                    advanced = True
                    break
                if child in on:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                group = []
                while True:
                    member = stack.pop()
                    on.discard(member)
                    group.append(member)
                    if member == node:
                        break
                if len(group) > 1 or node in edges.get(node, ()):
                    found.append(sorted(group, key=_number))
    return sorted(found, key=lambda g: _number(g[0]))


class Derived:
    def __init__(self, store, as_of=None):
        self.store, self.as_of = store, as_of
        self.notes = []
        self.superseded = set()
        self.replaced_by = {}      # superseded record ID -> [the IDs that replace it]
        self.standing = {}         # outcome, decision or criteria ID -> its standing (model.STANDINGS)
        self.winner = {}           # item ID -> the decision that counts
        self.done = {}             # item ID -> the outcome that counts (the latest one that is not stale)
        self.state = {}            # item ID -> its state
        self.waiting = {}          # item ID -> the IDs it waits for that are not done-stated
        self.in_cycle = set()
        self.plan_decisions = []   # decisions on a printed plan: standing `of-a-plan`
        self._decisions = {}       # item ID -> [decision IDs that name it]
        self._outcomes = {}        # item ID -> [outcome IDs that name it]

    # ---- reads ---------------------------------------------------------------------------------------------------------

    def stale_decisions(self, ident):
        return [d for d in self._decisions.get(ident, []) if self.standing[d] == "stale"]

    def decisions_of(self, ident):
        return list(self._decisions.get(ident, []))

    def outcomes_of(self, ident):
        return list(self._outcomes.get(ident, []))

    def trust(self, record):
        """The trust word (design 5): only what the records say. Nothing is above `drafted` here: `reviewed` and `tested` wait
        for an authenticated record from the host, which a file cannot be."""
        f = record.fields
        if record.kind == "item":
            empty = not (f["title"] or f["links"] or f["aligns"] or f["owner"] or f["question"] or f["source"])
        elif record.kind == "outcome":
            empty = not (f["item"] or f["by"] or f["evidence"])
        else:
            empty = False
        return "skeleton" if empty else "drafted"

    def flags(self, record):
        """The flags beside the state: `overdue` only against an --as-of date, never without one."""
        if record.kind != "item":
            return []
        f, out, state = record.fields, [], self.state.get(record.id)
        if self.as_of is not None and f["due"] and f["due"] < self.as_of and state in ("planned", "blocked"):
            out.append("overdue")
        best = self.winner.get(record.id)
        if best is not None and state != "superseded":
            if best.fields["decision"] == "approve":
                out.append("approved-stated")
        return [flag for flag in FLAGS if flag in out]

    def blocked_reason(self, ident):
        """The line that says the outcome that counts blocks the item (a `blocked` outcome, or a word not in the list read as
        `blocked`), or None."""
        best = self.done.get(ident)
        if best is not None and best.fields["outcome"] not in ("done", "dropped") and self.state.get(ident) == "blocked":
            return f"{best.id} says blocked (stated: a claim written in a file)"
        return None

    def gaps(self, record, middle=()):
        """The gaps of a record that the records present show, each in the design's exact wording; none for a superseded one.
        The order is the design's (4): what the fields lack, then `middle` (the notes stored on the record, which the caller
        owns), then a `waits_for` that is not stored and the overdue line."""
        if record.id in self.superseded:
            return []
        f, store, out = record.fields, self.store, []
        if record.kind == "item":
            if not objectives(f):
                out.append(GAP["no_aligns"])
            if not f["owner"]:
                out.append(GAP["no_owner"])
            if not f["due"]:
                out.append(GAP["no_due"])
            if f["kind"] == "collection":
                for key, wording in (("question", "no_question"), ("source", "no_source"), ("collector", "no_collector"),
                                     ("collect_by", "no_collect_by")):
                    if not f[key]:
                        out.append(GAP[wording])
            out += [m for m in middle if m not in out]
            for ident in f["waits_for"]:
                if ident not in store.records["item"]:
                    out.append(GAP["waits_missing"].format(x=ident))
            if "overdue" in self.flags(record):
                out.append(GAP["overdue"].format(a=record.id, d=f["due"], e=self.as_of))
        else:
            out += middle
            if record.kind == "outcome" and f["item"] is not None and f["item"] not in store.records["item"]:
                out.append(GAP["dangling"].format(what="outcome", kind="item", x=f["item"]))
        return out


def derive(store, as_of=None):
    d = Derived(store, as_of)
    for kind in RECORD_KINDS:
        records = store.records[kind]
        edges = {}
        for record in store.ordered(kind):
            replaced = record.fields["replaces"]
            if replaced is None:
                continue
            if replaced == record.id:
                d.notes.append(f"{record.id} names itself in replaces")
            elif replaced not in records:
                d.notes.append(f"{record.id} replaces {replaced}, which is not stored")
            else:
                d.superseded.add(replaced)
                d.replaced_by.setdefault(replaced, []).append(record.id)
                edges[record.id] = [replaced]
        for group in cycles(edges):
            d.notes.append(f"replaces cycle: {', '.join(group)}")
    for record in store.ordered("criteria"):
        d.standing[record.id] = "superseded" if record.id in d.superseded else "current"
    # outcomes: bound to the item's current hash; the latest one that counts wins, whatever its word
    valid = {}
    for record in store.ordered("outcome"):
        f = record.fields
        target = store.records["item"].get(f["item"]) if f["item"] else None
        if target is None:
            d.standing[record.id] = "orphan"
            continue
        d._outcomes.setdefault(target.id, []).append(record.id)
        if record.id in d.superseded or target.id in d.superseded:
            d.standing[record.id] = "superseded"
        elif f["item_sha256"] != target.sha256:
            d.standing[record.id] = "stale"
        else:
            d.standing[record.id] = "outweighed"
            valid.setdefault(target.id, []).append(record)
    for ident, found in valid.items():
        best = max(found, key=lambda r: (r.fields["date"] or "", r.number))
        d.done[ident] = best
        d.standing[best.id] = "counts"
    # decisions: on one item, or on a printed plan (a 64-hex hash)
    valid = {}
    for record in store.ordered("decision"):
        f = record.fields
        named = f["target"]
        if len(named) == 64 and all(c in "0123456789abcdef" for c in named):
            d.standing[record.id] = "of-a-plan"
            d.plan_decisions.append(record)
            continue
        target = store.records["item"].get(named)
        if target is None:
            d.standing[record.id] = "orphan"
            shown = named if text.TOKEN.fullmatch(named) and len(named) < 30 else "a record"
            d.notes.append(f"{record.id} names {shown}, which is not a stored item that can be decided")
            continue
        d._decisions.setdefault(named, []).append(record.id)
        if named in d.superseded:
            d.standing[record.id] = "superseded"
        elif f["decision"] not in DECISION_WORDS:
            d.standing[record.id] = "unrecognised"
        elif f["target_sha256"] != target.sha256:
            d.standing[record.id] = "stale"
        else:
            d.standing[record.id] = "outweighed"
            valid.setdefault(named, []).append(record)
    for ident, found in valid.items():
        best = max(found, key=lambda r: (r.fields["date"], r.number))
        d.winner[ident] = best
        d.standing[best.id] = "counts"
    # the state: replaced, done, dropped; then waiting for an item that is not done
    items = store.records["item"]
    for record in store.ordered("item"):
        outcome = d.done.get(record.id)
        if record.id in d.superseded:
            d.state[record.id] = "superseded"
        elif outcome is not None and outcome.fields["outcome"] in ("done", "dropped"):
            d.state[record.id] = "done-stated" if outcome.fields["outcome"] == "done" else "dropped-stated"
        else:
            d.state[record.id] = None
    edges = {r.id: [w for w in r.fields["waits_for"] if w in items] for r in store.ordered("item")
             if r.id not in d.superseded}
    for group in cycles(edges):
        d.notes.append(f"waits_for cycle: {', '.join(group)}")
        d.in_cycle.update(group)
    for record in store.ordered("item"):
        if d.state[record.id] is not None:
            continue
        waits = [w for w in record.fields["waits_for"] if d.state.get(w) != "done-stated"]
        d.waiting[record.id] = waits
        outcome = d.done.get(record.id)
        d.state[record.id] = "blocked" if waits or outcome is not None else "planned"
    return d
