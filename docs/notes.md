# PLANS: notes from the build

## Design points settled while building

Each point is a place where the design was silent, contradicted itself or could not be built as written. The cautious reading was
chosen, built and is listed here. The decisions file and "Family rulings that hold here" were followed where they speak.

1. **The worked example (design 3.6) prints 17 for PLN-0003; the sum is 15.** `3x5 + 2x2 - 1x4` is 15 + 4 - 4 = 15. The order the example
   gives (PLN-0001, PLN-0003, PLN-0002, PLN-0004) does not change. The code and `tests/test_rank.py` use 15.
2. **Two definitions of `content_hash`.** Design 1.1.1 hashes the "content fields" (not the ID, the date, the notes or the checks);
   family ruling 1 hashes every key the schema defines except `content_hash` itself. The ruling overrides: `content_hash` is over every
   defined key but itself (`store.hashes`), and the hash a decision or an outcome binds to is over every defined key. Because the ID
   and the date are now in the hash, "the same content twice has one hash" no longer finds a duplicate by itself: `add` finds a
   duplicate by a separate digest of the content fields (never stored), and does not store the second record.
3. **States.** The decisions file and the task list five states (`planned`, `blocked`, `done-stated`, `dropped-stated`, `superseded`)
   and two flags (`overdue`, `approved-stated`). Design 5 listed `approved-stated`, `rejected-stated` and `blocked-stated` as states. Built
   as the decisions say: `approved-stated` is a flag; a stated reject is a third flag, `rejected-stated`; there is no `blocked-stated`: a
   `blocked` outcome is a note on the item and never a state. A decision is a flag beside the state and never replaces it.
4. **An outcome that is not `done` or `dropped`.** An unknown outcome word is kept as `blocked` (the word that changes no state) with
   the gap note `outcome not in the known list, kept as blocked`. A `blocked` outcome never takes part in choosing the winning
   outcome; of the `done` and `dropped` outcomes bound to the item's current hash, the later date wins, then the higher number. An
   outcome written against another version of its item is stale and counts for nothing; one on a superseded item counts for nothing.
5. **A decision on a printed plan.** The design says a decision binds to "ONE printed plan by the plan's hash" and gives no way to check
   the hash. `approve`/`reject` take the 64-character `plan_sha256`, print the plan again with the same `--as-of`, `--criteria` and
   `--catalogue`, and refuse (exit 2, `unknown-id`) when the hash is not the same. The plan's hash is over the whole plan except
   `plan_sha256` and `decisions` (which cannot be inside what they are bound to). A decision on a plan has the standing `of-a-plan` and
   shows only in a plan with that exact hash.
6. **The criteria id of the shipped default** is the word `default` in `criteria_id`; `private` names the overlay's criteria, used only
   when asked for. The design said "the CRT id".
7. **Lower ID** is the lower number, not the lexicographic order (they differ only past PLN-9999).
8. **Where done and dropped items go.** `ranked_items` leaves out superseded and `dropped-stated` items (design 5), lists ready items,
   then blocked ones, then `done-stated` ones last. The plan's gap list leaves out the gaps of a dropped item; `gaps` still lists them.
   `next_steps` holds the `planned` items only (design question 6); a stated reject is shown as a flag on its row, not removed.
9. **What blocks.** An item is blocked while any item it waits for is not `done-stated`: that includes one not stored (also the gap
   `waits_for names missing item PLN-NNNN`), a dropped one, a superseded one (also the gap `waits_for names superseded item PLN-NNNN
   (replaced by PLN-NNNN)`, since the replacement is not what it waits for) and itself. A `done-stated` item is never blocked or overdue.
10. **`overdue`** is a flag on items still to do (`planned`, `blocked`); a `done-stated` item is not overdue. It uses `due` only, not
    `collect_by`.
11. **A cycle at `add`** (in `waits_for`, or in `replaces`, or a record that names itself) refuses the whole call with exit 1, the
    cycles named, nothing stored (the design says only "a write that would add one is refused"). On a damaged folder that already
    holds a cycle every read is served with exit 3 and a note, the items on it are `blocked`, and nothing crashes. A cycle in the
    folder is not the next write's problem unless the write is part of it.
