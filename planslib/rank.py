"""The ranking (design 3): deterministic integer arithmetic over numbers a person gave. No model, no clock, no judgement.

    score = w_impact x impact + w_urgency x urgency - w_effort x effort

A missing input is read as the criteria's default. An item whose inputs a model suggested is ranked with the defaults. The
order is: ready items, then blocked ones, then done ones; inside a group score descending, earlier due (none last), lower
number. A pure part: no file, no environment.
"""

from .model import INPUTS


def is_input(value):
    """An integer from 1 to 5 (a boolean is not one, nor is 3.0)."""
    return type(value) is int and 1 <= value <= 5


def score(criteria, impact, urgency, effort):
    return criteria["w_impact"] * impact + criteria["w_urgency"] * urgency - criteria["w_effort"] * effort


def arithmetic(criteria, impact, urgency, effort):
    """The sum as the plan shows it: `3x4 + 2x5 - 1x2 = 20` (with the multiplication and minus signs)."""
    total = score(criteria, impact, urgency, effort)
    return (f"{criteria['w_impact']}×{impact} + {criteria['w_urgency']}×{urgency} − "
            f"{criteria['w_effort']}×{effort} = {total}")


class Inputs:
    """The three numbers an item is ranked with, which of them are defaults, and its score and arithmetic."""

    def __init__(self, criteria, values, suggested):
        self.suggested, self.defaulted = suggested, []
        used = {}
        for name in INPUTS:
            value = None if suggested else values.get(name)
            if not is_input(value):
                value = criteria["default_" + name]
                self.defaulted.append(name)
            used[name] = value
        self.impact, self.urgency, self.effort = used["impact"], used["urgency"], used["effort"]
        self.score = score(criteria, self.impact, self.urgency, self.effort)
        self.arithmetic = arithmetic(criteria, self.impact, self.urgency, self.effort)


def read_inputs(fields, criteria):
    """The Inputs of an item's fields under criteria."""
    return Inputs(criteria, fields, bool(fields.get("by_model")))


GROUPS = {"blocked": 1, "done-stated": 2}


def _number(ident):
    try:
        return int(ident.rsplit("-", 1)[1])
    except (IndexError, ValueError):
        return 0


def sort_key(row):
    """The key of one row {id, score, due, state}."""
    return (GROUPS.get(row["state"], 0), -row["score"], row["due"] is None, row["due"] or "", _number(row["id"]), row["id"])


def order(rows):
    return sorted(rows, key=sort_key)
