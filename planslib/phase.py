"""`plans phase`: the phase-document contract (family contract part 17, revision 6, patch 1) applied to PLANS.

PLANS is third in the main loop, after Strat2Task and GOALS. It is handed the goals and turns them into a course of action: one
`step` for each library item that serves a goal (found by EXACT matching of the goal's `concerns` against the catalogue snapshots
handed in), a `collection` for each kind of data PATH can reach, and a `limit` for each limit in force. What it cannot ground it
lists as a gap, and it still plans the rest. docs/phase-spec.md is the specification; docs/notes.md says where the contract or the
spec was silent, and what was settled.

The items:

    step        STEP-nnnn  one thing to do toward one goal, by one library item. The same step while it serves the same goal by the
                           same library item: the ID is kept across cycles. A goal that carries a measure also has a step that records it.
    collection  COL-nnnn   a question to answer from a source: for a kind of data a goal names and PATH can reach
    limit       LIM-nnnn   a limit or consideration in force: a cap, an exclusion, an order, a wait, the kinds of data on hand

An outcome never edits a step: it is laid `beside` it. Nothing is invented: a step's words are the catalogue's title for the item.
"""

import re

from . import __version__, ask as askmod, phasereg, rank
from .model import DEFAULT_CRITERIA
from .spine import inputs, phasedoc, records
from .spine.canon import sha256
from .spine.text import TOKEN as PLAIN, one_line

TOKEN = "plans"
STEP, COLLECTION, LIMIT = "step", "collection", "limit"
PREFIX = {STEP: "STEP", COLLECTION: "COL", LIMIT: "LIM"}
LIMITS_SCHEMA, CRITERIA_SCHEMA, LEDGER_SCHEMA, ITEM_SCHEMA = "plans-limits/1", "plans-criteria/1", "eval-ledger/1", "plans-item/1"
LOOP = ("hunt", "clear", "harden", "assess")
EVAL = "eval"
REF = re.compile(r"([a-z][a-z0-9]{1,15}):([A-Za-z0-9][A-Za-z0-9._:@-]{0,99})")
NUMBER = re.compile(r"[A-Z]+-([0-9]{4,})")
GOAL_ID = re.compile(r"GOAL-[A-Za-z0-9._:@-]{1,90}")
LIMIT_KEYS = {"schema", "id", "have", "max_steps_per_goal", "exclude", "waits", "order", "rank"}
HEADING_CAP = phasedoc.GROUP_CAP
LIMITS_HEADING = "Limits in force"
QUESTION_ID = "ASK-path-{type}"
CAP_WORDS = "At most {n} steps of a goal are planned at a time; the rest wait."
DONE_LANE = "Already done by record"                     # D6, E6: where a step is listed when the latest record about it says done or done-differently
NA_LANE = "Not applicable by record"                     # E6: and where it is when the latest record says not-applicable: no work is owed
LANE_OF = {"done": DONE_LANE, "done-differently": DONE_LANE, "not-applicable": NA_LANE}      # `partly` and `not-done`: work remains, no lane
NO_GOAL_HEADING = "Not aligned to a goal"
NO_TASK = "no task names it"
NO_ROLE_GAP = "hand in the Strat2Task document to see which role does each step"
BAD_CATALOGUE = "a catalogue whose hash is not the hash of its content, or that holds no library or no items or no hash: it is not used"
HAND = "hand-written"
LESSON_FROM = "lesson"
TASK_ID = re.compile(r"T-[0-9]{2,}")
PLAN_ID = re.compile(r"PLN-[0-9]{4,}")
ALSO = "Also about this item"                       # revision 6: the `beside` label of a row that shares its item with another
SAME_ITEM = "these concern {} and may not all be wanted"
SAME_CLOSES = "decide which of them is wanted; deciding one does not decide the other"
LESSON = "lesson:"                                     # the detail of an item that came from a lesson addressed to this module (E1)
WAIT_WORDS = re.compile(r"Add to the prerequisites of ([^\s:]+): (.+)", re.S)       # what LEARN writes for an issue of kind `missing`
BEFORE_WORDS = re.compile(r"Plan first, before ([^\s:]+): (.+)", re.S)              # ... for an issue of kind `blocked`
STEP_REF = re.compile(r"STEP-[0-9]{4,}")
OWNER = "owner:"                                       # the detail of a limit that came from a line of the owner's text


class PhaseError(Exception):
    """A bad argument: exit 2, with a plain message."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class Options:
    """What the command line says besides the inputs. `arguments` is what goes in the document's `arguments` (C15)."""

    def __init__(self, have=(), ask=None, incorporate=(), supersede=None, criteria=None, asker=None, ask_path=None):
        self.have, self.ask = list(have), ask
        self.incorporate, self.supersede, self.criteria = list(incorporate), supersede, criteria
        self.asker = asker or askmod.ask
        self.ask_path = ask_path or {}

    def arguments(self, names):
        """The module's arguments that changed what the document says, as the contract's `arguments` wants them (file NAMES only)."""
        out = {}
        if self.have:
            out["have"] = sorted(set(self.have))
        if self.criteria:
            out["criteria"] = self.criteria
        if names.get("incorporate"):
            out["incorporate"] = sorted(names["incorporate"])
        if names.get("supersede"):
            out["supersede"] = names["supersede"]
        return out


def clip(value, cap):
    line = one_line(value, 10 ** 6)[0]
    return line if len(line) <= cap else line[:cap - 3] + "..."


def some(ids, shown=4):
    ids = list(ids)
    return ", ".join(ids[:shown]) + (f" and {len(ids) - shown} more" if len(ids) > shown else "")


def plural(n, one, many=None):
    return f"{n} {one}" if n == 1 else f"{n} {many or one + 's'}"


def goal_of(item):
    """The goal a step or a collection serves: the goal its `rests_on` names (a goal ID of GOALS's shape), else the `Goal` row an earlier
    revision showed, else None (a hand-written step aligned to no goal)."""
    for row in item.get("rests_on", []) if isinstance(item.get("rests_on"), list) else []:
        if isinstance(row, dict) and isinstance(row.get("id"), str) and GOAL_ID.fullmatch(row["id"]):
            return row["id"]
    for row in item.get("shown", []) if isinstance(item.get("shown"), list) else []:
        if isinstance(row, dict) and row.get("label") == "Goal" and isinstance(row.get("text"), str):
            return row["text"]
    return None


def was_rejected(item):
    """Whether a retired step was retired by a person's rejection: the decision is laid beside it (`Decision`, `rejected`), so the next
    cycle knows, and a changed GOALS document alone does not bring it back."""
    return any(isinstance(r, dict) and r.get("label") == "Decision" and str(r.get("text", "")).startswith("rejected")
               for r in item.get("beside", []) if isinstance(item.get("beside"), list))


def module_name(token):
    found = phasereg.default().find(token)
    return found["name"] if found else str(token).upper()


def library_of(word):
    found = phasereg.default().find(word) if isinstance(word, str) else None
    return found["token"] if found else None


def number_of(ident):
    found = NUMBER.fullmatch(ident) if isinstance(ident, str) else None
    return int(found.group(1)) if found else 0


def loop_index(token):
    return LOOP.index(token) if token in LOOP else (len(LOOP) if token != EVAL else len(LOOP) + 1)


class Ctx:
    """What one run collects."""

    def __init__(self):
        self.unused, self.gaps, self.assumed, self.read, self.cuts = [], {}, {}, [], set()
        self.like = {}                                 # a gap that many items share: (key, closes, for, many) -> {the item: its gap}

    def skip(self, inp, why, fault=False, role=None, noun=None):
        """An input set aside. `noun` says what several of them are (`outcomes`): rows set aside for the same reason become ONE row (E5)."""
        row = {"name": inp.rel, "why": why, "fault": fault}
        if role:
            row["role"] = role
        if noun:
            row["noun"] = noun
        self.unused.append(row)

    def gap(self, ident, text, closes, whom, question=None, carried=False, like=None, items=None):
        """A gap. `like=(key, item, many)` says it is the same gap for other items too (a goal with no measure): where two or more are made
        they are ONE gap `GAP-<key>` with `items`, in the words `many` (E5 (b)); one alone keeps its own ID and its own words."""
        row = {"id": ident[:99], "text": clip(text, 250), "closes": clip(closes, 160), "for": whom}
        if question:
            row["question"] = question
        if carried:
            row["carried"] = True
        if items:
            row["items"] = sorted(items)
        if like:
            self.like.setdefault((like[0], row["closes"], whom, like[2]), {})[like[1]] = row
        self.gaps.setdefault(row["id"], row)

    def merged_gaps(self):
        """The gaps, those that say the same thing about several items made one (E5 (b))."""
        gaps = dict(self.gaps)
        for (key, closes, whom, many), rows in self.like.items():
            if len(rows) < 2:
                continue
            for row in rows.values():
                gaps.pop(row["id"], None)
            merged = {"id": f"GAP-{key}", "text": clip(many, 250), "closes": closes, "for": whom, "items": sorted(rows)}
            if any(r.get("carried") for r in rows.values()):
                merged["carried"] = True
            gaps.setdefault(merged["id"], merged)
        return gaps

    def assume(self, ident, text, stands_for):
        self.assumed.setdefault(ident[:99], {"id": ident[:99], "text": clip(text, 300), "stands_for": clip(stands_for, 100)})

    def text(self, value, name, cap=200):
        line, cut = one_line(value, cap)
        if cut:
            self.cuts.add(name)
        return line

    def one_row_for_noise(self, rows):
        """E5 (a): rows set aside for the same reason (two or more, each with a `noun` and no role) are ONE row
        `{name, why, fault, count, names}`; `names` is the first five, sorted. A row with no noun stays as it is."""
        by, out = {}, []
        for row in rows:
            if row.get("noun") and not row.get("role"):
                by.setdefault((row["why"], row["fault"], row["noun"]), []).append(row["name"])
            else:
                out.append({k: v for k, v in row.items() if k != "noun"})
        for (why, fault, noun), names in by.items():
            names = sorted(names)
            if len(names) == 1:
                out.append({"name": names[0], "why": why, "fault": fault})
            else:
                out.append({"name": f"{len(names)} {noun}", "why": why, "fault": fault, "count": len(names), "names": names[:phasedoc.NAMES_SHOWN]})
        return out


def cause(kind, inp=None, ident=None, name=None):
    row = {"kind": kind}
    if inp is not None:
        row["input"] = inp.sha256
    if ident is not None:
        row["id"] = ident
    if name is not None:
        row["name"] = name if name else inp.name
    return row


def upstream(inp, ident):
    return {"kind": "upstream-item", "input": inp.sha256, "id": ident, "name": inp.name}


def catalogue_cause(inp):
    """A change caused by a catalogue snapshot: a `record` cause with no ID (a catalogue has none of its own: 17.5)."""
    return {"kind": "record", "input": inp.sha256, "name": inp.name}


def record_cause(inp, rec, kind="record"):
    row = {"kind": kind, "input": inp.sha256, "name": inp.name}
    if isinstance(rec, dict) and isinstance(rec.get("id"), str):
        row["id"] = rec["id"]
    return row


# ---------------------------------------------------------------- what is read

def heading_of(text, ident):
    """The heading a goal's steps are grouped under: the goal's own words, then its ID in brackets. The contract holds a heading to 60
    characters (17.3), so where the whole does not fit, the period clause GOALS puts first (`By the end of <period>: `) is left to the
    goal's `Period` and the statement after it is cut at a word with `...`; the goal's own text stays whole in GOALS's document, which
    the bracketed ID names."""
    tail = f" [{ident}]"
    room = HEADING_CAP - len(tail)
    words = text or ""
    if len(words) > room and words.startswith("By the end of") and ": " in words:
        words = words.split(": ", 1)[1]
    if len(words) > room:
        cut = words[:max(room - 3, 1)]
        if " " in cut and not words[len(cut)].isspace():
            cut = cut.rsplit(" ", 1)[0]
        words = cut.rstrip(" ,;:") + "..."
    return (words + tail) if words else ident


class Goal:
    def __init__(self, item, doc, ctx):
        self.id, self.state, self.doc = item["id"], item.get("state"), doc
        self.text = ctx.text(item.get("text"), doc.name)
        self.refs, self.paths, self.words, self.dropped, self.bad_paths = [], [], [], 0, []
        entries = item.get("concerns") if isinstance(item.get("concerns"), list) else []
        for entry in sorted({ctx.text(e, doc.name, 100) for e in entries if isinstance(e, str)}):
            if not entry:
                continue
            found = REF.fullmatch(entry)
            if found and found.group(1) == "path":
                (self.paths if askmod.is_type(found.group(2)) else self.bad_paths).append(found.group(2))
            elif found:
                self.refs.append((library_of(found.group(1)) or found.group(1), found.group(2)))
            elif PLAIN.fullmatch(entry) and ":" not in entry:
                self.words.append(entry)
            else:
                self.dropped += 1
        self.refs = sorted(set(self.refs))
        self.concerned = len(entries) > 0
        measure = item.get("measure")
        self.measure = clean_measure(measure, ctx, doc.name)
        shown = {r.get("label"): r.get("text") for r in item.get("shown", []) if isinstance(r, dict)} if isinstance(item.get("shown"), list) else {}
        self.period = shown.get("Period") if isinstance(shown.get("Period"), str) else None
        under = item.get("rests_on") if isinstance(item.get("rests_on"), list) else []
        self.rests = [r for r in under if isinstance(r, dict) and isinstance(r.get("id"), str)]
        self.task_ids = sorted(r["id"] for r in self.rests if TASK_ID.fullmatch(r["id"]))
        self.heading = heading_of(self.text, self.id)
        self.heading_whole = self.heading == f"{self.text} [{self.id}]"


