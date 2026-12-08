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
