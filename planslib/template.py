"""`plans template KIND`: a commented skeleton a person fills (design 2.1). It reads no data folder and holds no data."""

from . import contract
from .model import INPUT_KEYS

TEMPLATES = {
    "item": '''# plans-item/1: one planned item of work (or of collection). Fill the values; delete what does not apply.
# The ID, the date written, the notes and the hashes are given by `plans add`; do not write them here.
schema = "plans-item/1"
kind = "work"                # work or collection (anything else is kept as work, with a note)
title = ""                   # the item in words (one line, at most 1000 characters)
owner = ""                   # a ROLE, never a person's name
due = ""                     # YYYY-MM-DD; delete the line when there is none
links = []                   # <token>:<id> references to library items the work uses, for example ["hunt:T1000"]
aligns = []                  # goals:OBJ-NNNN the work serves (goals:AUT-NNNN for the authority it runs under)
waits_for = []               # PLN-NNNN of items this one waits for (a cycle is refused)
impact = 3                   # a whole number from 1 to 5; delete the line when not known (the default is used and stated)
urgency = 3                  # a whole number from 1 to 5
effort = 3                   # a whole number from 1 to 5
impact_reason = ""           # one line saying why; delete when none
urgency_reason = ""
effort_reason = ""
by_model = false             # true when a model proposed the three numbers: they are then ranked as the defaults
replaces = ""                # PLN-NNNN of the item this one replaces; delete when none
# for a collection item (kind = "collection"):
question = ""                # asq:ASQ-NNNN the collection answers
source = ""                  # path:<id> or text
collector = ""               # a ROLE
collect_by = ""              # YYYY-MM-DD
''',
    "criteria": '''# plans-criteria/1: the weights a plan ranks with. score = w_impact x impact + w_urgency x urgency - w_effort x effort.
schema = "plans-criteria/1"
w_impact = 3                 # a whole number from 0 to 10
w_urgency = 2
w_effort = 1
default_impact = 3           # a whole number from 1 to 5: read for an item that gives none
default_urgency = 3
default_effort = 3
replaces = ""                # CRT-NNNN of the criteria this one replaces; delete when none
''',
    "outcome": '''# plans-outcome/1: what someone says happened to an item. A claim written in a file, not an authenticated record.
schema = "plans-outcome/1"
item = "PLN-0001"            # the item it is about
outcome = "done"             # done, dropped or blocked (blocked is only a note on the item)
by = ""                      # a ROLE or a name
date = ""                    # YYYY-MM-DD
evidence = []                # hashes and locators only, never an absolute path, at most 20
replaces = ""                # OUT-NNNN of the outcome this one replaces; delete when none
''',
}


def answer(kind, private=False):
    """(the answer, the exit code) of `template KIND`."""
    if not isinstance(kind, str) or kind not in TEMPLATES:
        document = contract.failure("template", "unknown-argument", f"kind must be one of: {', '.join(TEMPLATES)}",
                                    nearest=list(TEMPLATES), private=private)
        return document, contract.exit_of(document)
    data = {"kind": kind, "keys": list(INPUT_KEYS[kind]), "text": TEMPLATES[kind].rstrip("\n")}
    document = contract.answer("template", data, private=False)
    return document, contract.exit_of(document)
