"""Decisions (design 1.4): `plans approve` and `plans reject` write a `plans-decision/1` bound to ONE item's hash, or to ONE
printed plan by the plan's hash.

A decision is its own record and a typed name proves nothing: what is written is a CLAIM in a file, so every output that shows
it says `approved-stated` or `rejected-stated` and that it is not an authenticated record. A decision never edits the record. A
decision on an item that was changed afterwards is stale and counts for nothing; deciding again writes a new decision and the
winner rule (`state.derive`) picks the one that counts. A decision on a plan names the plan by its 64-character hash: the plan is
printed again with the same arguments and the hash must be the one given. Both refuse a superseded item, and `reject` refuses a
call with no reason. Deciding the same thing again as the same name writes nothing. Without `--data` nothing is written. When the
private folder has `plans/roles.toml`, `--by` must hold a role it lists (it only adds caution).
"""

import difflib

from . import answer as view, contract, plan as planmod, text, write
from .canon import dumps
from .model import KINDS, NOTE_CAP, NOTES, TEXT_CAP
from .store import HEX

STATED = {"approve": "approved-stated", "reject": "rejected-stated"}


class Refuse(Exception):
    def __init__(self, code, message, problems=(), nearest=(), notes=()):
        super().__init__(message)
        self.code, self.problems, self.nearest, self.notes = code, list(problems), list(nearest), notes


def _line(value, option, required):
    """(the one-line reading, whether it hid something, whether it was cut)."""
    if value is None and option == "--reason":
        raise Refuse("rejected", "--reason holds no text: reject needs a reason, so nothing is written")
    if not isinstance(value, str):
        raise Refuse("bad-input", f"{option} must be a text")
    line, cut = text.one_line(value)
    if required and not line:
        raise Refuse("rejected" if option == "--reason" else "bad-input", f"{option} holds no text")
    return line, text.hides(value), cut


def run(library, root, word, ident, by, date, reason, overlay=None, snaps=None, criteria=None):
    """(the answer, the exit code) of approve (word `approve`) or reject (word `reject`). root is the data folder to write to,
    or None: then nothing is written."""
    try:
        return _run(library, root, word, ident, by, date, reason, overlay, snaps, criteria)
    except Refuse as refusal:
        document = contract.failure(word, refusal.code, str(refusal), problems=refusal.problems,
                                    nearest=refusal.nearest, notes=refusal.notes, private=library.private)
        return document, contract.exit_of(document)
    except view.Refusal as refusal:
        document = contract.failure(word, refusal.code, str(refusal), nearest=refusal.nearest, private=library.private)
        return document, contract.exit_of(document)


def _target(library, ident, snaps, criteria, overlay):
    """(kind, id, hash, the winning decision now) of what is decided: a stored item, or a plan named by its hash."""
    store, derived = library.store, library.derived
    if isinstance(ident, str) and HEX.fullmatch(ident):
        weights = planmod.resolve_criteria(library, criteria, overlay)
        document, _ = planmod.build(library, weights[0], weights[1], snaps)
        if document["plan_sha256"] != ident:
            raise Refuse("unknown-id", "no plan has this hash: print the plan again with the same --as-of, --criteria and "
                         "--catalogue and give the plan_sha256 it prints")
        counting = max((r for r in derived.plan_decisions if r.fields["target"] == ident and r.fields["target_sha256"] == ident
                        and r.fields["decision"] in STATED), key=lambda r: (r.fields["date"], r.number), default=None)
        return "plan", ident, ident, counting
    target = store.records["item"].get(ident) if isinstance(ident, str) else None
    if target is None:
        if isinstance(ident, str) and any(ident in found for found in store.duplicates.values()):
            raise Refuse("rejected", f"{ident} is in more than one file, so no decision is written until a person removes one")
        near = difflib.get_close_matches(ident if isinstance(ident, str) else "", store.ids(), n=3, cutoff=0.5)
        if isinstance(ident, str) and store.find(ident) is not None:
            raise Refuse("bad-input", f"{ident} is not an item: only an item or a printed plan is approved or rejected")
        raise Refuse("unknown-id", f"unknown ID {text.safe_id(ident)}"
                     + (f"; nearest valid {'ID' if len(near) == 1 else 'IDs'}: {', '.join(near)}" if near else ""), nearest=near)
    if target.id in derived.superseded:
        raise Refuse("rejected", f"{target.id} is replaced by {', '.join(derived.replaced_by[target.id])}: a decision on it "
                     "counts for nothing, so none is written; decide the one that replaces it")
    return "item", target.id, target.sha256, derived.winner.get(target.id)


