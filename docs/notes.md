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

# PLANS: notes on the checker

## Checker: invariants and how each is checked

The checker is `planslib/lint.py`, written from the decisions, the design and its family rulings alone. "Records" means
`check_folder` over the stored folder; "answer" means `check_answer`; "plan" means `check_plan` (which re-derives with
`derive_plan`). A hard problem starts with the invariant (or `FILE`, `SCHEMA`, `CRIT`, `REF`, `OUTC`); a note is exit 3.

| N | How | Where and why |
|---|---|---|
| N01 N02 N03 N04 | records | `PLN-/CRT-/OUT-/DEC-` and four or more digits, equal to the file name; shape or name break is hard |
| N05 N06 N07 | records | `content_hash` recomputed by family ruling 1 (every defined key but `content_hash`); no other reading is accepted; a missing hash is a note (a missing required key) |
| N08 | records | a key `state`, `score`, `rank`, `blocked`, `overdue`, `stale` (and `trust_status`, N13) anywhere in a record is hard |
| N09 | answer, plan | a state or flag shown equals the derived one; a plan row's state, flags, label, score and fields equal the derived row |
| N10 | records | a decision names one stored item (hard if not) or a plan hash; a different hash is a stale note |
| N11 | answer | a stated outcome or decision, or a `-stated` state or flag, is shown only with the word "stated" in the notes; the bare words approved, rejected, done, dropped as a state are hard |
| N12 | records | a stored decision names who and when (hard if missing or empty); a reject has a reason (hard); the command arguments themselves are not checkable |
| N13 | records, answer | `trust_status` stored is hard; shown, only skeleton, drafted, reviewed, tested and never the last two |
| N14 | not checkable | every input file stored or named is a property of intake, not of the folder |
| N15 | not checkable | intake exit codes belong to the commands |
| N16 | records, plan | a stored text over 1000 characters is hard; a gap of a plan is one printable line |
| N17 | records | an unfolded stored text is a note (a stored tab, line feed, control or format character is hard, N32) |
| N18 | records, answer | `[withheld: <class>]` with a class of the design is a placeholder; an imitation is a note; a placeholder in an answer names a known class and the notes say what was withheld |
| N19 | answer | no traceback text; the command's own behaviour is not checkable |
| N20 | answer (part) | no clock time, host, user or absolute path; "the same bytes twice" needs a second run and is not checkable here |
| N21 | records | a stored date that is not a real `YYYY-MM-DD` is a note; the time form `...T...Z` is not checkable (a stored record holds none) |
| N22 N23 N24 N26 N39 N40 N46 | not checkable | properties of commands, of the MCP server and of the overlay: they leave nothing in a folder or an answer to read |
| N25 | records, answer | a stale decision is a note, and an answer that shows one carries a "stale" note |
| N27 | answer | the eight envelope keys, their types, `data` for ok and `error` for not ok |
| N28 | answer | an error has `code` and `message`; the code is one of the contract's; the exit 2 itself is not checkable |
| N29 N35 | answer, records | cut true needs `data.more` of at least 1; `more` or a "cut:" note with cut false is a problem; a stored list above its cap is a note |
| N30 | not checkable over data | the checker's own imports are tested by an AST test (`tests/test_lint_independent.py`); the library's need its own check |
| N31 | records | every stored default and gap note is in the design's wording (else a note), and every default the record needs is stated once |
| N32 | records, answer | a stored one-line text holding a control or format character (tab and line feed too) is hard; in an answer only `data.text` may hold line feeds |
| N33 | answer, records | no machine path, host, user or clock time in an answer; no absolute path in an outcome's evidence (hard) |
| N34 | records | `replaces` to itself or in a cycle is hard; to a record not stored is a note; "never edited" is not checkable except through the hashes |
| N36 | records | two files with one ID of a kind: hard |
| N37 | records, plan | hashes recompute (N05 to N07); no floating-point number in a record (hard, except in a ranking input, which is a note); a plan's own `content_hash`, if it holds one, recomputes |
| N38 | plan | a model's item (`by_model`) is labelled `suggested` |
| N41 | records | a cycle in `waits_for` (self-wait included) is hard |
| N42 | records, plan | a `waits_for` to an item not stored is a note and a `waits_for names missing item` gap; the item stays blocked |
| N43 | plan | every score equals `w_impact x impact + w_urgency x urgency - w_effort x effort` over the inputs as used; the arithmetic string, the collection plan, the alignment map, the next steps and the gaps equal the derived ones |
| N44 | plan | the order is score descending, earlier due (null last), lower ID |
| N45 | plan | ready first, blocked after, each blocked row with what it waits for |
| N47 | answer, plan | without `--as-of` no overdue flag and a note that dates were not judged; the plan's `as_of` equals the one given |
| N48 | plan | an item whose inputs are suggested is ranked with the defaults of the criteria |

