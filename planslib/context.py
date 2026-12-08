"""The private overlay (design 10): the `plans/` folder of the private folder, read as HOSTILE data.

The private folder is `--context DIR`, else the folder FAMILY_PRIVATE_DIR names. Only its `plans/` subfolder is read, and only:

    plans/catalogues/<token>.json   one library's `catalogue --json` snapshot (the command line's snapshot for a library wins)
    plans/roles.toml                `[roles]` then `"Role" = ["Name", ...]`: which person holds which role (private)
    plans/criteria.toml             the keys of a criteria record (w_impact, ..., default_effort): used only when
                                    `plan --criteria private` asks for it, never otherwise

When roles.toml is there, `--by` of `approve` and `reject` must be a holder of a role it lists, else the decision is refused
(exit 1). The overlay can only add caution: it refuses names and never admits one; nothing in it sets a state, a trust word or
a gate, a ranking is never changed by it unless a person asks for `--criteria private`, and a holder is still only a claim
written in a file. An answer that read the overlay is `private: true`. A link is never followed, a file larger than its limit
is not read, a name that is not a plain token is left out, and what is wrong is a note that names the file inside `plans/` and
never a path of the machine.
"""

import os
import re
import tomllib

from . import snapshot, text
from .files import Unreadable, read_file
from .model import DEFAULT_CRITERIA, NOTE_CAP, SNAPSHOT_BYTES

TOKEN = re.compile(r"[a-z][a-z0-9]{1,15}")
FILES_CAP = 100
ROLES_BYTES = 64 * 1024
ROLES_CAP = 200
NAME_CAP = 200
RANGES = {"w_impact": (0, 10), "w_urgency": (0, 10), "w_effort": (0, 10), "default_impact": (1, 5),
          "default_urgency": (1, 5), "default_effort": (1, 5)}


class Overlay:
    def __init__(self):
        self.used = False          # a private folder was named and read: the answer is private
        self.notes, self.problem = [], False
        self.snapshots = []        # (token, Snapshot, the file's name) in the order of the names
        self.paths = []            # (the library's label, the file) of the same
        self.criteria = None       # the private criteria as {w_*, default_*}, or None
        self.ask = None            # PATH's command, from plans/ask.toml (key `path`): only the hub's overlay names one
        self.roles = None          # None: no file, anyone may be named; else {folded role: frozenset of folded holder names}

    def note(self, said):
        if len(self.notes) < NOTE_CAP:
            self.notes.append(said)
        self.problem = True

    def roles_of(self, name, hid=False):
        """The folded roles a name holds in roles.toml; none for a name that hid something. Only meaningful where roles is
        not None."""
        if self.roles is None or hid:
            return set()
        who = text.fold(name)
        return {role for role, holders in self.roles.items() if who in holders}

    def paths_not_in(self, snaps):
        """The overlay's snapshot files for the libraries a Snapshots (from the command line) holds none for."""
        return [path for label, path in self.paths if label not in snaps.labels]

    def add_snapshots(self, snaps):
        """Give a Snapshots the overlay's snapshots for the libraries the command line named none for (it wins)."""
        for token, one, name in self.snapshots:
            label = text.fold(one.library)
            if label in snaps.labels:
                continue
            snaps.labels.add(label)
            snaps.by_library[label] = one
            snaps.supplied = True
            if one.cut:
                snaps.notes.append(f"cut: context catalogues/{name}: {one.cut} item IDs were not read")
                snaps.problem = snaps.cut = True
            if one.skipped:
                snaps.notes.append(f"context catalogues/{name}: {one.skipped} items not usable and left out")
                snaps.problem = True


def resolve(argument, environ):
    """The private folder to read: the argument, else FAMILY_PRIVATE_DIR, else None."""
    chosen = argument if argument is not None else environ.get("FAMILY_PRIVATE_DIR")
    return chosen if isinstance(chosen, str) and chosen else None


def _name(value):
    return text.shown(value, 100)[0]


def _folder(path):
    """True when path is a real folder (a link is not followed)."""
    return os.path.isdir(path) and not os.path.islink(path)


def load(folder):
    """The Overlay of a private folder (None: none was named). Nothing is refused; what cannot be read is a note."""
    overlay = Overlay()
    if folder is None:
        return overlay
    overlay.used = True
    if not os.path.isdir(folder):
        overlay.note("context: the private folder cannot be read, so nothing from it is used")
        return overlay
    base = os.path.join(folder, "plans")
    if not _folder(base):
        overlay.note("context: the private folder has no plans/ folder, so nothing from it is used")
        return overlay
    _catalogues(overlay, os.path.join(base, "catalogues"))
    _roles(overlay, os.path.join(base, "roles.toml"))
    _criteria(overlay, os.path.join(base, "criteria.toml"))
    _ask(overlay, os.path.join(base, "ask.toml"))
    return overlay