def clean_measure(measure, ctx, name):
    if not isinstance(measure, dict) or not isinstance(measure.get("id"), str) or not PLAIN.fullmatch(measure["id"]):
        return None
    indicator = ctx.text(measure.get("indicator"), name, 150)
    if not indicator:
        return None
    kind = measure.get("kind") if measure.get("kind") in phasedoc.MEASURE_KINDS else None
    target = measure.get("target")
    if isinstance(target, dict):
        target = ({"op": target["op"], "value": target["value"]} if target.get("op") in phasedoc.MEASURE_OPS
                  and isinstance(target.get("value"), int) and not isinstance(target.get("value"), bool) and set(target) == {"op", "value"} else None)
    elif isinstance(target, float) or not (target is None or isinstance(target, (int, bool))):
        target = None
    words = measure.get("target_in_words")
    words = ctx.text(words, name, 150) if isinstance(words, str) and words.strip() else None
    return {"id": measure["id"], "kind": kind, "indicator": indicator, "target": target, "target_in_words": words or None}


class Snap:
    """One library's catalogue snapshot, read as hostile data: its items by ID, with their titles."""

    def __init__(self, inp, ctx):
        value = inp.value
        self.input, self.ok, self.items, self.dupes, self.why = inp, False, {}, set(), None
        library = value.get("library")
        self.library = library_of(library) or library if isinstance(library, str) else None
        body = {k: v for k, v in value.items() if k not in ("content_sha256", "taken")}
        try:
            right = value.get("content_sha256") == sha256(body)
        except (ValueError, RecursionError):
            right = False
        rows = value.get("items")
        if not (isinstance(self.library, str) and PLAIN.fullmatch(self.library) and isinstance(rows, list) and right):
            # a snapshot that says what it is made of and is not (its hash is wrong) is a fault; one that carries no hash at all is only not believed
            self.why = BAD_CATALOGUE
            if "content_sha256" in value:
                ctx.skip(inp, BAD_CATALOGUE, True)
            return
        seen = {}
        for row in rows:
            ident = row.get("id") if isinstance(row, dict) else None
            if not (isinstance(ident, str) and REF.fullmatch("x" + "x:" + ident) and isinstance(row.get("sha256"), str)):
                continue
            if ident in seen:
                self.dupes.add(ident)
            seen[ident] = ctx.text(row.get("title"), inp.name, 150) if isinstance(row.get("title"), str) else ""
        self.items = {k: v for k, v in seen.items() if k not in self.dupes}
        self.ok = True


# ---------------------------------------------------------------- the builder

class Spec:
    """One thing the document will hold, before it has an ID: its key, what it serves and what it came from."""

    def __init__(self, kind, goal, key, token=None, ref=None):
        self.kind, self.goal, self.key, self.token, self.ref = kind, goal, key, token, ref
        self.title = self.role = self.inc_from = self.path_type = self.route = None
        self.roles, self.rests, self.src, self.waits_for = [], [], {}, []
        self.id = self.done = self.deferred = None
        self.beside, self.words = [], []
        self.roles_known = False
        self.links = []
        self.lane = self.lesson = self.before = self.fixed_id = self.who = self.under = None
        self.hand = self.rejected = self.released_from = None
        self.hand_fields = {}
        self.extra_causes = []
        self.latest = self.latest_cause = self.text_override = self.frozen = self.old_id = self.frozen_measure = self.module_text = self.order_text = None
        self.limit_text = self.limit_input = self.limit_rec = None

    def because_of(self, field, *causes):
        self.src.setdefault(field, [])
        for item in causes:
            if item and item not in self.src[field]:
                self.src[field].append(item)

    def rest(self, inp, ident, cs=None, member=None):
        row = {"input": inp.sha256, "id": ident}
        if member:
            row["member"] = member
        if row not in [r for r, _ in self.rests]:
            self.rests.append((row, cs))


