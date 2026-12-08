"""The registry PLANS reads documents with: HUB's registry, as vendored and unchanged, with what `plans phase` adds for itself.

HUB's copy lists PLANS's record kinds (item, criteria, outcome, decision) and four record schemas. `plans phase` adds three item kinds
(step, collection, limit) and one record schema (`plans-limits/1`). A kind HUB's registry lacks is only noted by its checker; a record
schema it lacks makes the record unusable there. The extension is made here, in memory, and `docs/phase-document.md` says what HUB's
registry should be given. The file itself is never changed.
"""

from .spine import registry

KINDS = {"step": "STEP-[0-9]{4,}", "collection": "COL-[0-9]{4,}", "limit": "LIM-[0-9]{4,}"}
SCHEMAS = ("plans-limits/1",)

_cached = None


def extended(base=None):
    """The registry with the three kinds and the schema of PLANS added to its own module."""
    base = base or registry.default()
    modules = []
    for module in base.modules.values():
        module = dict(module)
        if module["token"] == "plans":
            module["kinds"] = {**module["kinds"], **KINDS}
            module["schemas"] = sorted({*module["schemas"], *SCHEMAS})
        modules.append(module)
    return registry.Registry(modules)


def default():
    global _cached
    if _cached is None:
        _cached = extended()
    return _cached


def toml_text():
    """The vendored registry file with the extension applied, as the text of a registry file (for a checker that reads one)."""
    path = registry.DATA
    text = path.read_text(encoding="utf-8")
    old = 'schemas = ["plans-criteria/1", "plans-decision/1", "plans-item/1", "plans-outcome/1", "plans-plan/1"]\n[module.kinds]\n'
    new = ('schemas = ["plans-criteria/1", "plans-decision/1", "plans-item/1", "plans-limits/1", "plans-outcome/1", "plans-plan/1"]\n'
           '[module.kinds]\nstep = "STEP-[0-9]{4,}"\ncollection = "COL-[0-9]{4,}"\nlimit = "LIM-[0-9]{4,}"\n')
    if old not in text:
        raise ValueError("the registry has another entry for plans than the one this extension expects")
    return text.replace(old, new)
