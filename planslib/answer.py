"""One record as it may be shown: every text from a record is read as one printable line, with limits, and then screened
(design 9). The sections of a record, its title, its status line and its safe form are made here; nothing else reads a
record's text for showing.
"""

from . import rank, text
from .model import DEFAULT_CRITERIA, KIND_ORDER, LIST_CAP, TEXT_CAP

TITLES = {"summary": "Summary", "ranking": "Ranking", "links": "Links and references", "gaps": "Gaps and defaults",
          "evidence": "Evidence", "reason": "Reason"}
SECTIONS = {
    "item": ("summary", "ranking", "links", "gaps"),
    "criteria": ("summary", "gaps"),
    "outcome": ("summary", "evidence", "gaps"),
    "decision": ("summary", "reason"),
}
ACTION_EFFECT = "read-only"


class Shown:
    """Reads texts as lines and keeps the notes that say what was cut. A note is said once."""

    def __init__(self):
        self.notes = []

    def note(self, said):
        if said not in self.notes:
            self.notes.append(said)

    def line(self, value, label, cap=TEXT_CAP):
        line, cut, withheld = text.shown_class(value, cap)
        if cut:
            self.note(f"cut: {label} is longer than {cap} characters")
        if withheld:
            self.note(f"withheld: {label} ({withheld})")
        return line

    def lines(self, values, label, cap=TEXT_CAP):
        """The entries of a list, each one line; no more than LIST_CAP of them."""
        if len(values) > LIST_CAP:
            self.note(f"cut: {label} has {len(values)} entries; {LIST_CAP} are shown")
        return [self.line(value, label, cap) for value in values[:LIST_CAP]]

    def value(self, value, label):
        """A field's value in a form that holds only lines, whole numbers, booleans and nothing."""
        if isinstance(value, str):
            return self.line(value, label)
        if isinstance(value, list):
            if len(value) > LIST_CAP:
                self.note(f"cut: {label} has {len(value)} entries; {LIST_CAP} are shown")
            return [self.value(inner, label) for inner in value[:LIST_CAP]]
        if isinstance(value, dict):
            return {self.line(key, label, 100): self.value(inner, label) for key, inner in sorted(value.items())}
        return value


def title(record, shown):
    f = record.fields
    label = f"the title of {record.id}"
    if record.kind == "item":
        return shown.line(f["title"], label) or "(no title)"
    if record.kind == "criteria":
        return f"weights {f['w_impact']}, {f['w_urgency']}, {f['w_effort']}"
    if record.kind == "outcome":
        return f"{f['outcome']} of {f['item'] or 'no item'}"
    named = f["target"]
    named = f"plan {named[:12]}" if len(named) == 64 else shown.line(named, label, 100)
    return f"{f['decision'] or 'an unknown decision'} of {named}"


def gap_lines(record, derived, shown, middle=()):
    """(the gaps of a record, its defaults): the gaps the fields show, the notes stored on it (screened), `middle` (the plan's
    defaulted inputs), then the gaps the other records show, each once; the defaults rows stored on it, which are not gaps."""
    if record.id in derived.superseded:
        return [], []
    stored = list(dict.fromkeys(shown.lines(record.fields.get("gap_notes", []), f"gap_notes of {record.id}")))
    out = list(dict.fromkeys(derived.gaps(record, stored + [m for m in middle if m not in stored])))
    defaults = list(dict.fromkeys(shown.lines(record.fields.get("defaults", []), f"defaults of {record.id}")))
    return out, defaults


def reference_lines(rows, shown, ident):
    out = []
    for row in rows[:LIST_CAP]:
        ref = shown.line(row["ref"], f"a reference of {ident}", 200)
        if row["checked"]:
            out.append(f"{ref}: checked against {shown.line(row['catalogue']['library'], ident, 100)} "
                       f"{shown.line(row['catalogue']['version'], ident, 100)}")
        else:
            out.append(f"{ref}: not checked" + (f" ({shown.line(row['reason'], ident)})" if row["reason"] else ""))
    return out