def _run(library, root, word, ident, by, date, reason, overlay, snaps, criteria):
    if not text.is_date(date):
        raise Refuse("bad-input", "date must be a real calendar date written YYYY-MM-DD")
    by_line, by_hid, by_cut = _line(by, "--by", True)
    reason_line, reason_hid, reason_cut = (None, False, False)
    if word == "reject" or reason is not None:
        reason_line, reason_hid, reason_cut = _line(reason, "--reason", word == "reject")
    store = library.store
    kind, target_id, target_sha, best = _target(library, ident, snaps, criteria, overlay)
    if root is not None and store.duplicates["decision"]:
        raise Refuse("rejected", "two files hold one decision ID: nothing is stored until a person removes one of them")
    notes = []
    if overlay is not None and overlay.roles is not None:
        if not overlay.roles_of(by_line, by_hid):
            # the private folder says who holds which role: a name that holds none is refused. It only adds caution.
            raise Refuse("rejected", "--by holds no role the private folder lists, so no decision is written (the private "
                         "folder's roles list says who holds which role)")
        notes.append("--by holds a role the private folder lists; it is still a claim written in a file, not an authenticated "
                     "record")
    shown_target = f"plan {target_id[:12]}" if kind == "plan" else target_id
    if best is not None and best.fields["decision"] == word and text.fold(best.fields["by"]) == text.fold(by_line):
        data = {"written": False, "id": best.id, "target": target_id, "target_sha256": target_sha, "decision": word,
                "word": STATED[word], "counts": True, "date": best.fields["date"], "stated": True, "already": True}
        data["text"] = (f"{best.id} already counts: {STATED[word]} for {shown_target} by the same name: nothing written; this "
                        "decision is a claim written in a file, not an authenticated record")
        notes = [NOTES["stated"], f"{best.id} already says {STATED[word]} for {shown_target} by the same name: nothing was "
                 "written (a decision made again by the same name is not written twice)"] + notes
        document = contract.answer(word, data, notes=notes + library.folder_notes(), private=library.private)
        return document, contract.exit_of(document, library.incomplete())
    shown = view.Shown()
    record = {"schema": KINDS["decision"][1], "id": None, "target": target_id, "target_sha256": target_sha,
              "decision": word, "by": by_line, "date": date, "reason": reason_line if word == "reject" else None}
    number, written, folder = store.numbers["decision"], False, None
    while True:
        number += 1
        record["id"] = f"DEC-{number:04d}"
        if root is None:
            break
        try:
            if folder is None:
                write.guard(root, [(KINDS["decision"][0], f"{record['id']}.json", dumps(record))])
                folder = write.folder(root, KINDS["decision"][0])
            write.once(folder, f"{record['id']}.json", dumps(record))
            written = True
            break
        except FileExistsError:
            continue
        except write.Refused as refused:
            raise Refuse("rejected", "the checker refuses what would be stored, so nothing was stored",
                         problems=refused.problems[:20]) from None
        except (OSError, write.FolderError):
            raise Refuse("rejected", f"{record['id']} could not be written; nothing was stored") from None
    counts = best is None or (date, number) > (best.fields["date"], best.number)
    notes.insert(0, NOTES["stated"])
    if best is not None:
        if counts:
            notes.append(f"{best.id} ({STATED[best.fields['decision']]}) was written before: this later decision counts instead, "
                         "by the later date (equal dates: the higher number)")
        else:
            notes.append(f"{best.id} ({STATED[best.fields['decision']]}) has a later date and still counts: this decision is "
                         "outweighed")
    for label, hid in (("--by", by_hid), ("--reason", reason_hid)):
        if hid:
            notes.append(f"{label}: invisible or control characters were removed")
    cut = by_cut or reason_cut
    if by_cut:
        notes.append(f"cut: --by is longer than {TEXT_CAP} characters")
    if reason_cut:
        notes.append(f"cut: --reason is longer than {TEXT_CAP} characters")
    if root is None:
        notes.append("nothing was stored: no --data folder was given; the ID shown is the one it would take")
    data = {"written": written, "id": record["id"], "target": target_id, "target_sha256": target_sha, "decision": word,
            "word": STATED[word], "counts": counts, "by": shown.line(by, f"by of {record['id']}"), "date": date,
            "reason": None if reason_line is None else shown.line(reason, f"reason of {record['id']}"), "stated": True,
            "already": False}
    verb = "written" if written else "would be written"
    data["text"] = (f"{record['id']} {verb}: {STATED[word]} for {shown_target}: this decision is a claim written in a file, "
                    "not an authenticated record")
    notes = list(dict.fromkeys(notes + shown.notes + library.folder_notes()))
    if len(notes) > NOTE_CAP:
        notes = notes[:NOTE_CAP] + [f"and {len(notes) - NOTE_CAP} more notes"]
    document = contract.answer(word, data, notes=notes, cut=cut, private=library.private)
    return document, contract.exit_of(document, library.incomplete() or cut)
