"""Asking PATH (contract 17.10): the ONE place this library starts a process.

When the hub names PATH's command (`--ask path=COMMAND`, or `plans/ask.toml` of the overlay), PLANS runs that one command once per
question, read-only: the arguments are ONLY `routes`, `--start <type>`... and `--goal <type>`, each type a plain token (lower-case
letters, digits, `_` and `-`; anything else is never passed). No shell. A time limit and a size limit. Standard output is read as
hostile JSON; standard error is thrown away. A non-zero exit, a time out, too much output or output that is not JSON is a gap with a
fixed wording, never the command's own text. The command comes from the caller (the hub's argument or the overlay) and from nowhere
else: no input document names one.

A pure part otherwise: nothing here reads a clock for any result, only for the time limit.
"""

import json
import re
import selectors
import shlex
import subprocess
import time

from .spine.canon import sha256

TYPE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
TIME_LIMIT = 20.0
SIZE_LIMIT = 1 << 20
CHUNK = 65536
ENVELOPE = "library-answer/1"
FIXED = {
    "start": "PATH's command could not be started",
    "failed": "PATH's command did not finish well",
    "slow": "PATH did not answer in time",
    "big": "PATH's answer was too large",
    "unreadable": "PATH's answer could not be read",
    "refused": "PATH did not give a plan of routes",
    "type": "a kind of data is not a plain type token, so PATH was not asked",
    "command": "the command for PATH is not usable",
}


def is_type(value):
    """A plain type token: lower-case letters, digits, `_` and `-`."""
    return isinstance(value, str) and TYPE.fullmatch(value) is not None


def command_words(text):
    """The words of the command the hub named, or None: not text, empty, a NUL, an unbalanced quote or no word at all."""
    if not isinstance(text, str) or not text.strip() or "\x00" in text:
        return None
    try:
        words = shlex.split(text)
    except ValueError:
        return None
    return words or None


def arguments(starts, goal):
    """The ONLY arguments PATH is given after its command, or None where a type is not a plain token."""
    if not starts or not all(is_type(s) for s in starts) or not is_type(goal):
        return None
    out = ["routes"]
    for start in starts:
        out += ["--start", start]
    return out + ["--goal", goal]


def _no_constant(name):
    raise ValueError("a constant")


def _pairs(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key twice")
    return found


def read_answer(raw):
    """PATH's printed answer as data, or None. Hostile: no key twice, no NaN; a number with a fraction is kept as its text (the
    family has no floating-point number); it must be `{ok: true, explore: {...}}`."""
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_no_constant, parse_float=str)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or value.get("ok") is not True or not isinstance(value.get("explore"), dict):
        return None
    return value


def envelope(data):
    """PATH's answer in the family's envelope: what is hashed, saved and handed in again."""
    return {"schema": ENVELOPE, "ok": True, "library": "path", "command": "routes", "data": data}


def digest(value):
    return sha256(value)


def _read(process, deadline, limit):
    """(the bytes read, why not): at most limit bytes, until the end or the deadline."""
    out, selector = bytearray(), selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return None, "slow"
            if not selector.select(min(left, 0.5)):
                continue
            chunk = process.stdout.read1(CHUNK) if hasattr(process.stdout, "read1") else process.stdout.read(CHUNK)
            if not chunk:
                return bytes(out), None
            out += chunk
            if len(out) > limit:
                return None, "big"
    finally:
        selector.close()


def ask(command, starts, goal, timeout=TIME_LIMIT, limit=SIZE_LIMIT):
    """(the answer as data, None) or (None, the fixed words of why not). `command` is the hub's text for PATH's command."""
    words = command_words(command)
    if words is None:
        return None, FIXED["command"]
    rest = arguments(starts, goal)
    if rest is None:
        return None, FIXED["type"]
    try:
        process = subprocess.Popen([*words, *rest], shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, close_fds=True)
    except (OSError, ValueError):
        return None, FIXED["start"]
    try:
        raw, why = _read(process, time.monotonic() + timeout, limit)
        if why is not None:
            return None, FIXED[why]
        try:
            code = process.wait(timeout=max(0.1, timeout))
        except subprocess.TimeoutExpired:
            return None, FIXED["slow"]
        if code != 0:
            return None, FIXED["failed"]
    finally:
        if process.poll() is None:
            process.kill()
        process.stdout.close()
        process.wait()
    found = read_answer(raw)
    if found is None:
        return None, FIXED["unreadable"]
    return found, None
