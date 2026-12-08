# PLANS: notes from the build and the checker

## Where the design points went

The builder's 23 points and the checker's 18 are folded into one table at the end of docs/design.md ("Points the design left open,
and the ruling"); the rulings are in docs/decisions.md ("Rulings of the reconciliation", R1 to R22) with a test each in
tests/test_rulings.py. Who was wrong, in short: the library in R4, R5, R9, R13 to R16 and R19; the checker in R2, R3, R5, R6,
R17, R18 and R20; the design in R1, R2, R4 and R10; both were right in R7 and R12. The builder's two statements that the checker
and `plans check` were "not built" are out of date: they are built (R21).

## Built since the first notes

- The checker is `planslib/lint.py` (written from the design alone, then reconciled by the rulings above, which changed it from the
  texts); the hook is `planslib/checkhook.py`; `plans check` is `planslib/checkcmd.py`; the deliberate breaks are
  `planslib/breaks.py`, made by `planslib/scenarios.py` on every scenario.
- The fuzz uses the checker as the oracle (and still recomputes the printed scores in the test).
- The plan is now `plans-plan/1` as design 1.5 says (the contract shapes were written again for it: nothing had used the first
  shape).

## Checker: invariants and how each is checked

The checker is `planslib/lint.py`, written from the decisions, the design and its family rulings alone, then changed by the rulings of the reconciliation. "Records" means
`check_folder` over the stored folder; "answer" means `check_answer`; "plan" means `check_plan` (which re-derives with
`derive_plan`). A hard problem starts with the invariant (or `FILE`, `SCHEMA`, `CRIT`, `REF`, `OUTC`); a note is exit 3.

| N | How | Where and why |
|---|---|---|
| N01 N02 N03 N04 | records | `PLN-/CRT-/OUT-/DEC-` and four or more digits, equal to the file name; shape or name break is hard |
| N05 N06 N07 | records | `content_hash` recomputed by family ruling 1 (every defined key but `content_hash`); no other reading is accepted; a missing hash is a note (a missing required key) |
| N08 | records | a key `state`, `score`, `rank`, `blocked`, `overdue`, `stale` (and `trust_status`, N13) anywhere in a record is hard |
| N09 | answer, plan | a state or flag shown equals the derived one; a plan row's state, flags, label, score and fields equal the derived row |
| N10 | records, plan | a decision names one stored item (hard if not) or a plan hash; a different hash is a stale note; a plan's `decisions` are the stored ones bound to its hash |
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
| N37 | records, plan | hashes recompute (N05 to N07); no floating-point number in a record (hard, except in a ranking input, which is a note); a plan's `plan_sha256` recomputes (design 1.5) |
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