12. **A missing ranking input** is stored as null with the defaults row `impact: 3 (default from criteria)` of the SHIPPED default (what
    the design's wording says at add time); the plan states the default of the criteria it used in its own gap lines
    (`PLN-0004: impact: 3 (default from criteria)`), so the number is right under `--criteria`. Input read as missing because it is
    out of range or not a whole number (a boolean and `3.0` are not) gets the gap note too: `impact out of range, treated as missing`
    or `impact is not an integer, treated as missing`.
13. **Weights and default inputs.** A weight outside 0 to 10 is clamped with a note; a weight that is not a whole number reads as the
    shipped weight with a note; a default input outside 1 to 5 or not a whole number reads as 3 with a note.
14. **The plan's gap lines** name the item (`PLN-0003: item has no owner`) because the plan holds them in one list; the wording after
    the name is the design's. The overdue and objective/question gaps already name their subject and are not prefixed.
15. **Alignment map.** Only `goals:OBJ-NNNN` entries make an objective; `goals:AUT-NNNN` (the authority) and any other entry do not.
    An objective of a supplied GOALS snapshot with no live item is in the map with an empty list. "No planned work" and "no collection
    item" count live items only (not superseded, not dropped). A snapshot that was cut or has items left out is named in the notes.
16. **Suggested inputs.** The label is `suggested` whenever `by_model` is true, even when the item is also `approved-stated`: a
    person's approval of the item is not a person's number. The suggested numbers are shown beside the row (`suggested_inputs`) and
    never used.
17. **Commands.** The design lists `decide` and `check`; the task names `approve`/`reject` and the checker is written elsewhere, so
    neither is built (they are in the README under "Not built"). `add` takes the kind first (`add item FILE...`) and `--date`
    (family ruling 7), as the sibling libraries do; `plan` takes `--document` to print the plan alone; `scenarios` is a command.
18. **Intake details the design left open.** An unquoted TOML date is read as a date. A `question`, `source` and `collector` are kept
    for any kind of item, and a gap is made only for a collection item. An outcome whose item is not stored is stored with
    `item_sha256` null and a gap (a reference to a record not stored is a gap). Outcome evidence that looks like an absolute path is
    left out with a gap note (design: "no absolute paths"). A `sha256:<64 hex digits>` is pinned in the danger screen as a bare hash
    is (evidence is "hashes and locators").
19. **The reference check** (design 2.6) is stored as `reference_checks` rows `{ref, checked, catalogue, item_sha256, reason}` for
    every `<token>:<id>` in `links`, `aligns`, `question` and a `path:` `source`, and not as the single `references_checked` the
    design table shows (reconciliation ruling R2 of the sibling libraries). The match is the exact ID after the first `:`.
20. **Decisions are idempotent** (design question 5): the same decision by the same name on the same target writes nothing and says so.
21. **The private roles file** lets a name be given to `--by` only when some role lists it; the design's "raise a gate, add a
    reviewer" has no gate to raise here.
22. **A decision or an outcome naming a record that is not stored.** A decision on an ID that is not an item, or on a hash that is
    not a plan, is refused at `approve`/`reject`. Hand-written orphans read as `orphan` with a note; an outcome naming a missing item
    is a gap (ruling 4 of the family), not a note.
23. **Numbers in the answer.** `data.more` on a list says how many rows were left out; a cut note anywhere in the notes makes the
    answer `cut: true` and counted, as in the sibling libraries.

## Not built, and why

- The independent checker (`planslib/lint.py`) and everything that needs it (`check`, the deliberate breaks of the scenarios, an
  oracle for the fuzz): it is written by another author from the design alone. The hook `planslib/checkhook.py` returns nothing; the
  fuzz's oracle is an independent recomputation of the printed scores, made in the test.
- `decide`, authenticated decisions, outcome consumption (stage C), model-proposed rankings beyond the label.