class Builder:
    def __init__(self, loaded, case, made_at, opts, bf_extra=(), asked_inputs=()):
        self.loaded, self.case, self.made_at, self.opts = loaded, case, made_at, opts
        self.ctx = Ctx()
        self.used = set()
        self.asked, self.answers, self.answer_inputs = [], [], {}
        self.extra_rows = list(bf_extra)
        self.top = {p: 0 for p in PREFIX.values()}
        self.kept_owner, self.owner_rested, self.twice = [], set(), set()
        self.items_old = {}
        self.proposed = {}
        self.lesson_waits, self.lesson_applied, self.lesson_consumed, self.lessons, self.lesson_pending = {}, {}, set(), [], {}
        self.lesson_why = {}                     # a step -> what changed its order because of a lesson
        self.names = {"incorporate": [], "supersede": None}

    # -- modes
    def modes(self):
        """Revise (its newest earlier document is among the inputs), supersede (--supersede), and incorporate (--incorporate). A plan
        revises one earlier plan or supersedes one, never both, and does not also incorporate the one it revises or supersedes: the
        newest plan among the inputs IS the one a plan revises (17.4), so a plan to incorporate is an older one."""
        inc_hashes = set(self.opts.incorporate)
        every = list(self.loaded.documents_of(TOKEN))
        docs = list(self.loaded.documents_of(TOKEN, exclude=inc_hashes))     # D10: an incorporated plan is read, never revised from
        sup = self.opts.supersede
        by_hash = {i.sha256: (i, d) for i, d in every}
        self.superseded = self.revised = None
        if sup:
            pick = docs[0] if sup is True and docs else by_hash.get(sup) if sup is not True else None
            if pick is None:
                raise PhaseError("--supersede names a plan that is not among the inputs: a plan supersedes an earlier plan of its own")
            self.superseded = pick
            self.names["supersede"] = pick[0].name
        elif docs:
            self.revised = docs[0]
        chosen = self.revised or self.superseded
        if chosen is not None and chosen[0].sha256 in inc_hashes:
            raise PhaseError("a plan revises one earlier plan or supersedes one, never both, and does not also incorporate it")
        self.incorporated = [by_hash[h] for h in sorted(inc_hashes) if h in by_hash]
        for i, _ in docs:
            if chosen is None or i.sha256 != chosen[0].sha256:
                self.ctx.skip(i, "an earlier document of this module", False, role="earlier")
        self.old = (chosen or (None, None))[1]
        self.old_input = (chosen or (None, None))[0]
        self.names["incorporate"] = [i.name for i, _ in self.incorporated]
        if chosen:
            self.used.add(chosen[0].sha256)
        self.old_items = {i["id"]: i for i in self.old["items"]} if self.old else {}

    # -- goals, upstream, catalogues
    def read_upstream(self):
        ctx = self.ctx
        found = self.loaded.documents_of("goals")
        self.goals, self.goal_items, self.goals_input = {}, {}, None
        if found:
            self.goals_input = found[0][0]
            self.used.add(self.goals_input.sha256)
            for inp, _ in found[1:]:
                ctx.skip(inp, "an older document of GOALS: the newest is used", False)
            for item in found[0][1].get("items", []):
                if isinstance(item, dict) and item.get("kind") == "goal" and isinstance(item.get("id"), str) and GOAL_ID.fullmatch(item["id"]):
                    self.goal_items[item["id"]] = item.get("state")
                    if item.get("state") == "current":
                        self.goals[item["id"]] = Goal(item, self.goals_input, ctx)
        self.tasks, self.s2t_input = {}, None
        s2t = self.loaded.documents_of("s2t")
        if s2t:
            self.s2t_input = s2t[0][0]
            for inp, _ in s2t[1:]:
                ctx.skip(inp, "an older document of Strat2Task: the newest is used", False)
            for item in s2t[0][1].get("items", []):
                if isinstance(item, dict) and item.get("kind") == "task" and item.get("state") == "current" and isinstance(item.get("id"), str):
                    self.tasks[item["id"]] = item
        self.snaps, held, self.bad_snaps = {}, {}, {}
        for inp in self.loaded._all():
            if inp.kind == "catalogue":
                snap = Snap(inp, ctx)
                if snap.ok:
                    held.setdefault(snap.library, []).append(snap)
                else:
                    self.bad_snaps[inp.sha256] = inp
        for library, many in held.items():
            if len(many) > 1:
                for snap in many:
                    ctx.skip(snap.input, f"two catalogues of one library were handed in: none is used", False)
            else:
                self.snaps[library] = many[0]
        self.catalogue_inputs = {s.input.sha256 for m in held.values() for s in m}

    # -- limits and criteria
    def read_limits(self):
        ctx = self.ctx
        self.have, self.cap, self.exclude, self.waits, self.order_pref, self.rank_in = set(self.opts.have), None, {}, {}, None, {}
        self.limit_specs = []         # (key, text, input, record)
        self.limits_inputs = []
        for inp, rec in sorted(self.loaded.records(LIMITS_SCHEMA), key=lambda p: p[0].sha256):
            self.limits_inputs.append((inp, rec))
            self.used.add(inp.sha256)
            bad = [k for k in rec if k not in LIMIT_KEYS]
            ident = rec.get("id")
            if not (isinstance(ident, str) and PLAIN.fullmatch(ident)):
                ctx.skip(inp, "a limits record without an id that is a plain token: it is not used", True)
                self.limits_inputs.pop()
                continue
            if bad:
                ctx.skip(inp, "a limits record with a key it does not have: the other keys are used", True)
            for t in rec.get("have", []) if isinstance(rec.get("have"), list) else []:
                if askmod.is_type(t):
                    self.have.add(t)
                    self.limit_specs.append(("have:" + t, f"Kind of data on hand: {t}.", inp, rec))
                else:
                    ctx.skip(inp, "a kind of data on hand that is not a plain type token is left out", True)
            n = rec.get("max_steps_per_goal")
            if isinstance(n, int) and not isinstance(n, bool) and n >= 1:
                if self.cap is None or n < self.cap:
                    self.cap = n
                self.limit_specs.append(("cap", CAP_WORDS.format(n=n), inp, rec))
            elif "max_steps_per_goal" in rec:
                ctx.skip(inp, "a cap that is not a whole number of 1 or more is left out", True)
            for ref in rec.get("exclude", []) if isinstance(rec.get("exclude"), list) else []:
                found = REF.fullmatch(ref) if isinstance(ref, str) else None
                if found:
                    key = (library_of(found.group(1)) or found.group(1), found.group(2))
                    self.exclude[key] = (inp, rec)
                    self.limit_specs.append((f"exclude:{key[0]}:{key[1]}", f"No step for {key[0]}:{key[1]}.", inp, rec))
            for row in rec.get("waits", []) if isinstance(rec.get("waits"), list) else []:
                a = REF.fullmatch(row.get("ref", "")) if isinstance(row, dict) and isinstance(row.get("ref"), str) else None
                b = REF.fullmatch(row.get("for", "")) if isinstance(row, dict) and isinstance(row.get("for"), str) else None
                if a and b:
                    ka, kb = ((library_of(m.group(1)) or m.group(1), m.group(2)) for m in (a, b))
                    self.waits.setdefault(ka, set()).add(kb)
                    self.limit_specs.append((f"wait:{ka[0]}:{ka[1]}>{kb[0]}:{kb[1]}", f"{ka[0]}:{ka[1]} waits for {kb[0]}:{kb[1]}.", inp, rec))
            order = rec.get("order")
            if isinstance(order, list) and order and all(isinstance(t, str) and PLAIN.fullmatch(t) for t in order):
                self.order_pref = list(dict.fromkeys(order))
                self.limit_specs.append(("order", "Libraries in this order: " + ", ".join(self.order_pref) + ".", inp, rec))
            for row in rec.get("rank", []) if isinstance(rec.get("rank"), list) else []:
                if isinstance(row, dict) and isinstance(row.get("goal"), str):
                    vals = {k: row[k] for k in ("impact", "urgency", "effort") if rank.is_input(row.get(k))}
                    self.rank_in[row["goal"]] = (vals, inp, rec)
                    self.limit_specs.append(("rank:" + row["goal"], f"Rank {row['goal']} with " + ", ".join(f"{k} {v}" for k, v in sorted(vals.items())) + ".", inp, rec))
        self.criteria, self.criteria_cause = dict(DEFAULT_CRITERIA), None
        wanted = self.opts.criteria
        crit = [(i, r) for i, r in self.loaded.records(CRITERIA_SCHEMA)]
        for inp, rec in crit:
            if wanted and rec.get("id") == wanted:
                self.used.add(inp.sha256)
                self.criteria_cause = record_cause(inp, rec)
                for key, (lo, hi) in {"w_impact": (0, 10), "w_urgency": (0, 10), "w_effort": (0, 10), "default_impact": (1, 5),
                                      "default_urgency": (1, 5), "default_effort": (1, 5)}.items():
                    if type(rec.get(key)) is int and lo <= rec[key] <= hi:
                        self.criteria[key] = rec[key]
        if wanted and not self.criteria_cause:
            ctx.gap("GAP-criteria", f"the criteria {clip(wanted, 40)} were not handed in, so the shipped defaults rank the goals.",
                    "hand in the plans-criteria/1 record with that id", "hub")
        for inp, rec in crit:
            if inp.sha256 not in self.used:
                ctx.skip(inp, "criteria are used only where --criteria names them", False)

    # -- matching: a goal becomes steps
    def match(self):
        ctx = self.ctx
        self.specs, self.goal_gaps = [], {}
        for gid in sorted(self.goals):
            goal = self.goals[gid]
            have_step = False
            gcause = upstream(self.goals_input, gid)
            for token, ident in goal.refs:
                snap = self.snaps.get(token)
                spec = Spec(STEP, gid, f"{token}:{ident}", token, f"{token}:{ident}")
                if (token, ident) in self.exclude:
                    continue
                if snap is None:
                    bad = [i for i in self.bad_snaps.values() if library_of(i.value.get("library")) in (None, token)] if self.bad_snaps else []

                    ctx.gap(f"GAP-nocat-{token}", f"no catalogue of {token} was handed in" if not bad else
                            f"the catalogue of {token} that was handed in cannot be used: its hash is not the hash of its content, or it holds no items",
                            f"hand in the catalogue snapshot of {token} (its `catalogue --json`)", "hub")
                    continue
                self.used.add(snap.input.sha256)
                if ident in snap.dupes:
                    ctx.gap(f"GAP-dupe-{token}:{ident}", f"{token}:{ident} is held twice in the {token} catalogue: neither is used",
                            f"correct the {token} catalogue, so that {ident} names one item", "person")
                    continue
                if ident not in snap.items:
                    ctx.gap(f"GAP-notin-{token}:{ident}", f"{token}:{ident} is not in the {token} catalogue",
                            f"correct the reference in the goal, or hand in the current {token} catalogue", "person")
                    continue
                spec.title = snap.items[ident]
                spec.words = list(goal.words)
                spec.rest(self.goals_input, gid, gcause)
                spec.rest(snap.input, ident, catalogue_cause(snap.input))
                spec.because_of("text", catalogue_cause(snap.input))
                spec.because_of("concerns", gcause)
                spec.because_of("measure", gcause)
                spec.because_of("group", gcause)
                spec.because_of("because", gcause)
                self._roles(spec, goal)
                self.specs.append(spec)
                have_step = True
            if goal.measure is not None:
                spec = Spec(STEP, gid, "measure:" + goal.measure["id"], EVAL)
                spec.words = list(goal.words)
                spec.rest(self.goals_input, gid, gcause)
                spec.because_of("text", gcause)
                spec.because_of("concerns", gcause)
                spec.because_of("measure", gcause)
                spec.because_of("group", gcause)
                spec.because_of("because", gcause)
                self.specs.append(spec)
                have_step = True
                if goal.measure["target"] is None and not goal.measure["target_in_words"]:
                    ctx.gap(f"GAP-notarget-{gid}", f"goal {gid} has a measure with no target",
                            "state a target for the measure, in Strat2Task", "person",
                            like=("notarget", gid, "goals have a measure with no target"))
            else:
                ctx.gap(f"GAP-nomeasure-{gid}", f"goal {gid} has no measure: no step can show progress on it",
                        "state a measure of effectiveness for the effect, in Strat2Task", "person",
                        like=("nomeasure", gid, "goals have no measure: no step can show progress on them"))
            if not goal.concerned:
                ctx.gap(f"GAP-concerns-{gid}", f"goal {gid} does not say what it concerns",
                        "name what the effect concerns (a library item, or a kind of data), in Strat2Task", "person",
                        like=("concerns", gid, "goals do not say what they concern"))
            elif not goal.refs and not goal.paths:
                ctx.gap(f"GAP-words-{gid}", f"goal {gid} names nothing a catalogue holds",
                        "name a library item (<library>:<id>) the effect concerns, in Strat2Task", "person",
                        like=("words", gid, "goals name nothing a catalogue holds"))
            for bad in goal.bad_paths:
                ctx.gap(f"GAP-pathtype-{gid}", f"goal {gid} names a kind of data that is not a plain type token",
                        "write the kind of data as path:<type> with a plain type", "person")
            if not have_step:
                ctx.gap(f"GAP-nostep-{gid}", f"goal {gid} has no step",
                        "hand in the catalogues of the libraries it names, or name a library item or a measure for it", "person",
                        like=("nostep", gid, "goals have no step"))
            if goal.dropped:
                ctx.assume(f"ASM-concerns-dropped-{gid}", f"{plural(goal.dropped, 'entry', 'entries')} of what goal {gid} concerns "
                           "had neither the shape <library>:<id> nor a plain word and was left out.", "what the goal concerns")
        if self.s2t_input is None and any(s.ref for s in self.specs):
            ctx.gap("GAP-role", f"no Strat2Task document was handed in, so no step says which role does it: {NO_ROLE_GAP}", NO_ROLE_GAP, "person")

    def _roles(self, spec, goal):
        """Who does a step (revision 4): the Role of the task or tasks under the goal's effect whose own `concerns` hold the step's reference
        (the goal's `rests_on` names its tasks); two tasks give both roles, in task ID order; a reference only the effect names has no
        task, and the Role cell says so. Without the Strat2Task document there is no role at all (one gap, made once)."""
        if self.s2t_input is None:
            return
        spec.roles_known = True
        for tid in goal.task_ids:
            task = self.tasks.get(tid)
            if task is None or spec.ref not in (task.get("concerns") if isinstance(task.get("concerns"), list) else []):
                continue
            for row in task.get("shown", []) if isinstance(task.get("shown"), list) else []:
                if isinstance(row, dict) and row.get("label") == "Role" and isinstance(row.get("text"), str):
                    role = self.ctx.text(row["text"], self.s2t_input.name, 80)
                    if role:
                        if role not in spec.roles:
                            spec.roles.append(role)
                        spec.rest(self.s2t_input, tid, upstream(self.s2t_input, tid))
                        spec.because_of("shown:Role", upstream(self.s2t_input, tid))
                        self.used.add(self.s2t_input.sha256)
        if not spec.roles:
            held = next((t for t in goal.task_ids if t in self.tasks), None)
            spec.because_of("shown:Role", upstream(self.s2t_input, held) if held else upstream(self.goals_input, goal.id))

    # -- work a person wrote by hand: PLANS's own `plans-item/1` records
    def hand_written(self):
        """A `plans-item/1` record of kind `work` is a step of its own, marked `From` `hand-written`, ranked with the rest and resting on
        its record (`member` where it is in a folder). It aligns to a goal of this document where its `aligns` names one (`goals:<goal>`);
        otherwise it is listed apart, with a gap. A record with no `id` of the shape `PLN-nnnn` cannot be rested on and is not used."""
        ctx = self.ctx
        parent = {}
        for top in self.loaded.items:
            for child in top.children:
                parent[child.sha256] = top
        for inp, rec in sorted(self.loaded.records(ITEM_SCHEMA), key=lambda p: (p[1].get("id") if isinstance(p[1].get("id"), str) else "", p[0].sha256)):
            ident, title = rec.get("id"), rec.get("title")
            if rec.get("kind") != "work":
                ctx.skip(inp, "a collection record of PLANS: a collection is made from PATH's answer, so this one is not a step", False)
                continue
            if not (isinstance(ident, str) and PLAN_ID.fullmatch(ident) and isinstance(title, str) and title.strip()):
                ctx.skip(inp, "a work record with no id of the shape PLN-nnnn, or no title, cannot be rested on: it is not used", False)
                continue
            holder = parent.get(inp.sha256)
            self.used.add(inp.sha256)
            if holder is not None:
                self.used.add(holder.sha256)
            aligns = rec.get("aligns") if isinstance(rec.get("aligns"), list) else []
            wanted = sorted({e.split(":", 1)[1] for e in aligns if isinstance(e, str) and e.startswith("goals:")})
            goals = [g for g in wanted if g in self.goals]
            links = sorted({e for e in (rec.get("links") if isinstance(rec.get("links"), list) else [])
                            if isinstance(e, str) and REF.fullmatch(e) and library_of(e.split(":", 1)[0])})
            first = library_of(links[0].split(":", 1)[0]) if links else None
            if not goals:
                ctx.gap(f"GAP-aligns-{ident}", f"{ident} aligns to no goal of this document",
                        "name a goal of this document in the record's `aligns` (goals:<goal ID>), or retire the record", "person",
                        like=("aligns", ident, "work records align to no goal of this document"))
            for gid in goals or [None]:
                spec = Spec(STEP, gid, f"item:{ident}", first or TOKEN)
                spec.hand, spec.title, spec.links = rec, ctx.text(title, inp.name, 300), links
                spec.hand_fields = {k: rec.get(k) for k in ("impact", "urgency", "effort", "by_model")}
                spec.rest(inp if holder is None else holder, ident, record_cause(inp, rec), member=inp.sha256 if holder is not None else None)
                if gid is not None:
                    spec.rest(self.goals_input, gid, upstream(self.goals_input, gid))
                for f in ("text", "concerns", "rests_on", "group", "because", "shown:Module", "shown:From"):
                    spec.because_of(f, record_cause(inp, rec))
                if gid is not None:
                    spec.because_of("group", upstream(self.goals_input, gid))
                    spec.because_of("because", upstream(self.goals_input, gid))
                self.specs.append(spec)

    # -- asking PATH
    def explore_of(self, env, have):
        """PATH's `explore` of a handed-in or asked answer when it answers for the kinds of data on hand, else None."""
        if not isinstance(env, dict) or env.get("library") != "path" or env.get("ok") is not True or not isinstance(env.get("data"), dict):
            return None
        ex = env["data"].get("explore")
        if not isinstance(ex, dict) or not isinstance(ex.get("starts"), list):
            return None
        types = sorted({s.get("type") for s in ex["starts"] if isinstance(s, dict) and isinstance(s.get("type"), str)})
        return ex if have and types == sorted(have) else None

    def route_of(self, ex, kind_type):
        """(the entry of the goal, the best route's words or None, the reason or None) for one kind of data in PATH's explore."""
        for entry in ex.get("goals", []) if isinstance(ex.get("goals"), list) else []:
            goal = entry.get("goal") if isinstance(entry, dict) else None
            if isinstance(goal, dict) and goal.get("kind") == "type" and goal.get("type") == kind_type:
                ids = entry.get("routes") if isinstance(entry.get("routes"), list) else []
                route = next((r for r in ex.get("routes", []) if isinstance(r, dict) and ids and r.get("id") == ids[0]), None) \
                    if isinstance(ex.get("routes"), list) else None
                if route is not None:
                    hops = [clip(h.get("pivot"), 60) for h in route.get("hops", []) if isinstance(h, dict) and isinstance(h.get("pivot"), str)] \
                        if isinstance(route.get("hops"), list) else []
                    n = route.get("hop_count") if isinstance(route.get("hop_count"), int) and not isinstance(route.get("hop_count"), bool) else len(hops)
                    if hops:
                        return entry, f"{' > '.join(hops)} ({n} hop{'' if n == 1 else 's'})", None
                reason = clip(entry.get("reason"), 150) if isinstance(entry.get("reason"), str) else "no route was found"
                return entry, None, reason or "no route was found"
        return None, None, None

    def path(self):
        ctx = self.ctx
        types = sorted({t for g in self.goals.values() for t in g.paths})
        have = sorted(self.have)
        self.routes, self.answer_hash, self.answer_names = {}, {}, {}
        answers = [(i, i.value) for i in self.loaded._all() if i.kind == "answer"]
        self.answer_used = set()
        if have and types:
            ctx.assume("ASM-have", "The kinds of data on hand are only those given: " + ", ".join(have) + ".", "the kinds of data on hand")
        for t in types:
            qid = QUESTION_ID.format(type=t)
            self.asked.append({"id": qid, "module": "path", "question": f"From the kinds of data we have ({', '.join(have) or 'none given'}), how is {t} reached?"})
            found = None
            for inp, env in answers:
                ex = self.explore_of(env, have)
                entry = self.route_of(ex, t)[0] if ex else None
                if entry is not None:
                    found = (inp, ex, inp.sha256, inp.name)
                    break
            why = None
            if found is None and self.opts.ask and have:
                data, why = self.opts.asker(self.opts.ask, have, t)
                if data is not None:
                    env = askmod.envelope(data)
                    env["id"] = qid
                    ex = self.explore_of(env, have)
                    if ex is not None and self.route_of(ex, t)[0] is not None:
                        digest = askmod.digest(env)
                        found = (None, ex, digest, qid)
                        self.saved = getattr(self, "saved", {})
                        self.saved[qid] = env
                    else:
                        why = askmod.FIXED["refused"]
            if found is None:
                ctx.gap(f"GAP-path-{t}", "PATH was not asked: hand in its answer, or name its command" if why is None else
                        f"PATH could not be asked: {why}",
                        f"hand in PATH's answer for {t} (a library-answer/1 holding its routes), or name PATH's command (--ask path=COMMAND)"
                        + ("" if have else "; and say which kinds of data are on hand (have, or --have TYPE)"), "path", question=qid)
                if not have:
                    ctx.gap("GAP-have", "no kind of data on hand was given, so PATH cannot be asked where a kind is reached from",
                            "name the kinds of data on hand: `have` in a limits record, or --have TYPE", "person")
                continue
            inp, ex, digest, _ = found
            if inp is not None:
                self.used.add(inp.sha256)
            name = self.answer_names.setdefault(digest, f"answer-{qid}.json")        # D9: an answer is named for its question, asked or handed in
            self.answers.append({"asked": qid, "input": digest})
            self.answer_hash[t] = (digest, name, qid, inp is not None)
            entry, route, reason = self.route_of(ex, t)
            if route:
                self.routes[t] = route
            else:
                ctx.gap(f"GAP-unreach-{t}", f"PATH cannot reach {t}: {reason}", "name another kind of data on hand, or give PATH a source that holds it",
                        "person", carried=True)
        for inp, env in answers:
            if inp.sha256 not in self.used:
                ctx.skip(inp, "an answer of PATH that answers no question of this plan", False)

    def collections(self):
        for gid in sorted(self.goals):
            for t in self.goals[gid].paths:
                if t in self.routes:
                    spec = Spec(COLLECTION, gid, "path:" + t, "path")
                    spec.path_type, spec.route = t, self.routes[t]
                    spec.rest(self.goals_input, gid, upstream(self.goals_input, gid))
                    digest, name, qid, _ = self.answer_hash[t]
                    spec.because_of("text", {"kind": "answer", "input": digest, "id": qid, "name": name})
                    spec.because_of("shown:Route", {"kind": "answer", "input": digest, "id": qid, "name": name})
                    self.specs.append(spec)

    # -- what was handed in about the work: beside, never an edit
    def read_records(self):
        ctx = self.ctx
        self.reg = phasereg.default()
        self.outs, self.issues, self.ledger = [], [], []
        for inp, rec in self.loaded.records(records.OUTCOME):
            found = records.problems(rec, self.reg)
            if found:
                ctx.skip(inp, "the outcome is not whole, so it is not laid beside a step: it goes to EVAL: " + found[0], False, noun="outcomes")
            elif rec["item"]["library"] != TOKEN:
                ctx.skip(inp, "an outcome about an item of another module: it goes to EVAL", False, noun="outcomes")
            else:
                self.outs.append((rec.get("made_at") or "", inp.sha256, inp, rec))
        for inp, rec in self.loaded.records(records.ISSUE):
            found = records.problems(rec, self.reg)
            item = rec.get("item") if isinstance(rec.get("item"), dict) else {}
            if found:
                ctx.skip(inp, "the issue is not whole, so it is not laid beside a step: " + found[0], False, noun="issues")
            elif item.get("library") != TOKEN and rec.get("phase") != TOKEN:
                ctx.skip(inp, "an issue about another module", False, noun="issues")
            else:
                self.issues.append((rec.get("made_at") or "", inp.sha256, inp, rec))
        for inp, rec in self.loaded.records(LEDGER_SCHEMA):
            for row in rec.get("row", []) if isinstance(rec.get("row"), list) else []:
                if isinstance(row, dict) and isinstance(row.get("row"), str) and isinstance(row.get("item"), str):
                    cite = row["row"] + (f"#{row['key']}" if isinstance(row.get("key"), str) and row["key"] else "")
                    self.ledger.append((inp, cite, row))
        self.outs.sort(key=lambda p: p[:2])
        self.issues.sort(key=lambda p: p[:2])

    def attach(self, specs):
        """The `beside` rows of each step, and whether the latest record about it says it is done."""
        by_id = {s.id: s for s in specs if s.kind == STEP}
        for _, _, inp, rec in self.outs:
            spec = by_id.get(rec["item"]["id"])
            if spec is None:
                continue
            what = rec["result"] + (": " + rec["what"] if rec.get("what") else "")
            row = {"label": "Outcome", "text": clip(what, 380), "input": inp.sha256}
            if isinstance(rec.get("id"), str):
                row["id"] = rec["id"]
            spec.beside.append(row)
            spec.latest = rec["result"]
            spec.latest_cause = record_cause(inp, rec, "outcome")
            self.used.add(inp.sha256)
        for _, _, inp, rec in self.issues:
            item = rec.get("item") if isinstance(rec.get("item"), dict) else {}
            spec = by_id.get(item.get("id"))
            if spec is None:
                continue
            row = {"label": "Issue", "text": clip(f"{rec['kind']}: {rec['what']}", 380), "input": inp.sha256}
            if isinstance(rec.get("id"), str):
                row["id"] = rec["id"]
            spec.beside.append(row)
            self.used.add(inp.sha256)
        for inp, cite, row in self.ledger:
            for spec in by_id.values():
                measure = self.goals[spec.goal].measure if spec.goal in self.goals else None
                if row["item"] == spec.id or (spec.key.startswith("measure:") and measure and row["item"] == measure["id"]):
                    score = row.get("score")
                    if isinstance(score, (str, int)) and not isinstance(score, bool):
                        about, shown = "step", str(score)   # the step's own score and its measure's are two rows: the label says whose, and is always plain (a label holds 40 characters)
                        if row["item"] != spec.id:
                            about, shown = "measure", f"{measure['id']}: {score}"       # the measure's id starts the text, however long it is
                        spec.beside.append({"label": f"Scored ({about})", "text": clip(shown, 380), "input": inp.sha256, "id": cite})
                        self.used.add(inp.sha256)
        for spec in specs:
            if spec.kind == STEP and spec.goal in self.goals:
                for t in self.goals[spec.goal].paths:
                    if t in self.routes:
                        digest = self.answer_hash[t][0]
                        spec.beside.append({"label": "Route", "text": clip(f"{t}: {self.routes[t]}", 380), "input": digest})
                        spec.because_of("beside", {"kind": "answer", "input": digest, "id": self.answer_hash[t][2], "name": self.answer_hash[t][1]})
        for inp, cite, row in self.ledger:
            if inp.sha256 not in self.used:
                self.ctx.skip(inp, "an EVAL ledger with no row about a step of this plan: it goes to EVAL", False, noun="ledgers")
        for _, _, inp, rec in self.outs:
            if inp.sha256 not in self.used:
                self.ctx.skip(inp, "an outcome for no step of this plan: it goes to EVAL", False, noun="outcomes")
        for _, _, inp, rec in self.issues:
            if inp.sha256 not in self.used:
                self.ctx.skip(inp, "an issue about no step of this plan", False, noun="issues")

    # -- incorporate: another plan's steps that still serve a goal of this period
    def incorporate(self):
        self.taken_in, self.left_why = [], {}
        by_key = {(s.goal, s.key): s for s in self.specs if s.kind == STEP}
        for inp, doc in self.incorporated:
            took = 0
            self.used.add(inp.sha256)                 # D10: an incorporated plan is built from; it is never `unused`
            for item in doc.get("items", []):
                if not (isinstance(item, dict) and item.get("kind") == STEP and item.get("state") == "current" and isinstance(item.get("detail"), str)):
                    continue
                shown = {r.get("label"): r.get("text") for r in item.get("shown", []) if isinstance(r, dict)}
                gid, key = goal_of(item), item["detail"]
                token = key.split(":", 1)[0] if ":" in key else None
                why = None
                if gid not in self.goals:
                    why = "serves-no-goal"
                elif any(r["item"]["id"] == item["id"] and r["item"].get("sha256") == item.get("sha256") and r["result"] in LANE_OF
                         for _, _, _, r in self.outs):
                    why = "done-by-record"
                elif token and token not in ("measure", "item") and token in self.snaps and key.split(":", 1)[1] not in self.snaps[token].items:
                    why = "no-longer-in-the-catalogue"
                if why:
                    self.left_why[(inp.sha256, item["id"])] = why
                    continue
                took += 1
                spec = by_key.get((gid, key))
                if spec is None:
                    spec = Spec(STEP, gid, key, token if token not in ("measure", "item") else EVAL if token == "measure" else TOKEN,
                                key if token not in ("measure", "item") else None)
                    spec.text_override = item["text"]
                    spec.roles = [t for t in (shown.get("Role") or "").split("; ") if t and t != NO_TASK]
                    spec.roles_known = NO_TASK in (shown.get("Role") or "")
                    spec.words = [c for c in item.get("concerns", []) if c != key and ":" not in c] if isinstance(item.get("concerns"), list) else []
                    spec.frozen_measure = item.get("measure")
                    spec.rest(self.goals_input, gid, upstream(self.goals_input, gid))
                    spec.module_text = shown.get("Module")
                    for f in ("text", "concerns", "measure", "shown:Role", "shown:Module", "group", "because"):
                        spec.because_of(f, upstream(inp, item["id"]))
                    self.specs.append(spec)
                    by_key[(gid, key)] = spec
                spec.inc_from = inp
                spec.rest(inp, item["id"], upstream(inp, item["id"]))
                spec.because_of("shown:From", upstream(inp, item["id"]))
                spec.because_of("rests_on", upstream(inp, item["id"]))
            self.taken_in.append((inp, doc, took))

    def not_taken_in(self, final):
        """D10: for each incorporated plan, every current item of it that nothing in this document rests on, with its old text and why."""
        rested = {(r["input"], r["id"]) for item in final.values() for r in item["rests_on"]}
        rows = []
        for inp, doc, _ in self.taken_in:
            for item in doc.get("items", []):
                if not isinstance(item, dict) or item.get("state") != "current" or item.get("legend") or (inp.sha256, item.get("id")) in rested:
                    continue
                rows.append({"from": inp.sha256, "item": item["id"], "text": item["text"],
                             "why": self.left_why.get((inp.sha256, item["id"])) or "not-re-derived"})
        return sorted(rows, key=lambda r: (r["from"], r["item"]))

    # -- the numbers and the order
    def key_of(self, item):
        d = item.get("detail")
        if not isinstance(d, str) or not isinstance(item.get("kind"), str):
            return None
        if item["kind"] == LIMIT:
            return (None, d)
        if item["kind"] in (STEP, COLLECTION):
            return (goal_of(item), d) if goal_of(item) is not None or d.startswith("item:") else None
        return None

    def read_released(self):
        """The retired steps that a person's decision rejected, and those a later decision of a person lets go: an accept that is the LAST
        decision handed in about the item. Only these; a changed GOALS document does not (it is said in an assumption)."""
        self.released = {}
        mine = {i["id"]: i for i in self.old_items.values() if i["kind"] == STEP and i.get("state") == "retired" and was_rejected(i)}
        if not mine:
            return
        last = {}
        for inp, rec in self.loaded.records(records.DECISION):
            if records.problems(rec, phasereg.default()) or library_of(rec["about"]["library"]) != TOKEN:
                continue
            item = mine.get(rec["about"]["item"])
            if item is None or not self.counted(rec, item["id"], None)[0]:
                continue
            if item is None or rec["about"]["item_sha256"] != item["sha256"]:
                continue
            key = (rec["made_at"], inp.sha256)
            if item["id"] not in last or key > last[item["id"]][0]:
                last[item["id"]] = (key, inp, rec)
        for ident, (_, inp, rec) in last.items():
            if rec["decision"] == "accept":
                self.released[ident] = (inp, rec)

    def assign_ids(self, specs):
        index, rejected = {}, {}
        for item in self.old_items.values():
            k = self.key_of(item)
            if k and item.get("state") != "retired":
                index[k] = item["id"]
            elif k and item["kind"] == STEP and was_rejected(item):
                rejected[k] = item
        top = self.top
        self.decided_again = {}
        for spec in sorted(specs, key=lambda s: (s.kind, s.goal or "", s.key)):
            k = (spec.goal if spec.kind != LIMIT else None, spec.key)
            spec.old_id = index.pop(k, None)
            if spec.fixed_id:
                spec.old_id = spec.fixed_id              # a lesson's item keeps the ID its proposal had
            was = rejected.get(k) if spec.old_id is None and spec.kind == STEP else None
            if was is not None and was["id"] not in self.released and was["text"] == self.step_text(spec):
                spec.rejected, spec.old_id = was, was["id"]               # a step a person rejected stays rejected, under its own ID
            elif was is not None and was["id"] in self.released:
                self.decided_again[was["id"]] = self.released[was["id"]]
            if spec.old_id:
                spec.id = spec.old_id
            else:
                prefix = PREFIX[spec.kind]
                top[prefix] += 1
                spec.id = f"{prefix}-{top[prefix]:04d}"
                if was is not None and was["id"] in self.released:
                    spec.released_from = was["id"]
            if self.superseded and spec.old_id and not spec.rejected:
                spec.rest(self.old_input, spec.old_id, None)

    def goal_inputs(self, gid):
        vals, inp, rec = self.rank_in.get(gid, ({}, None, None))
        return rank.Inputs(self.criteria, vals, False)

    def order_goal(self, steps):
        pref = self.order_pref or list(LOOP)

        refs = {s.id: (s.token, s.ref.split(":", 1)[1]) for s in steps if s.ref}
        ids = {s.id for s in steps}
        for s in steps:
            s.waits_for = sorted({o.id for o in steps if o is not s and o.ref and (o.token, o.ref.split(":", 1)[1]) in self.waits.get(refs.get(s.id), set())}
                                 | {o.id for o in steps if o.before == s.id}                          # a step a lesson plans first, before this one
                                 | {w for w in self.lesson_waits.get(s.id, ()) if w in ids and w != s.id})   # a prerequisite a lesson added
        waited = {w for s in steps for w in s.waits_for}

        def base(s):
            idx = pref.index(s.token) if s.token in pref else len(pref) + (1 if s.token == EVAL else 0)
            return (0 if s.id in waited else 1, idx, s.token or "", number_of(s.id), s.id)      # what a later step waits for comes first
        todo, out, placed = sorted(steps, key=base), [], set()
        while todo:
            pick = next((s for s in todo if all(w in placed or w not in {t.id for t in todo} for w in s.waits_for)), None)
            if pick is None:
                self.ctx.gap(f"GAP-waitcycle-{steps[0].goal}", f"steps of goal {steps[0].goal} wait for each other in a circle: the waits are not used for them",
                             "correct the waits of the limits record", "person")
                out += todo
                break
            todo.remove(pick)
            out.append(pick)
            placed.add(pick.id)
        return out

    def rank_and_defer(self, specs, cap_spec):
        ordered = []
        by_goal = {}
        for s in specs:
            if s.kind == STEP:
                by_goal.setdefault(s.goal, []).append(s)
        scores = {gid: self.goal_inputs(gid) for gid in by_goal}
        limit_causes = [record_cause(i, r) for i, r in self.limits_inputs]
        crit = [self.criteria_cause] if self.criteria_cause else []
        for gid in sorted(by_goal, key=lambda g: (g is None, -scores[g].score, g or "")):
            steps = self.order_goal(by_goal[gid])
            for s in steps:
                s.lane = LANE_OF.get(s.latest) if s.latest is not None else self.old_lane(s)
                s.done = s.lane is not None
            running = [s for s in steps if not s.done]
            for n, s in enumerate(running):
                s.deferred = cap_spec if self.cap is not None and n >= self.cap else None
            for n, s in enumerate(steps):
                if s.done:              # a step that is done keeps what it was: the record sets its lane, never its item
                    s.deferred = cap_spec if self.was_deferred(s, n) else None
            for s in steps:
                inp = rank.read_inputs(s.hand_fields, self.criteria) if s.hand is not None else scores[gid]
                arith = inp.arithmetic + (" (defaults)" if inp.defaulted else "")
                loop = f"; {'mini-loop ' + str(loop_index(s.token) + 1) + ' of 4' if s.token in LOOP else 'after the mini-loop'}"
                after = f"; after {', '.join(s.waits_for)}" if s.waits_for else ""
                s.order_text = arith + loop + after
                s.because_of("shown:Order", *limit_causes, *crit, *self.lesson_why.get(s.id, ()),
                             *(c for o in steps if o.before == s.id for c in self.lesson_pending.get(o.key, ())))
                freed = [o.latest_cause for o in steps if o.done and o.latest_cause]
                s.because_of("shown:Deferred by", *limit_causes, *freed)
                s.because_of("recommended", *limit_causes, *freed)
                s.because_of("because", *limit_causes, *freed)
            self.rank_notes = getattr(self, "rank_notes", [])
            ordered += steps
            ordered += [c for c in specs if c.kind == COLLECTION and c.goal == gid]
        defaulted = sorted(g for g in by_goal if g is not None and scores[g].defaulted)
        if defaulted:
            d = self.criteria
            self.ctx.assume("ASM-rank-defaults", f"No ranking inputs were given for {some(defaulted)}: the defaults are used "
                            f"(impact {d['default_impact']}, urgency {d['default_urgency']}, effort {d['default_effort']}; weights "
                            f"{d['w_impact']}, {d['w_urgency']}, {d['w_effort']}).", "the owner's ranking of each goal")
        return ordered

    def was_deferred(self, spec, position):
        """Whether a step that is done was deferred: as its earlier item says, else by its place among all the steps of its goal."""
        old = self.old_items.get(spec.old_id) if getattr(spec, "old_id", None) else None
        if old is not None:
            return any(r.get("label") == "Deferred by" for r in old.get("shown", []))
        return self.cap is not None and position >= self.cap

    def old_lane(self, spec):
        """The lane the latest outcome of an earlier document put the step in, when no outcome is handed in again about it."""
        old = self.old_items.get(spec.old_id) if getattr(spec, "old_id", None) else None
        rows = [r for r in (old or {}).get("beside", []) if r.get("label") == "Outcome"]
        return LANE_OF.get(rows[-1]["text"].split(":", 1)[0]) if rows else None

    # -- items
    def step_text(self, s):
        """What a step says: the catalogue's title and the item in brackets (`<title> (<token>:<id>)`), `Record <indicator>` for a measure,
        a hand-written step's own title."""
        if s.text_override:
            return s.text_override
        if s.hand is not None:
            return clip(s.title, 380)
        if s.token == EVAL:
            return clip(f"Record {self.goals[s.goal].measure['indicator']}", 380)
        return clip(f"{s.title} ({s.ref})" if s.title else s.ref, 380)

    def why_goal(self, s):
        """How a recommendation names the goal: its ID, and its own words too where the heading had to leave some out."""
        goal = self.goals.get(s.goal)
        if goal is None:
            return None
        return s.goal if goal.heading_whole else f'{s.goal} ("{goal.text}")'

    def make_item(self, s):
        rests = [dict(r) for r, _ in s.rests]
        if s.kind == LIMIT:
            return phasedoc.new_item(s.id, LIMIT, s.limit_text, rests_on=rests if s.limit_input is None else [{"input": s.limit_input.sha256, "id": s.limit_rec["id"]}], detail=s.key,
                                     group=LIMITS_HEADING, carried=True)
        gid = s.goal
        goal = self.goals.get(gid)
        group = goal.heading if goal else NO_GOAL_HEADING if s.hand is not None else None
        if s.kind == COLLECTION:
            shown = [{"label": "Module", "text": module_name("path")}, {"label": "Route", "text": s.route}]
            return phasedoc.new_item(s.id, COLLECTION, clip(f"Reach {s.path_type}: {s.route}", 380), rests_on=rests, detail=s.key, group=group,
                                     carried=True, shown=shown, recommended=True,
                                     because="PATH planned this route from the kinds of data on hand: run it in the workbench")
        name = s.module_text or (module_name(s.token) if s.token not in (None, TOKEN) else "no module named")
        shown = [{"label": "Module", "text": name}]
        if s.roles:
            shown.append({"label": "Role", "text": "; ".join(s.roles)})
        elif s.roles_known:
            shown.append({"label": "Role", "text": NO_TASK})
        shown.append({"label": "Order", "text": s.order_text})
        if s.deferred is not None:
            shown.append({"label": "Deferred by", "text": s.deferred.id})
        if s.inc_from is not None:
            shown.append({"label": phasedoc.FROM_LABEL, "text": s.inc_from.name})
        elif s.hand is not None:
            shown.append({"label": phasedoc.FROM_LABEL, "text": HAND})
        elif s.lesson is not None:
            shown.append({"label": phasedoc.FROM_LABEL, "text": LESSON_FROM})
        if s.deferred is None:
            where = self.why_goal(s)
            if s.lesson is not None:
                because = (f"do it next, if no outcome beside it says done: {s.who or 'a person'} took the lesson {s.lesson[1]['id']} of {s.lesson[0].name}{s.under or ''}, which asks "
                           f"for it before {s.before}")
            elif s.hand is not None:
                because = (f"do it next, if no outcome beside it says done: written by hand, and it aligns to {where}" if where
                           else "do it next, if no outcome beside it says done: written by hand, and it aligns to no goal of this document")
            elif s.token == EVAL:
                because = f"hand it to {name} next, if no outcome beside it says done: {where} has a measure to record"
            elif s.inc_from is not None and s.frozen_measure is None and not s.title:
                because = f"hand it to {name} next, if no outcome beside it says done: taken in from {s.inc_from.name}"
            else:
                because = f"hand it to {name} next, if no outcome beside it says done: {where} concerns {s.ref}, and the {s.token} catalogue holds it"
        concerns = sorted(set(([s.ref] if s.ref else []) + s.words + list(s.links) + ([f"{TOKEN}:{s.before}"] if s.before else [])))
        measure = goal.measure if s.token == EVAL and goal and goal.measure else s.frozen_measure if s.token == EVAL else None
        return phasedoc.new_item(s.id, STEP, self.step_text(s), rests_on=rests, detail=s.key, group=group, carried=True, shown=shown,
                                 recommended=s.deferred is None, because=because if s.deferred is None else None, measure=measure,
                                 beside=None, concerns=concerns or None)

    def sort_causes(self, causes):
        old_names = {r["name"] for r in self.old["built_from"]} if self.old else set()
        out = []
        for c in causes:
            if c and c not in out:
                out.append(c)
        return sorted(out, key=lambda c: (c.get("name") in old_names,))

    def explain(self, old, new, spec):
        """The causes of a difference between an old item and the new one, new inputs first; None where nothing handed in explains it."""
        diffs = [f for f in ("text", "detail", "group", "recommended", "because", "measure", "concerns", "legend") if old.get(f) != new.get(f)]
        if sorted(r["id"] for r in old["rests_on"]) != sorted(r["id"] for r in new["rests_on"]):
            diffs.append("rests_on")
        so = {r["label"]: r["text"] for r in old.get("shown", [])}
        sn = {r["label"]: r["text"] for r in new.get("shown", [])}
        diffs += ["shown:" + lab for lab in sorted(set(so) | set(sn)) if so.get(lab) != sn.get(lab)]
        if (old.get("shown") or []) != (new.get("shown") or []) and not any(d.startswith("shown:") for d in diffs):
            diffs.append("shown:order")
        out = []
        for f in diffs:
            sources = list(spec.src.get(f, []))
            if f == "rests_on":
                sources += [c for _, c in spec.rests if c]
            if f in ("group", "detail") or f == "shown:Goal":
                sources += spec.src.get("text", [])[:0] + [c for _, c in spec.rests if c][:1]
            if not sources:
                return None
            out += sources
        return self.sort_causes(out)

    def merge_beside(self, old, rows, handed):
        """What an earlier document said was handed in about an item stays where its input is not handed in again (C1)."""
        keep = [r for r in (old or {}).get("beside", []) if r.get("label") != ALSO and r["input"] not in handed]
        out = list(keep)
        for r in rows:
            if r not in out:
                out.append(r)
        return out

    def hand_gone(self, oi):
        """The cause that retires a hand-written step nothing derives now, else None (not handed in is not taken back): its record is no
        longer in the folder it was handed in with, or the record is there and no longer aligns the step to its goal."""
        names = {r["sha256"]: r["name"] for r in self.old["built_from"]}
        ids = self.loaded.ids_by_hash()
        for row in oi["rests_on"]:
            if GOAL_ID.fullmatch(row["id"]):
                continue
            nows = [i for i in self.loaded.items if i.name == names.get(row["input"]) and i.kind != "unused"]
            if not nows:
                continue
            for inp, rec in self.loaded.records(ITEM_SCHEMA):
                if rec.get("id") == row["id"]:
                    return record_cause(inp, rec)
            if not any(row["id"] in ids.get(i.sha256, set()) for i in nows):
                return {"kind": "record", "input": nows[0].sha256, "name": nows[0].name}
        return None

    def retire_cause(self, oi):
        """The cause that retires an old item nothing derives now, or None: it is kept (not handed in is not taken back)."""
        key = self.key_of(oi)
        if key is None:
            return None
        goal_id, detail = key
        if oi["kind"] == STEP and goal_id is None:
            return self.hand_gone(oi)
        if oi["kind"] == LIMIT:
            return record_cause(*self.limits_inputs[0]) if self.limits_inputs else None
        if self.goals_input is None:
            return None
        state = self.goal_items.get(goal_id)
        if state == "retired":
            return upstream(self.goals_input, goal_id)
        if state is None:
            return upstream(self.goals_input, goal_id) if self.goals_input.name in {r["name"] for r in self.old["built_from"]} else None
        goal = self.goals.get(goal_id)
        if goal is None:
            return None
        if oi["kind"] == STEP and detail.startswith("item:"):
            return self.hand_gone(oi)
        if oi["kind"] == STEP and ":" in detail and not detail.startswith("measure:"):
            pair = tuple(detail.split(":", 1))
            if pair not in set(goal.refs):
                return upstream(self.goals_input, goal_id)
            if pair in self.exclude:
                return record_cause(*self.exclude[pair])
        if oi["kind"] == COLLECTION and detail.startswith("path:") and detail[5:] not in goal.paths:
            return upstream(self.goals_input, goal_id)
        if oi["kind"] == STEP and detail.startswith("measure:") and goal.measure is None:
            return upstream(self.goals_input, goal_id)
        return None

    # -- the whole
    def run(self):
        ctx = self.ctx
        self.modes()
        self.read_upstream()
        self.read_limits()
        self.read_records()
        self.match()
        self.hand_written()
        self.path()
        self.collections()
        self.incorporate()
        for key, text, inp, rec in self.limit_specs:
            if not any(s.kind == LIMIT and s.key == key for s in self.specs):
                spec = Spec(LIMIT, None, key, TOKEN)
                spec.limit_text, spec.limit_input, spec.limit_rec = clip(text, 380), inp, rec
                spec.rest(inp, rec["id"], record_cause(inp, rec))
                spec.because_of("text", record_cause(inp, rec))
                spec.because_of("rests_on", record_cause(inp, rec))
                spec.because_of("detail", record_cause(inp, rec))
                self.specs.append(spec)
        self.read_released()
        self.lessons_early()
        self.assign_ids(self.specs)
        self.lesson_applied = {s.id: self.lesson_pending[s.key] for s in self.specs if s.key in self.lesson_pending and s.id}
        # a step a person rejected stays rejected: it is not planned, ranked or counted for a cap, and its goal still naming it is said
        self.rejected_again = [s for s in self.specs if s.rejected is not None]
        self.specs = [s for s in self.specs if s.rejected is None]
        # a plan that supersedes is for what remains: a step the record says is done is not planned again
        self.dropped_done = {}
        if self.superseded:
            done = {}
            for _, _, inp, rec in self.outs:
                if rec["result"] in LANE_OF:
                    done[(rec["item"]["id"], rec["item"].get("sha256"))] = (inp, rec)
            for s in list(self.specs):
                old = self.old_items.get(s.old_id) if s.old_id else None
                if s.kind == STEP and old is not None and (old["id"], old["sha256"]) in done:
                    self.dropped_done[old["id"]] = done[(old["id"], old["sha256"])]
                    self.specs.remove(s)
        cap = next((s for s in self.specs if s.kind == LIMIT and s.key == "cap"), None)
        self.attach(self.specs)
        ordered = self.rank_and_defer(self.specs, cap)
        order_ids = [s.id for s in ordered]
        fresh = {}
        for s in self.specs:
            fresh[s.id] = (s, self.make_item(s))
        handed = {h for h in self.loaded.hashes()} | set(self.answer_names)
        final, causes = {}, {}
        for sid, (s, item) in fresh.items():
            old = self.old_items.get(sid) if self.revised else None
            rows = self.merge_beside(old, s.beside, handed) if self.revised else list(s.beside)
            if rows:
                item["beside"] = rows
            item["sha256"] = phasedoc.item_sha256(item)
            final[sid] = item
        kept = []
        if self.revised:
            for sid, oi in sorted(self.old_items.items()):
                if sid in fresh:
                    item = final[sid]
                    if sid in self.lesson_applied:
                        causes[sid] = self.lesson_applied[sid]
                    elif oi.get("state") == "retired":
                        final[sid] = oi
                    elif item["sha256"] != oi["sha256"]:
                        why = self.explain(oi, item, fresh[sid][0])
                        if why is None:
                            keep = dict(oi)
                            keep.pop("beside", None)
                            if item.get("beside"):
                                keep["beside"] = item["beside"]
                            final[sid] = keep
                            kept.append(sid)
                        else:
                            causes[sid] = why
                    continue
                if oi.get("state") == "retired":
                    final[sid] = oi
                    continue
                if str(oi.get("detail", "")).startswith(("proposal:", OWNER, LESSON)):
                    continue
                gone = self.retire_cause(oi)
                if gone is not None:
                    final[sid] = {**oi, "state": "retired"}
                    causes[sid] = [gone]
                else:
                    keep = dict(oi)
                    rows = self.merge_beside(oi, [], handed)
                    keep.pop("beside", None)
                    if rows:
                        keep["beside"] = rows
                    final[sid] = keep
                    kept.append(sid)
        for sid, (s, item) in fresh.items():
            if sid in self.lesson_applied:
                causes[sid] = self.lesson_applied[sid]
            elif sid not in self.old_items or not self.revised:
                causes.setdefault(sid, self.sort_causes([c for _, c in s.rests if c]
                                                        + (s.src.get("text", []) if s.kind == COLLECTION else [])))
            if s.released_from and s.released_from in self.decided_again:
                inp, rec = self.decided_again[s.released_from]
                entry = self.counted(rec, s.released_from, None)[2]
                causes[sid] = [{"kind": "decision", "input": inp.sha256, "id": rec["id"], "name": inp.name}, *([self.entry_cause(rec, entry)] if entry else [])]
        for spec in self.rejected_again:
            ident = spec.id
            ctx.gap(f"GAP-rejected-{ident}", f"{ident} was rejected and its goal still names it: decide again",
                    f"hand in a new decision about {ident}: accept it to plan the step again, or reject it to leave it out", "person")
            ctx.assume("ASM-rejected", "A step a person rejected stays rejected, under the ID it had: a new GOALS document that names its concern "
                       "afresh does not bring it back; only a later decision of a person about it (or a change to its library item in the "
                       "catalogue) does.", "whether a rejected step is still wanted")
        self.owner_limits(final, causes)
        kept += self.kept_owner
        self.lessons_late(final, causes)
        self.decide(final, causes)
        self.same_item(final)
        self.lanes(final, fresh)
        self.final, self.causes, self.kept, self.order_ids = final, causes, kept, order_ids
        self.fresh = fresh
        return self.data()

    def lanes(self, final, fresh):
        """D6, E6: a step whose latest record says `done` or `done-differently` is listed under `Already done by record` (what differed is in
        its `beside`), and one that says `not-applicable` under `Not applicable by record`; `partly` and `not-done` stay planned. The lane is
        not in the hash, so the item is as it was, and the record is named in its `beside`. A step not derived now keeps the lane it had."""
        lane = {sid: s.lane for sid, (s, _) in fresh.items() if s.lane}
        for sid, item in final.items():
            if item["kind"] != STEP or item["state"] == "retired":
                item.pop("lane", None)
            elif item["state"] == "current" and sid in fresh:
                if sid in lane:
                    item["lane"] = lane[sid]
                else:
                    item.pop("lane", None)

    # -- limits in the owner's own words: a line of text becomes a limit only through a proposal a person took
    def owner_limits(self, final, causes):
        ctx = self.ctx
        held = {}
        for schema in (records.PROPOSAL, records.DECISION):
            for inp, rec in self.loaded.records(schema):
                if isinstance(rec.get("id"), str):
                    held.setdefault(rec["id"], set()).add(inp.sha256)
        self.twice = {i for i, shas in held.items() if len(shas) > 1}
        rested, made, used_ids = set(), set(), set(self.old_items) | set(final)
        by_key = {i.get("detail"): i for i in self.old_items.values() if str(i.get("detail", "")).startswith(OWNER)}
        top = self.top["LIM"]
        for inp, rec in sorted(self.loaded.records(records.PROPOSAL), key=lambda p: (p[1].get("id") or "", p[0].sha256)):
            found = records.problems(rec, self.reg)
            if found:
                ctx.skip(inp, "the proposal is not whole: " + found[0], True)
                continue
            if rec["id"] in self.twice:
                ctx.skip(inp, "its ID is also another record's: neither is used", False)
                continue
            match = inputs.match_proposal(rec, self.loaded)
            if match.state == "found":
                rested.add(match.id)
            if library_of(rec["becomes"]["library"]) != TOKEN:
                ctx.skip(inp, "a proposal for another module", False)
                continue
            if rec["becomes"].get("kind") != LIMIT:
                ctx.skip(inp, "PLANS makes a limit from the owner's text, nothing else: a step comes from a goal, never from a line of text", False)
                continue
            if match.state != "found":
                ctx.skip(inp, {"file-not-handed-in": "its file was not handed in: what it made is kept as it was",
                               "line-gone": "no line of its file says it any more", "unreadable": "its source is unreadable"}[match.state], False)
                continue
            key = OWNER + match.id
            old = by_key.get(key)
            wanted = rec["becomes"].get("id")
            if old is not None:
                ident = old["id"]
            elif wanted and wanted not in used_ids:
                ident = wanted
            else:
                top += 1
                while f"LIM-{top:04d}" in used_ids:
                    top += 1
                ident = f"LIM-{top:04d}"
            if ident in made:
                ctx.skip(inp, "a limit with its ID was made from another line: this one is not used", False)
                continue
            made.add(ident)
            used_ids.add(ident)
            if old is not None and old.get("state") == "retired":
                ctx.skip(inp, "its limit is retired: an item never comes back", False)
                continue
            self.used.add(match.source.sha256)
            self.used.add(inp.sha256)
            taken = records.taken(rec)
            said = ctx.text(rec["becomes"]["text"], inp.name, 300)
            state = "current" if taken else (old["state"] if old else "proposed")
            item = phasedoc.new_item(ident, LIMIT, said, state=state, rests_on=[{"input": match.source.sha256, "id": match.id}], detail=key,
                                     group=LIMITS_HEADING, carried=True)
            item["sha256"] = phasedoc.item_sha256(item)
            prop = {"kind": "proposal", "input": inp.sha256, "id": rec["id"], "name": inp.name}
            if old is not None and old["sha256"] == item["sha256"] and old["state"] == state:
                final[ident] = old
            else:
                final[ident] = item
                if state == "proposed":
                    self.proposed[ident] = {"id": ident, "item": None, "change": "added", "text": said, "cause": prop, "carried": True}
                elif old is None or old["state"] == "proposed" or old["sha256"] != item["sha256"]:
                    causes[ident] = [prop]
            self.owner_made = True
        self.top["LIM"] = max(self.top["LIM"], top)
        kept = []
        for sid, oi in sorted(self.old_items.items()):
            if not str(oi.get("detail", "")).startswith(OWNER) or sid in final or oi.get("state") == "retired" or not self.revised:
                continue
            verdict = self.loaded.recheck(self.old, oi)
            now = next((i for i in self.loaded.texts() if oi["rests_on"] and i.name == {r["sha256"]: r["name"] for r in self.old["built_from"]}.get(oi["rests_on"][0]["input"])), None)
            if verdict == "gone" and now is not None:
                final[sid] = {**oi, "state": "retired"}
                causes[sid] = [{"kind": "owner-line", "input": now.sha256, "id": oi["rests_on"][0]["id"], "name": now.name}]
            else:
                final[sid] = oi
                kept.append(sid)
        self.kept_owner = kept
        self.owner_rested = rested
        if any(i.get("detail", "").startswith(OWNER) and i["state"] != "retired" for i in final.values() if isinstance(i.get("detail"), str)):
            ctx.assume("ASM-owner-limits", "A limit written in the owner's own words is shown, not applied: only a plans-limits/1 record changes the cap, "
                       "the order, the waits or the ranking of goals.", "whether a limit in the owner's words was meant to change the plan")

    # -- lessons: an item of a handed-in document that is `for` this module (E1)
    def how_to_apply(self, it):
        """(how, the step it names, the words) for a lesson this module knows how to apply, else (None, None, None). LEARN writes a proposal
        as one of its fixed wordings; two are applied: `Add to the prerequisites of <step>: <what>` (a limit: the step waits for <what>) and
        `Plan first, before <step>: <what>` (a new step, ordered before that one). Anything else, `Reword <step>` included, is a person's to
        edit in the input: the step's words come from the catalogue."""
        text = it.get("text") if isinstance(it.get("text"), str) else ""
        for how, words in (("wait", WAIT_WORDS), ("before", BEFORE_WORDS)):
            found = words.fullmatch(text) if it.get("kind") == "proposal" else None
            if not found:
                continue
            step = self.old_items.get(found.group(1))
            if step is None or step["kind"] != STEP or step.get("state") != "current":
                return None, None, None
            if how == "before" and goal_of(step) not in self.goals:
                return None, None, None
            return how, found.group(1), found.group(2)
        return None, None, None

    def numbering(self):
        """The highest number used for each kind of ID in the earlier document; a new item takes the next (an ID is never reused)."""
        top = {p: 0 for p in PREFIX.values()}
        for ident in self.old_items:
            for prefix in top:
                if isinstance(ident, str) and ident.startswith(prefix + "-"):
                    top[prefix] = max(top[prefix], number_of(ident))
        self.top = top

    def lessons_early(self):
        """Read every item addressed to this module, whatever its state, and a person's decision about it. What a decision applies and that
        becomes a step or a limit is made a spec here (it is ranked and numbered with the rest); the rest is made in `lessons_late`."""
        ctx, reg = self.ctx, phasereg.default()
        self.numbering()
        for schema in (records.ACTIONS, records.LEVEL):            # revision 6: a list and a level are read for the rule of `counts`, never `unused`
            for ainp, _ in self.loaded.records(schema):
                self.used.add(ainp.sha256)
        found = list(phasedoc._lessons_for(TOKEN, list(self.loaded._all()), reg))
        attention = [c for c in found if phasedoc.asks_of(c[1]) == "attention"]    # 5.2 H1: only `asks: change` is put up for a decision
        found = [c for c in found if phasedoc.asks_of(c[1]) != "attention"]
        for inp in self.loaded._all():                  # a document before revision 4 names the module in a shown label, not in `for`
            if inp.kind == "document" and isinstance(inp.value, dict) and library_of(inp.value.get("library")) not in (None, TOKEN):
                items = [i for i in inp.value.get("items", []) if isinstance(i, dict)]
                if not any("for" in i for i in items):
                    for i in items:
                        shown = {r.get("label"): r.get("text") for r in i.get("shown", []) if isinstance(r, dict)} if isinstance(i.get("shown"), list) else {}
                        if i.get("kind") == "proposal" and i.get("state") != "retired" and library_of(shown.get("For")) == TOKEN:
                            found.append((inp, i, library_of(inp.value["library"])))
        old_lessons = {i["detail"]: i for i in self.old_items.values() if isinstance(i.get("detail"), str) and i["detail"].startswith(LESSON)}
        noted, held = {}, set()
        for inp, it, lib in sorted(attention, key=lambda c: (c[0].sha256, str(c[1].get("id")))):
            if isinstance(it.get("id"), str) and isinstance(it.get("sha256"), str) and isinstance(it.get("text"), str):
                self.used.add(inp.sha256)
                held.add(inp.sha256)
                noted.setdefault((lib, it["id"]), set()).add(it["sha256"])
                ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": it["id"], "effect": "noted", "from": lib, "text": it["text"]})
                if "asks" not in it:
                    ctx.assume("ASM-asks", "An item addressed to this module that does not say what it asks is read as asking for attention.", phasedoc.NO_ASKS)
        groups = {}
        for inp, it, lib in found:
            if isinstance(it.get("id"), str) and isinstance(it.get("sha256"), str) and isinstance(it.get("text"), str):
                groups.setdefault(f"{LESSON}{lib}:{it['id']}:{it['sha256'][:12]}", []).append((inp, it, lib))
        self.lesson_rows, self.lesson_keys = {}, set(groups)
        for key in sorted(groups):
            copies = sorted(groups[key], key=lambda c: (str(c[0].value.get("made_at")), c[0].sha256), reverse=True)    # the newest document says its state
            inp, it, lib = copies[0]
            for c_inp, c_it, _ in copies:
                self.used.add(c_inp.sha256)
                held.add(c_inp.sha256)
            old = old_lessons.get(key)
            how, step, what = self.how_to_apply(it)
            lesson = {"key": key, "inp": inp, "it": it, "lib": lib, "old": old, "how": how, "step": step, "what": what, "copies": copies,
                      "st": old["state"] if old else "withdrawn" if it.get("state") == "retired" else "proposed",
                      "msg": False, "done": None, "by": None, "text": None}
            lesson["text"] = (f"{step} waits for: {what}" if how == "wait" else it["text"]) if how else it["text"]
            lesson["text"] = ctx.text(lesson["text"], inp.name, 300)
            if lesson["st"] != "withdrawn":              # a proposed item has its ID, and so has the row, from the start: a person may decide on either
                lesson["id"] = old["id"] if old else self.new_id(LIMIT if how == "wait" else STEP, set(self.old_items))
                lesson["item"] = old if old is not None else self.proposed_item(lesson)
            self.lessons.append(lesson)
        by_lesson, by_own = {}, {}
        for lesson in self.lessons:
            by_lesson.setdefault((lesson["lib"], lesson["it"]["id"]), []).append(lesson)
            if lesson.get("id"):
                by_own[lesson["id"]] = lesson
        twice = {}
        for schema in (records.PROPOSAL, records.DECISION):
            for dinp, rec in self.loaded.records(schema):
                if isinstance(rec.get("id"), str):
                    twice.setdefault(rec["id"], set()).add(dinp.sha256)
        twice = {i for i, shas in twice.items() if len(shas) > 1}
        queue = {}
        for dinp, rec in sorted(self.loaded.records(records.DECISION), key=lambda p: (p[1].get("made_at") or "", p[0].sha256)):
            if records.problems(rec, reg):
                continue                                 # `decide` says it is not whole
            about = rec["about"]
            lib = library_of(about["library"])
            mark = {"kind": "decision", "input": dinp.sha256, "id": rec["id"]}
            if (lib, about["item"]) in noted and lib != TOKEN and rec["id"] not in twice and (lib, about["item"]) not in by_lesson:
                self.lesson_consumed.add(dinp.sha256)    # a decision about an item that asks for attention changes nothing
                self.used.add(dinp.sha256)
                ok, why, entry = self.counted(rec, None, None)
                if not ok:
                    ctx.skip(dinp, "counts for nothing: " + why, False)
                    ctx.read.append({**mark, "effect": "counts-for-nothing"})
                else:
                    ctx.read.append({**mark, **self.under_of(rec, entry),
                                     "effect": "nothing-to-change" if about["item_sha256"] in noted[(lib, about["item"])] else "stale"})
            elif rec["id"] in twice and ((lib, about["item"]) in by_lesson or (lib == TOKEN and about["item"] in by_own)):
                self.lesson_consumed.add(dinp.sha256)    # its ID is also another record's: neither is used (said by `decide`)
            elif lib is not None and lib != TOKEN and (lib, about["item"]) in by_lesson:
                self.lesson_consumed.add(dinp.sha256)
                mine = [l for l in by_lesson[(lib, about["item"])] if l["it"]["sha256"] == about["item_sha256"]]
                if not mine:
                    ctx.read.append({**mark, "effect": "stale"})
                else:
                    queue.setdefault(mine[0]["key"], []).append((dinp, rec))
            elif lib == TOKEN and about["item"] in by_own:
                lesson = by_own[about["item"]]
                self.lesson_consumed.add(dinp.sha256)
                if about["item_sha256"] != lesson["item"]["sha256"] and about.get("proposal") != about["item"]:
                    ctx.read.append({**mark, "effect": "stale"})
                else:
                    queue.setdefault(lesson["key"], []).append((dinp, rec))
        for lesson in self.lessons:
            for dinp, rec in queue.get(lesson["key"], []):
                self.apply_decision(lesson, dinp, rec)
        # a lesson that is applied is a step or a limit of its own, made with the rest
        for lesson in self.lessons:
            effect = {"applied": "applied", "rejected": "rejected"}.get(lesson["done"]) or {"proposed": "proposed", "current": "nothing-to-change",
                                                                                              "retired": "rejected", "withdrawn": "nothing-to-change"}[lesson["st"]]
            if lesson["msg"] and lesson["st"] == "proposed":
                effect = "nothing-to-change"             # accepted, and this module cannot do it: the row waits and says so
            for c_inp, c_it, _ in lesson["copies"]:
                ctx.read.append({"kind": "lesson", "input": c_inp.sha256, "id": c_it["id"], "effect": effect})
            if lesson["st"] == "current" and lesson["how"]:
                self.lesson_spec(lesson)
        for key, item in old_lessons.items():            # a lesson applied earlier, its document not handed in again: its waits still order the steps
            if key not in self.lesson_keys and item["state"] == "current" and item["kind"] == LIMIT:
                self.note_wait(item["text"])
        for inp in self.loaded._all():                   # a LEARN document that holds nothing for this module says so, once (E1 (e))
            if inp.kind == "document" and isinstance(inp.value, dict) and library_of(inp.value.get("library")) == phasedoc.LESSON_MODULE \
                    and inp.sha256 not in held and TOKEN != phasedoc.LESSON_MODULE:
                self.used.add(inp.sha256)
                ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": inp.name, "effect": "none-for-this-module"})

    def note_wait(self, text, why=None):
        """`<step> waits for: <what>`: where <what> names other steps, the step is ordered after them (a wait, as a limits record's is)."""
        found = re.fullmatch(r"(STEP-[0-9]{4,}) waits for: (.*)", text, re.S)
        if found:
            names = {n for n in STEP_REF.findall(found.group(2)) if n != found.group(1)}
            if names:
                self.lesson_waits.setdefault(found.group(1), set()).update(names)
                if why:
                    self.lesson_why.setdefault(found.group(1), []).extend(why)

    def apply_decision(self, lesson, dinp, rec):
        """One decision of a person about a lesson, in the order they were made (E1 (c), (d))."""
        ctx = self.ctx
        mark = {"kind": "decision", "input": dinp.sha256, "id": rec["id"]}
        ok, why, entry = self.counted(rec, None, self.lesson_change(lesson), self.lesson_kinds(lesson))
        self.used.add(dinp.sha256)
        if not ok:
            ctx.skip(dinp, "counts for nothing: " + why, False)
            ctx.read.append({**mark, "effect": "counts-for-nothing"})
            return
        mark = {**mark, **self.under_of(rec, entry)}
        before, accept = lesson["st"], rec["decision"] == "accept"
        effect = "nothing-to-change"
        if before == "proposed":
            if accept and lesson["how"]:
                lesson["st"], lesson["done"] = "current", "applied"
            elif accept:
                lesson["msg"] = True                     # accepted, and the module cannot do it: the row stays and says so
            else:
                lesson["st"], lesson["done"] = "retired", "rejected"
        elif before == "current" and not accept:
            lesson["st"], lesson["done"] = "retired", "rejected"
        elif before == "retired" and accept:
            effect = "stale"
        if lesson["st"] != before:
            effect = "applied"
            lesson["by"] = {"kind": "decision", "input": dinp.sha256, "id": rec["id"], "name": dinp.name}
            lesson["under"] = self.entry_cause(rec, entry) if entry else None
            lesson["made"] = self.maker_of(rec, entry)
        ctx.read.append({**mark, "effect": effect})

    # -- revision 6: which decisions count. The one rule is the spine's `records.counts`; nothing here decides.
    def counted(self, rec, item_id, change, kinds=None):
        """(counts, why, the list's entry or None) for a decision, by the spine's rule, given the kinds of the EXISTING items the row concerns (P1: `kinds`,
        else the kind of the earlier item `item_id`; none known: an entry that gives a kind does not fit) and the lesson's `Change` word (or None)."""
        item = self.old_items.get(item_id) if item_id else None
        kinds = list(kinds) if kinds else ([item["kind"]] if item else [])
        return records.counts(rec, {"library": TOKEN, "kinds": kinds, "change": change}, self.loaded)

    @staticmethod
    def maker_of(rec, entry):
        """Who decided, as words, for a decision that counted under an entry (None for a person's: that reads as before): `model:helper, as loop-manager`
        and `under ACT-01 at level routine`. The maker, the role, the entry and the level are hostile data: one printable line each, cut at 100."""
        if not entry:
            return None
        line = lambda v: one_line(v if isinstance(v, str) else "?", 100)[0]
        by = line(rec.get("by"))
        role = line(rec.get("as_role"))
        return {"who": f"{by}, as {role}," if role else by, "under": f"under {line(entry.get('id'))} at level {line((rec.get('under') or {}).get('level'))}"}

    @staticmethod
    def decided_row(made, mark):
        """The `beside` row `Decided by` of an item a delegate's decision changed: the maker, the role, the entry and the level, naming the decision."""
        return {"label": "Decided by", "text": f"{made['who'].rstrip(',')}, {made['under']}", "input": mark["input"], "id": mark["id"]}

    @staticmethod
    def under_of(rec, entry):
        """The `under` of a `read` row: only a decision that counts because of an entry of a list has one."""
        return {"under": {"entry": entry["id"], "level": rec["under"]["level"]}} if entry else {}

    def entry_cause(self, rec, entry):
        """The list and the entry a delegate's decision was made under, as a cause row for `also`."""
        sha = rec["under"]["actions_sha256"]
        named = next((i for i in self.loaded._all() if i.sha256 == sha), None)
        return {"kind": "record", "input": sha, "id": entry["id"], **({"name": named.name} if named is not None else {})}

    def lesson_items(self, lesson):
        """P1 (1): the IDs of the existing items of this plan that the lesson names in `concerns` as `plans:<ID>` (LEARN always names them there)."""
        return phasedoc.lesson_concerns(lesson["it"], TOKEN, self.old_items)

    def lesson_kinds(self, lesson):
        """P1: the kinds of the existing items the lesson concerns; failing that (2) the kind of the row the lesson is while it waits (a decision on it changes
        it or takes it away), as HUB's checker reads it. None found: an entry that gives a kind does not fit."""
        found = [self.old_items[i]["kind"] for i in self.lesson_items(lesson)]
        if not found and lesson["st"] == "proposed" and lesson.get("item"):
            found = [lesson["item"]["kind"]]
        return found

    @staticmethod
    def lesson_change(lesson):
        return next((r.get("text") for r in lesson["it"].get("shown") or [] if isinstance(r, dict) and r.get("label") == "Change"), None)

    def proposed_item(self, lesson):
        """The item a lesson is while it waits for a person: a limit for a prerequisite, else a step; state `proposed`."""
        inp, it = lesson["inp"], lesson["it"]
        rests = [{"input": inp.sha256, "id": it["id"]}]
        if lesson["how"] == "wait":
            new = phasedoc.new_item(lesson["id"], LIMIT, lesson["text"], state="proposed", rests_on=rests, detail=lesson["key"], group=LIMITS_HEADING,
                                    carried=True)
        else:
            new = phasedoc.new_item(lesson["id"], STEP, lesson["text"], state="proposed", rests_on=rests, detail=lesson["key"],
                                    group="Proposed by a lesson", carried=True, shown=[{"label": "Proposed by", "text": inp.name}])
        new["sha256"] = phasedoc.item_sha256(new)
        return new

    def lesson_cause(self, lesson):
        return {"kind": "lesson", "input": lesson["inp"].sha256, "id": lesson["it"]["id"], "name": lesson["inp"].name}

    def lesson_spec(self, lesson):
        """The step or the limit a lesson that is applied makes (a spec: it is numbered, ranked and ordered with the rest)."""
        inp, it, old = lesson["inp"], lesson["it"], lesson["old"]
        cause_row = self.lesson_cause(lesson)
        why = lesson["by"] or cause_row                  # what an item that is applied rests on: the person's decision (a lesson only proposed is never relied on, 17.8)
        rests = [(dict(r), None) for r in old["rests_on"] if not GOAL_ID.fullmatch(r["id"])] if old is not None and old["state"] == "current" \
            else [({"input": why["input"], "id": why["id"]}, None)]
        if lesson["how"] == "wait":
            spec = Spec(LIMIT, None, lesson["key"], TOKEN)
            spec.limit_text, spec.limit_input, spec.limit_rec = lesson["text"], None, {"id": rests[0][0]["id"]}
            spec.rests = rests
            for field in ("text", "rests_on", "detail"):
                spec.because_of(field, cause_row)
            self.note_wait(lesson["text"], lesson["by"] and [lesson["by"], cause_row, *([lesson["under"]] if lesson.get("under") else [])])
        else:
            step = self.old_items[lesson["step"]]
            gid = goal_of(step)
            spec = Spec(STEP, gid, lesson["key"], TOKEN)
            spec.lesson, spec.before, spec.text_override = (inp, it), lesson["step"], lesson["text"]
            spec.rests = rests
            spec.rest(self.goals_input, gid, upstream(self.goals_input, gid))
            for field in ("text", "concerns", "group", "because", "rests_on", "shown:From"):
                spec.because_of(field, cause_row)
        spec.fixed_id = lesson["id"]
        made = lesson.get("made")
        if made is not None:
            spec.who, spec.under = made["who"], " " + made["under"]
            if lesson["by"] is not None:
                spec.beside.append(self.decided_row(made, lesson["by"]))
        elif old is not None and old["state"] == "current":        # decided earlier, the decision not handed in again: the words stand
            seen = re.search(r"says done: (.*?) took the lesson [^ ]+ of [^ ]+?( under .*? at level [^ ,]+)?, which asks", old.get("because") or "")
            if seen and seen.group(1) != "a person":
                spec.who, spec.under = seen.group(1), seen.group(2)
        self.specs.append(spec)
        if lesson["by"] is not None:
            self.lesson_pending[lesson["key"]] = [lesson["by"], cause_row, *([lesson["under"]] if lesson.get("under") else [])]   # the decision is the cause; the lesson (and the list entry a delegate's decision was made under) are in `also`

    def lessons_late(self, final, causes):
        """The lessons that stay proposed or are rejected, as items and rows, and what an earlier document held about them. A proposal of
        LEARN is a `proposed` row of this module, caused by the lesson (kind `lesson`); a person's accept applies it where it knows how."""
        held = {}
        for oid, oi in self.old_items.items():
            d = oi.get("detail")
            if self.revised and isinstance(d, str) and d.startswith("proposal:") and oi["kind"] == STEP:
                held[d] = oi
                final[oid] = oi
        old_rows = {r["id"]: r for r in self.old["proposed"]} if self.revised else {}
        for oid, oi in self.old_items.items():
            if isinstance(oi.get("detail"), str) and oi["detail"].startswith(LESSON) and oi["detail"] not in self.lesson_keys and oid not in final:
                final[oid] = oi                          # not handed in again is not taken back
                if oi["state"] == "proposed" and oid in old_rows:
                    self.proposed[oid] = old_rows[oid]
        if self.revised:
            for row in self.old["proposed"]:
                if row["id"] in final and final[row["id"]].get("state") == "proposed":
                    self.proposed.setdefault(row["id"], row)
        used = set(self.old_items) | set(final)
        for lesson in self.lessons:
            key, old, st = lesson["key"], lesson["old"], lesson["st"]
            inp, it = lesson["inp"], lesson["it"]
            if st == "withdrawn":
                continue
            if st == "current":
                if old is not None and not any(s.key == key for s in self.specs) and not self.superseded:
                    final[old["id"]] = old           # a plan that supersedes carries nothing verbatim: what rests on the old plan is left out and said under not_carried
                continue
            ident, new = lesson["id"], lesson["item"] if old is None else self.proposed_item(lesson)
            used.add(ident)
            if st == "proposed":
                item = old if old is not None else new
                final[ident] = item
                text = item["text"] + (f" ({phasedoc.ACCEPTED_NOT_APPLIED})" if lesson["msg"] else "")
                row = old_rows.get(ident) if old is not None else None
                self.proposed[ident] = {"id": ident, "item": None, "change": "added", "text": text, "carried": True,
                                        "cause": (row or {}).get("cause") or self.lesson_cause(lesson)}
            else:                                        # rejected: the row goes, the item is retired and is not proposed again
                if old is not None and old["state"] == "retired":
                    final[ident] = old
                    continue
                self.proposed.pop(ident, None)
                by = lesson["by"]          # a rejected item rests on the decision: a lesson that is only proposed is never relied on (17.8)
                base = new if old is None or old["state"] == "retired" else {**new, "rests_on": [{"input": by["input"], "id": by["id"]}]}
                final[ident] = {**base, "state": "retired", "rests_on": [{"input": by["input"], "id": by["id"]}]}
                final[ident]["beside"] = [*(old or {}).get("beside", []), {"label": "Decision", "text": "rejected", "input": by["input"], "id": by["id"]},
                                          *([self.decided_row(lesson["made"], by)] if lesson.get("made") else [])]
                final[ident]["sha256"] = phasedoc.item_sha256(final[ident])
                causes[ident] = [by, self.lesson_cause(lesson), *([lesson["under"]] if lesson.get("under") else [])]

    def same_item(self, final):
        """Revision 6 (patch 1, P3, P4): the rows of this document that came from lessons (waiting, applied in this document, or applied earlier and still
        carried) and concern the same existing item each carry (and the existing item they are about carries, one for each of them) a `beside` row `Also about this item` `{label, id, text}` naming the others (the ID of the other
        row in THIS document and its text, no `input`), made afresh for every document and never carried; the document holds ONE gap for a person with the row
        IDs, only while at least one of them still waits. PLANS chooses none; deciding one does not decide the other."""
        for ident, item in list(final.items()):          # never carried from an earlier document
            if any(r.get("label") == ALSO for r in item.get("beside") or []):
                kept = [r for r in item["beside"] if r.get("label") != ALSO]
                final[ident] = {k: v for k, v in item.items() if k != "beside"} | ({"beside": kept} if kept else {})
        about = {}
        for lesson in self.lessons:
            ident = lesson.get("id")
            # only rows both checkers can find in this document: a `proposed` row, or the item a `changes` row is about (an earlier-applied row that is merely
            # carried is neither, and the checkers refuse an id that is not one of them: P4 asks for it, P3's check refuses it)
            if ident in final and (lesson["st"] == "proposed" or lesson["done"] == "applied"):
                for item in self.lesson_items(lesson):
                    about.setdefault(item, []).append(lesson)
        about = {item: rows for item, rows in about.items() if len(rows) > 1}
        for item, rows in about.items():                 # the item they are about sees each of them too (HUB's kit looks for it there)
            if item in final:
                named = [{"label": ALSO, "id": o["id"], "text": self.ctx.text(final[o["id"]]["text"], o["inp"].name, 200)} for o in rows]
                final[item] = {**final[item], "beside": [*final[item].get("beside", []), *named]}
        for rows in about.values():
            for lesson in rows:
                named = [{"label": ALSO, "id": o["id"], "text": self.ctx.text(final[o["id"]]["text"], lesson["inp"].name, 200)}
                         for o in rows if o is not lesson]
                have = {(r["id"]) for r in final[lesson["id"]].get("beside", []) if r.get("label") == ALSO}
                final[lesson["id"]] = {**final[lesson["id"]], "beside": [*final[lesson["id"]].get("beside", []), *(n for n in named if n["id"] not in have)]}
        for item, rows in sorted(about.items()):         # ONE gap for each item the rows concern (Q2); it says which item, as the document or `plans:<ID>` names it
            if any(l["st"] == "proposed" for l in rows):
                self.ctx.gap(f"GAP-same-item-{item}", SAME_ITEM.format(item if item in final else f"{TOKEN}:{item}"), SAME_CLOSES, "person",
                             items=sorted({l["id"] for l in rows}))

    def new_id(self, kind, used):
        prefix = PREFIX[kind]
        self.top[prefix] += 1
        while f"{prefix}-{self.top[prefix]:04d}" in used:
            self.top[prefix] += 1
        return f"{prefix}-{self.top[prefix]:04d}"

    def decide(self, final, causes):
        twice = self.twice
        for inp, rec in self.loaded.records(records.DECISION):
            if isinstance(rec.get("id"), str) and rec["id"] in twice:
                self.ctx.skip(inp, "its ID is also another record's: neither is used", False)
        for inp, rec in sorted(self.loaded.records(records.DECISION), key=lambda p: (p[1].get("made_at") or "", p[0].sha256)):
            found = records.problems(rec, self.reg)
            if found:
                self.ctx.skip(inp, "the decision is not whole: " + found[0], True)
                continue
            if inp.sha256 in self.lesson_consumed:
                continue                                 # a decision about a lesson, read with the lessons
            about = rec["about"]
            if library_of(about["library"]) != TOKEN:
                self.ctx.skip(inp, "a decision about another module", False, noun="decisions")
                continue
            if rec["id"] in twice:
                continue
            self.used.add(inp.sha256)
            mark = {"kind": "decision", "input": inp.sha256, "id": rec["id"]}
            ok, why, entry = self.counted(rec, about["item"], None)
            if not ok:
                self.ctx.skip(inp, "counts for nothing: " + why, False)
                self.ctx.read.append({**mark, "effect": "counts-for-nothing"})
                continue
            mark = {**mark, **self.under_of(rec, entry)}
            if about["item"] in self.decided_again and self.decided_again[about["item"]][1] is rec:
                self.ctx.read.append({**mark, "effect": "applied"})        # the step is planned anew, under a new ID, because of this decision
                continue
            now = final.get(about["item"])
            row = self.proposed.get(about.get("proposal"))
            fits = now is not None and (about["item_sha256"] == now["sha256"] or (row is not None and row["item"] is None and row["id"] == about["item"]))
            if not fits or (now["state"] == "retired" and rec["decision"] == "accept"):
                self.ctx.read.append({**mark, "effect": "stale"})
                continue
            before = now["state"]
            if rec["decision"] == "accept":
                if now["state"] == "proposed":
                    final[about["item"]] = {**now, "state": "current"}
            elif now["state"] != "retired":
                final[about["item"]] = {**now, "state": "retired"}
                said = "rejected: " + clip(rec["reason"], 190) if rec.get("reason") else "rejected"
                final[about["item"]]["beside"] = [*now.get("beside", []), {"label": "Decision", "text": said, "input": inp.sha256, "id": rec["id"]},
                                                 *([self.decided_row(self.maker_of(rec, entry), mark)] if entry else [])]
            after = final[about["item"]]["state"]
            if row is not None and (rec["decision"] == "reject" or after != before):
                del self.proposed[row["id"]]
            if after != before:
                causes[about["item"]] = [{"kind": "decision", "input": inp.sha256, "id": rec["id"], "name": inp.name},
                                         *([self.entry_cause(rec, entry)] if entry else [])]
            self.ctx.read.append({**mark, "effect": "applied" if after != before else "nothing-to-change"})

    def data(self):
        ctx, final = self.ctx, self.final
        if self.goals_input is None:
            ctx.gap("GAP-nogoals", "no GOALS document was handed in", "hand in the GOALS document: the goals are what a plan is for", "hub")
        if not self.loaded.usable() and not self.loaded.items:
            ctx.gap("GAP-input", "Nothing was handed in.", "hand in a GOALS document and the catalogues of the libraries its goals name", "hub")
        if self.kept:
            ctx.gap("GAP-kept", f"{plural(len(self.kept), 'item')} could not be re-checked or changed here, and {'is' if len(self.kept) == 1 else 'are'} kept as "
                    f"{'it was' if len(self.kept) == 1 else 'they were'}: {some(sorted(self.kept))}.", "hand in the inputs they rest on again", "hub")
        for text in self.loaded.texts():
            loose = [n for n, line in text.lines() if inputs.line_id(line) not in self.owner_rested]
            if loose:
                ctx.gap(f"GAP-lines-{text.name}"[:99], f"{plural(len(loose), 'line')} of {text.name} {'was' if len(loose) == 1 else 'were'} not turned "
                        "into a limit.", "write a proposal for each line that is to become a limit, and have a person take it", "person")
        if any(s.input.sha256 in self.used for s in self.snaps.values()):
            ctx.assume("ASM-catalogue-current", "A catalogue snapshot handed in is taken as current.", "whether each catalogue is the library's current one")
        for name in sorted(ctx.cuts):
            ctx.unused.append({"name": name, "why": "a text of it was cut at 400 characters", "fault": True})
        reported = {(r["name"], r.get("role")) for r in ctx.unused}
        for inp in self.loaded.items:
            if not inp.sha256 or inp.kind == "unused" or (inp.name, None) in reported or (inp.name, "earlier") in reported:
                continue
            members = {c.sha256 for c in inp.children} | {inp.sha256}
            if members & self.used:
                continue
            why = {"catalogue": "a catalogue of a library no goal concerns" if inp.sha256 not in self.bad_snaps else BAD_CATALOGUE, "text": "the owner's text is read only through a proposal a person took, and none was handed in",
                   "record": "a record this module does not use", "answer": "an answer of a sibling that answers no question of this plan",
                   "folder": "a folder none of whose records this module used", "document": "a document nothing in this plan rests on"}.get(inp.kind, "not used")
            ctx.unused.append({"name": inp.name, "why": why, "fault": False, "noun": {"catalogue": "catalogues", "text": "texts", "record": "records", "answer": "answers",
                                                                                 "folder": "folders", "document": "documents"}.get(inp.kind, "inputs")})
        items = []
        done = set()
        for sid in self.order_ids:
            if sid in final and sid not in done:
                items.append(final[sid])
                done.add(sid)
        rest = [final[i] for i in sorted(final) if i not in done and final[i]["kind"] != LIMIT]
        limits = [final[i] for i in sorted(final) if i not in done and final[i]["kind"] == LIMIT]
        items = items + rest + limits
        live = [i for i in items if i["kind"] == STEP and i["state"] == "current" and not str(i.get("detail", "")).startswith("proposal:")]
        self.items = items
        data = {
            "library": TOKEN, "version": __version__, "case": self.case, "made_at": self.made_at,
            "built_from": sorted(self.built_rows(), key=lambda r: (r["name"], r["sha256"], r["kind"])),
            "revised_from": {"name": self.old_input.name, "sha256": self.old["sha256"]} if self.revised else None,
            "items": items, "assumptions": sorted(ctx.assumed.values(), key=lambda a: a["id"]),
            "gaps": sorted(ctx.merged_gaps().values(), key=lambda g: g["id"]), "changes": [],
            "proposed": sorted(self.proposed.values(), key=lambda r: r["id"]),
            "asked": sorted(self.asked, key=lambda r: r["id"]), "answers": sorted(self.answers, key=lambda r: (r["asked"], r["input"])),
            "read": sorted(ctx.read, key=lambda r: (r["kind"], r["id"], r["input"])),
            "unused": sorted(({**r} for r in [*ctx.one_row_for_noise(ctx.unused), *self.loaded.unused()]), key=lambda r: (r["name"], r["why"], r.get("role", ""))),
            "suggested_timing": [{"text": "Run this again when the next GOALS document, a catalogue, an answer of PATH or an outcome is handed in.",
                                  "label": "suggestion"}],
        }
        taken = [{"name": i.name, "sha256": d["sha256"]} for i, d, n in self.taken_in]
        if taken:
            data["incorporates"] = sorted(taken, key=lambda r: (r["name"], r["sha256"]))
            data["not_taken_in"] = self.not_taken_in(final)
        args = self.opts.arguments(self.names)
        if args:
            data["arguments"] = args
        if self.superseded:
            data["supersedes"] = {"name": self.superseded[0].name, "sha256": self.old["sha256"]}
            data["not_carried"] = self.not_carried()
        if self.revised:
            rows = []
            for row in phasedoc.diff(self.old, {"items": items}):
                why = self.causes.get(row["item"])
                if not why:
                    continue
                rows.append({**row, "cause": why[0], **({"also": why[1:]} if len(why) > 1 else {})})
            data["changes"] = rows
        data["headline"] = self.headline(live)
        return data

    def built_rows(self):
        """`built_from`: every input, and an answer of PATH named `answer-<asked id>.json` whether it was handed in (under any file name) or
        asked for (D9), so that a replay from the saved files gives the same bytes. An asked answer is a row of its own."""
        rows = []
        for row in self.loaded.built_from():
            if row["kind"] == "answer" and row["sha256"] in self.answer_names:
                row = {**row, "name": self.answer_names[row["sha256"]]}
            rows.append(row)
        handed = {r["sha256"] for r in rows if r["kind"] == "answer"}
        for digest, name in sorted(self.answer_names.items()):
            if digest not in handed:
                rows.append({"name": name, "kind": "answer", "sha256": digest})
        return [*rows, *self.extra_rows]

    def not_carried(self):
        rested = {r["id"] for i in self.final.values() for r in i["rests_on"] if r["input"] == self.superseded[0].sha256}
        again = set(self.final)                          # E7: an item that appears again under the same ID is carried, whether or not its hash changed
        rows = []
        for oi in self.old["items"]:
            if oi.get("state") != "current" or oi.get("legend") or oi["id"] in rested or oi["id"] in again:
                continue
            row = {"item": oi["id"], "text": oi["text"]}
            if oi["id"] in self.dropped_done and isinstance(self.dropped_done[oi["id"]][1].get("id"), str):
                row.update(why="done-by-record", by=self.dropped_done[oi["id"]][1]["id"])
            else:
                key = self.key_of(oi)
                gid = key[0] if key else None
                row["why"] = "no-longer-serves-a-goal" if gid is not None and gid not in self.goals else "not-re-derived"
                if row["why"] == "not-re-derived" and key and oi["kind"] == STEP and gid in self.goals and ":" in key[1] \
                        and not key[1].startswith("measure:") and tuple(key[1].split(":", 1)) not in set(self.goals[gid].refs):
                    row["why"] = "no-longer-serves-a-goal"
            rows.append(row)
        return rows

    def headline(self, live):
        if not self.loaded.items:
            return "Nothing was handed in: a plan needs a GOALS document and the catalogues of the libraries its goals name."
        if self.goals_input is None:
            return "No GOALS document was handed in: hand it in, with the catalogues of the libraries its goals name, and a plan can be made."
        done = [i for i in live if i.get("lane") == DONE_LANE]
        na = [i for i in live if i.get("lane") == NA_LANE]
        rest = [i for i in live if not i.get("lane")]
        ready = [i for i in rest if i.get("recommended")]
        waits = len([g for g in self.ctx.merged_gaps().values() if g["for"] == "person"]) + len(self.proposed)
        return (f"{plural(len(live), 'step')} toward {plural(len(self.goals), 'goal')}: {len(ready)} to hand on, {len(rest) - len(ready)} deferred, "
                f"{len(done)} already done by record{f', {len(na)} not applicable by record' if na else ''}; "
                f"{waits} {'waits' if waits == 1 else 'wait'} for a person.")


def build(loaded, case, made_at, opts):
    """(the data of the document, not yet sealed by `phasedoc.prepare`; the builder, which holds what was asked)."""
    builder = Builder(loaded, case, made_at, opts)
    return builder.run(), builder