def _catalogues(overlay, path):
    if not os.path.lexists(path):
        return
    if not _folder(path):
        overlay.note("context: plans/catalogues is not a folder, so no snapshot is read")
        return
    try:
        names = sorted(os.listdir(path))
    except OSError:
        overlay.note("context: plans/catalogues cannot be read")
        return
    if len(names) > FILES_CAP:
        overlay.note(f"cut: context: {len(names) - FILES_CAP} files of plans/catalogues were not read")
    seen = {}
    for name in names[:FILES_CAP]:
        token = name[:-5] if name.endswith(".json") else None
        shown = _name(name)
        if token is None or not TOKEN.fullmatch(token):
            overlay.note(f"context: plans/catalogues/{shown} is not <token>.json, so it is left out")
            continue
        try:
            one = snapshot.read(os.path.join(path, name))
        except Unreadable as bad:
            overlay.note(f"context: plans/catalogues/{shown} {bad}")
            continue
        if text.fold(one.library) != token:
            overlay.note(f"context: plans/catalogues/{shown} is a snapshot of another library than its name says, so it is "
                         "not used")
            continue
        seen[token] = (one, name)
    overlay.snapshots = [(token, one, _name(name)) for token, (one, name) in sorted(seen.items())]
    overlay.paths = [(text.fold(one.library), os.path.join(path, name)) for token, (one, name) in sorted(seen.items())]


def _roles(overlay, path):
    if not os.path.lexists(path):
        return
    try:
        document = tomllib.loads(read_file(path, ROLES_BYTES).decode("utf-8"))
    except (Unreadable, UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError):
        overlay.roles = {}
        overlay.note("context: plans/roles.toml cannot be read as TOML: no one may be named until it is fixed or removed")
        return
    table = document.get("roles")
    if not isinstance(table, dict) or not all(isinstance(v, list) and all(isinstance(x, str) for x in v)
                                              for v in table.values()):
        overlay.roles = {}
        overlay.note('context: plans/roles.toml holds no [roles] table of lists of names ("Role" = ["Name"]): no one may be '
                     "named until it is fixed or removed")
        return
    roles = {}
    for number, (role, holders) in enumerate(sorted(table.items())):
        if number >= ROLES_CAP:
            overlay.note(f"cut: context: {len(table) - ROLES_CAP} roles of plans/roles.toml were not read")
            break
        label = text.fold(role)
        if not label:
            continue
        names = set()
        for entry in holders[:ROLES_CAP]:
            line, _ = text.one_line(entry, NAME_CAP)
            if line:
                names.add(text.fold(line))
        if len(holders) > ROLES_CAP:
            overlay.note(f"cut: context: {len(holders) - ROLES_CAP} names of a role of plans/roles.toml were not read")
        roles[label] = roles.get(label, frozenset()) | frozenset(names)
    overlay.roles = roles


def _criteria(overlay, path):
    if not os.path.lexists(path):
        return
    try:
        document = tomllib.loads(read_file(path, ROLES_BYTES).decode("utf-8"))
    except (Unreadable, UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError):
        overlay.note("context: plans/criteria.toml cannot be read as TOML, so no private criteria are used")
        return
    found = dict(DEFAULT_CRITERIA)
    for key, (low, high) in RANGES.items():
        value = document.get(key)
        if key not in document:
            continue
        if type(value) is int and low <= value <= high:
            found[key] = value
        else:
            overlay.note(f"context: plans/criteria.toml: {key} is not an integer from {low} to {high}, the default is used")
    overlay.criteria = found


def _ask(overlay, path):
    """plans/ask.toml: `path = "COMMAND"`, the command `plans phase` runs, read-only, to ask PATH (never an input document's)."""
    if not os.path.lexists(path):
        return
    try:
        document = tomllib.loads(read_file(path, ROLES_BYTES).decode("utf-8"))
    except (Unreadable, UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError):
        overlay.note("context: plans/ask.toml cannot be read as TOML, so PATH is not asked")
        return
    command = document.get("path")
    if isinstance(command, str) and command.strip() and "\x00" not in command:
        overlay.ask = command
    else:
        overlay.note('context: plans/ask.toml holds no path = "COMMAND", so PATH is not asked')
