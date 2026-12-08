"""The registry PLANS reads documents with: HUB's registry, as vendored and unchanged (`planslib/spine/data/registry.toml`).

Revision 4 of the contract lists PLANS's item kinds (`step`, `collection`, `limit`, `item`, `criteria`, `outcome`, `decision`) and its
record schemas, `plans-limits/1` among them, so nothing is added here in memory any more.
"""

from .spine import registry


def default():
    return registry.default()
