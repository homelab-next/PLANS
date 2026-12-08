"""The constants of the design: tokens, words, caps, the four record kinds and what each stores."""

TOKEN = "plans"
CONTRACT = 1

# the family tokens; one not in the list is kept as written, never refused
LIBRARIES = ("hunt", "clear", "harden", "assess", "strat2task", "path", "case", "learn", "asq", "loadout", "goals",
             "plans", "publish", "detect", "dissect")
ITEM_KINDS = ("work", "collection")
OUTCOME_WORDS = ("done", "dropped", "blocked")
DECISION_WORDS = ("approve", "reject")
# the computed states of an item; a flag is shown beside the state and never replaces it
STATES = ("planned", "blocked", "done-stated", "dropped-stated", "superseded")
FLAGS = ("overdue", "approved-stated", "rejected-stated")
# the standing of an outcome, a decision or a criteria record, computed from the records present
STANDINGS = ("counts", "outweighed", "stale", "superseded", "orphan", "unrecognised", "of-a-plan", "note", "current")
TRUST_WORDS = ("skeleton", "drafted", "reviewed", "tested")
LABELS = ("stated", "draft", "suggested")

TEXT_CAP = 1000
LIST_CAP = 100
ROWS_CAP = 200
NOTE_CAP = 20
FILE_BYTES = 1 << 20
SNAPSHOT_BYTES = 16 << 20
SNAPSHOT_IDS_CAP = 20_000
FILES_CAP = 10_000
INTAKE_FILES_CAP = 100
GAP_NOTES_CAP = 20
LINKS_CAP = 50
ALIGNS_CAP = 20
WAITS_CAP = 20
EVIDENCE_CAP = 20
SHOWN_DEFAULT = "default"

NOTES = {
    "stated": "stated: this decision is a claim written in a file, not an authenticated record",
    "stated_outcome": "stated: this outcome is a claim written in a file, not an authenticated record",
    "stale": "stale: the decision was written against a different version of the record",
    "no_as_of": "overdue was not checked: no as-of date was given",
    "suggested": "suggested: the ranking inputs were proposed by a model, so the defaults are used until a person writes a new item",
}

# kind -> (folder, schema, ID prefix)
KINDS = {
    "item": ("items", "plans-item/1", "PLN"),
    "criteria": ("criteria", "plans-criteria/1", "CRT"),
    "outcome": ("outcomes", "plans-outcome/1", "OUT"),
    "decision": ("decisions", "plans-decision/1", "DEC"),
}
KIND_ORDER = ("item", "criteria", "outcome", "decision")
RECORD_KINDS = ("item", "criteria", "outcome")
KIND_OF_PREFIX = {prefix: kind for kind, (_, _, prefix) in KINDS.items()}

INPUT_KEYS = {
    "item": ("schema", "kind", "title", "links", "aligns", "owner", "due", "waits_for", "impact", "urgency", "effort",
             "impact_reason", "urgency_reason", "effort_reason", "by_model", "question", "source", "collector", "collect_by",
             "replaces"),
    "criteria": ("schema", "w_impact", "w_urgency", "w_effort", "default_impact", "default_urgency", "default_effort",
                 "replaces"),
    "outcome": ("schema", "item", "outcome", "by", "date", "evidence", "replaces"),
}

# the shipped default criteria (design 1.2; a missing input is read as 3 for all three, a ruling of the owner)
DEFAULT_CRITERIA = {"w_impact": 3, "w_urgency": 2, "w_effort": 1, "default_impact": 3, "default_urgency": 3,
                    "default_effort": 3}
INPUTS = ("impact", "urgency", "effort")

GAP = {
    "no_owner": "item has no owner",
    "no_due": "item has no due date",
    "no_aligns": "item aligns to no objective",
    "no_title": "title not stated",
    "kind": "kind not in the known list, kept as work",
    "no_question": "collection item has no question",
    "no_source": "collection item has no source",
    "no_collector": "collection item has no collector",
    "no_collect_by": "collection item has no collect_by date",
    "waits_missing": "waits_for names missing item {x}",
    "waits_superseded": "waits_for names superseded item {x} (replaced by {y})",
    "overdue": "item {a} is overdue (due {d} before as-of {e})",
    "objective": "objective {x} has no planned work",
    "question": "question {x} has no collection item",
    "dangling": "{what} names missing {kind} {x}",
    "out_of_range": "{f} out of range, treated as missing",
    "not_integer": "{f} is not an integer, treated as missing",
    "weight_range": "{f} out of range, clamped to {n}",
    "weight_type": "{f} is not an integer, default {n} used",
    "default_range": "{f} is not an integer from 1 to 5, default {n} used",
    "outcome": "outcome not in the known list, kept as blocked",
    "no_item": "outcome names no item",
    "path": "evidence entry looks like an absolute path, left out",
    "library": "library token not in the known list, kept as written",
}
GAP_FIELD = {
    "missing": "required field missing: {f}",
    "not_text": "wrong type: {f} is not a text, read as missing",
    "not_list": "wrong type: {f} is not a list, read as empty",
    "not_date": "wrong type: {f} is not a date written YYYY-MM-DD, read as none",
    "not_bool": "wrong type: {f} is not true or false, read as false",
    "not_id": "wrong type: {f} is not an id of this kind, read as none",
    "invisible": "{f}: invisible or control characters were removed",
    "cut_text": "cut: {f} is longer than 1000 characters",
}
DEFAULT_ROWS = {
    "input": "{f}: {n} (default from criteria)",
    "weight": "{f}: {n} (default)",
    "by_model": "by_model: false (default)",
    "refs_unchecked": "references: not checked (no catalogue for {t})",
    "refs_not": "references: not checked (an entry is not of the form <token>:<id>)",
}
REF_GAPS = {
    "none": "names no item of the {t} catalogue",
    "many": "names {n} items of the {t} catalogue: a person must choose",
}

# the fields a duplicate is found by (design 1.1.1): what a person gave, never the ID, the date written, the notes or the checks
CONTENT_FIELDS = {
    "item": ("kind", "title", "links", "aligns", "owner", "due", "waits_for", "impact", "urgency", "effort", "impact_reason",
             "urgency_reason", "effort_reason", "by_model", "question", "source", "collector", "collect_by", "replaces"),
    "criteria": ("w_impact", "w_urgency", "w_effort", "default_impact", "default_urgency", "default_effort", "replaces"),
    "outcome": ("item", "item_sha256", "outcome", "by", "date", "evidence", "replaces"),
}