Not checkable as such: a role is not told from a person (the owner, the collector and an outcome's `by` are free text, a role
by the decisions; only a decision's `by` is a person, and a name there is never judged). A hand-edited record raising a state
is excluded by deriving states from the records alone (`derive_states`): a key the schema does not define is a note and changes
no hash and no state.

## Checker: design points

Each place the design is silent or contradicts itself, and the reading taken. Hard only when the decisions, the design or a
family ruling clearly say so; otherwise a note.

1. **The worked example (3.6) says 17 for PLN-0003, but 3x5 + 2x2 - 1x4 is 15.** The formula (decisions, 3.1, N43) rules: 15.
   The order the design gives still holds (20, 15, then 12 by due, then 12 with a null due).
2. **Which states.** The decisions give `planned`, `blocked`, `done-stated`, `dropped-stated`, `superseded` and the flags
   `overdue`, `approved-stated`; the design adds `rejected-stated` and `blocked-stated`. The decisions override: a rejection
   changes no state (the decision is still read for its hash), and an outcome `blocked` gives state `blocked`.
3. **Which hash wins.** 1.1.1 hashes content fields only; family ruling 1 hashes every defined key except `content_hash` and
   overrides it. A decision, and an outcome's `item_sha256`, bind to every defined key with `content_hash` included. A key
   absent from a record is simply not in its hash (not read as null).
4. **A plan's hash.** The plan table has no hash field. `plan_hash` is the SHA-256 of the keys of `plans-plan/1` the document
   holds; a `content_hash` key in a plan is optional and, when present, must equal the hash of the other keys. A decision on a
   plan has the hash as `target` and must repeat it as `target_sha256` (else a stale note).
5. **Required keys.** Design 2.4 keeps a record with a missing required field as a gap note. So a missing or mistyped key is a
   note, never a hard problem; the optional keys (`defaults`, `gap_notes`, `reference_checks`, the nullable fields) read as
   their default with no note. Hard: schema, ID and file name, a hash that does not recompute, a computed key, control characters,
   cycles, a decision or outcome naming a record not stored, a decision without who, when (or a reject without a reason).
6. **`reference_checks` rows** have no shape in the design. Read as `{reference, checked, sha256, catalogue}` (the last two
   optional): the reference as written in the record, whether one snapshot item matched, that item's sha256 and the snapshot's
   `content_sha256`. A checked row the snapshot it names does not hold is hard; against another snapshot it is a stale note
   (design 2.6). Reference tokens with no snapshot supplied are not judged.
7. **What 2.6 leaves out:** `question` and a `path:` source are references too; `aligns` entries must be `goals:OBJ-NNNN` or
   `goals:AUT-NNNN` (other shapes are notes); an entry matching more than one item cannot occur with exact IDs.
8. **Gap lines in a plan** are `PLN-NNNN: <exact wording>` (the table gives wording without the item), except the overdue line,
   which carries the item already. Order: items by ID (aligns, owner, due, collection fields, defaults, missing `waits_for`),
   then objectives, then questions. The same gap is not stored and derived twice: a plan lists derived gaps only.
9. **Which items are live.** `planned` and `blocked`. Done, dropped and superseded items are not ranked (the decisions) and
   do not count as planned work for an objective ("objective OBJ-NNNN has no planned work") nor in the alignment map.
10. **A gap for an item "past due"** is derived only for live items: a done item is not overdue.
11. **Blocked.** An item is blocked when any `waits_for` entry is not `done-stated`, including an item not stored, a superseded
    item (its replacement is not followed), a dropped item and a cycle member. A `done-stated` item is never blocked. The row
    shows what it waits for as the entries not yet done (empty for a ready item and for an item blocked by its outcome).
12. **Winners.** Outcomes and decisions: non-stale (bound to the item's current whole-record hash), later date, then higher
    number; a date that is not a date sorts first. An unknown word that wins reads as no effect (the cautious default).
13. **Criteria used.** No `--criteria` means the shipped default (3, 2, 1; defaults 3), `criteria_id` `default`, even when a
    criteria is stored. A stored criteria with a value out of range is hard in the folder and clamped when used (2.4).
14. **Ranking inputs as used** are the item's own only when an integer from 1 to 5 (not a boolean, not a float) and the item
    is not `by_model`; otherwise the criteria's default, with the gap `<input>: <N> (default from criteria)`. The label is
    `suggested` for `by_model`, else `stated` for an approved item, else `draft`.
15. **Flags** in a plan row are the sorted names of the true flags; `derive_states` gives booleans.
16. **Caps** (links 50, aligns 20, waits_for 20, evidence 20, gap notes 20) are cut and counted by intake; a stored list above
    its cap is a note. A text over 1000 characters is hard (N16 says "max 1000").
17. **The clean folder** carries one note on purpose: a `waits_for` to an item not stored (a gap note, the item stays blocked).
18. **N47 on an answer** is judged for the commands `plan`, `gaps`, `list`, `get`: without an as-of they need a note that
    dates were not judged. `check_answer(as_of=None)` means the answer was made without one.