def sections(record, derived, shown):
    """{section name: the lines of it} for the sections the record has something under, in the order of SECTIONS."""
    f, ident = record.fields, record.id
    out = {}

    def say(name, key, value, cap=TEXT_CAP):
        out.setdefault(name, []).append(f"{key}: {shown.line(value, f'{key} of {ident}', cap)}")

    def gaps():
        found, defaults = gap_lines(record, derived, shown)
        if found or defaults:
            out["gaps"] = found + [f"default: {d}" for d in defaults]

    if record.kind == "item":
        say("summary", "state", derived.state[ident])
        flags = derived.flags(record)
        if flags:
            say("summary", "flags", ", ".join(flags))
        for key in ("kind", "owner", "due", "created", "replaces"):
            if key == "replaces" and not f[key]:
                continue
            say("summary", key, f[key] if f[key] is not None else "none")
        if derived.waiting.get(ident):
            say("summary", "waiting_on", ", ".join(derived.waiting[ident]))
        elif f["waits_for"]:
            say("summary", "waits_for", ", ".join(f["waits_for"]))
        if f["by_model"]:
            say("summary", "ranking_inputs", "suggested by a model: the defaults are used until a person writes a new item")
        said = derived.blocked_reason(ident)
        if said:
            say("summary", "note", said)
        got = rank.read_inputs(f, DEFAULT_CRITERIA)
        for name in ("impact", "urgency", "effort"):
            given = f[name]
            shownvalue = f"{given}" if given is not None else "not stated"
            if name in got.defaulted:
                shownvalue += f" (read as {getattr(got, name)}, the default)"
            reason = f[name + "_reason"]
            out.setdefault("ranking", []).append(f"{name}: {shownvalue}" + (f" | {shown.line(reason, f'{name}_reason of {ident}')}" if reason else ""))
        out["ranking"].append(f"with the default criteria: {got.arithmetic}")
        for key in ("aligns", "links", "waits_for"):
            for entry in shown.lines(f[key], f"{key} of {ident}", 200):
                out.setdefault("links", []).append(f"{key}: {entry}")
        for key in ("question", "source", "collector", "collect_by"):
            if f[key]:
                say("links", key, f[key])
        out.setdefault("links", []).extend(f"reference {row}" for row in reference_lines(f["reference_checks"], shown, ident))
        gaps()
    elif record.kind == "criteria":
        say("summary", "standing", derived.standing[ident])
        for key in ("w_impact", "w_urgency", "w_effort", "default_impact", "default_urgency", "default_effort", "created"):
            say("summary", key, f[key])
        if f["replaces"]:
            say("summary", "replaces", f["replaces"])
        gaps()
    elif record.kind == "outcome":
        say("summary", "standing", derived.standing[ident])
        for key in ("item", "outcome", "by", "date", "created"):
            say("summary", key, f[key] if f[key] is not None else "none")
        if f["replaces"]:
            say("summary", "replaces", f["replaces"])
        for entry in shown.lines(f["evidence"], f"evidence of {ident}", 200):
            out.setdefault("evidence", []).append(entry)
        gaps()
    else:
        for key in ("target", "decision", "by", "date"):
            say("summary", key, f[key])
        say("summary", "standing", derived.standing[ident])
        if f["reason"]:
            out["reason"] = [shown.line(f["reason"], f"reason of {ident}")]
    return {name: out[name] for name in SECTIONS[record.kind] if name in out}


def safe_record(record, derived, shown):
    """The record as a form that holds only lines, numbers and booleans."""
    fields = {key: shown.value(value, f"{key} of {record.id}") for key, value in sorted(record.fields.items())}
    fields["id"] = record.id
    return fields


def state_of(record, derived):
    return derived.state[record.id] if record.kind == "item" else None


def status_line(record, derived):
    word = derived.trust(record)
    if record.kind == "item":
        flags = derived.flags(record)
        return f"status: {word}; state: {derived.state[record.id]}" + (f"; flags: {', '.join(flags)}" if flags else "")
    return f"status: {word}; standing: {derived.standing[record.id]}"


def order(records):
    """Records of any kinds in the order items, criteria, outcomes, decisions, each by number."""
    return sorted(records, key=lambda r: (KIND_ORDER.index(r.kind), r.number))


class Refusal(Exception):
    """What a question is answered with when it cannot be answered: a code of the contract and what would be right."""

    def __init__(self, code, message, nearest=()):
        super().__init__(message)
        self.code, self.nearest = code, list(nearest)
