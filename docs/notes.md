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

## Phase: points settled while building

Written while `plans phase` was built (docs/phase-spec.md, contract 17 revision 3). Blunt on purpose: these go back to the designer. "Spec" is
docs/phase-spec.md; "contract" is docs/contract-17.md; HUB's checker is the independent oracle (`hublib.lint`).

### Where the contract or the spec was silent, contradictory or awkward for PLANS

1. **`under`.** The brief and the spec say a step's `under` is the goal. C13 says `under` names items of the SAME document (HUB's checker makes
   it a hard problem otherwise), and a goal is an item of GOALS's document. No step has `under`. The goal is in `rests_on` (the goal's ID, the
   GOALS document's hash), in `shown` `Goal`, and is the `group` heading. If the goal should be `under`, C13 must allow an upstream ID.
2. **"Already done by record" cannot be a group.** The spec lists a step whose latest record says done under that group and says outcomes
   never edit a step. `group`, `Order`, `recommended` and `because` are all in the item hash, and the kit's rules (`outcome-never-edits-an-item`,
   `beside-does-not-edit-an-item`) hand an outcome of `done` about the FIRST item and demand the same hash and no `changes`. Moving a done step to
   a group edits it. So a done step is left as it was: the outcome is a `beside` row (`Outcome`), the headline counts it ("N already done by
   record"), it is not counted against a cap, and nothing is ranked from it. Consequence, blunt: a done step is still `recommended` (its `because`
   says "if no outcome beside it says done"). The designer must say whether the group is wanted (then the contract must let a record move an item)
   or the `beside` line is the whole answer.
3. **A cap and an outcome.** A done step frees its slot under "no more than N steps per goal", so another step stops being deferred: that step
   changes (`Deferred by`, `recommended`), with the outcome as the cause (kind `outcome`, the record's own ID). The contract allows a record to
   change an item of the module's own, not the item the record is about; but the kit's `outcome-never-edits-an-item` fails for ANY change, so the
   kit's own input set must hold no cap. The alternative (a done step keeps its slot for good) stalls a plan, and was not chosen.
4. **Incorporate.** 17.4 makes the newest document of the module among the inputs `revised_from`, and the checker insists on it ("an earlier
   document of this same module is among the inputs but revised_from is null"). So a plan handed in to be incorporated is, unless a newer own plan
   is also handed in or `--supersede` names another, the plan that is revised, and "a document that is revised ... is not also incorporated". A
   first plan cannot incorporate anything of its own module. Built to the checker: the plan to incorporate must be older than the one revised or
   superseded; if it is the newest, exit 2 with a plain message. The checker also wants every other own document under `unused` with `role: earlier`,
   incorporated ones included. Where a step of the incorporated plan is also derived from the goals and the catalogue, it is ONE step that rests
   on both and shows `From`.
5. **"Not taken in" has no place in the data.** The spec wants the steps not taken in listed in "What changed" under a heading with why. The renderer
   prints section 6 from `changes`, `proposed` and `not_carried` only, and there is no key for it. They are `ASM-notin-<plan>-<reason>` assumptions
   (one for each reason, listing the IDs). A `not_taken_in` key like `not_carried` would be the honest shape. **Settled in revision 4 (D10): `not_taken_in`; see the end.**
6. **PATH's answer.** PATH prints `{ok, explore}` with no `schema`; the contract's `answer` kind is `library-answer/1`, and a `.json` with no
   schema is `unusable`. The hub wraps PATH's output as `{schema: library-answer/1, ok, library: path, command: routes, data: <what PATH printed>}`;
   PLANS does the same for what it asked for, and hashes that envelope. Fractional numbers (PATH's weights can be 0.01) cannot be in a spine input
   (no floats), so the hub must write them as text first; for `--ask` PLANS reads a fraction as its text. A bare PATH answer is `unusable` with a fault.
7. **An answer PLANS asked for is not an input.** 17.10 names it `built_from` kind `answer` with the question's ID as its name, and HUB's checker
   then drops any answer row whose name is an asked ID, so (a) a `beside` row cannot name it (the checker finds no input with that hash), (b) a
   saved copy handed in under the question's ID as its name is refused. Settled: the route is a `beside` `Route` row on the goal's steps only for an
   answer handed in as a file; for an answer asked for it is on the `collection` item (its `shown` `Route`) alone. Question IDs are `ASK-path-<type>`
   and `--save-answers DIR` (not in the contract; PLANS-only) saves `ASK-path-<type>.json`. A replay with the saved file gives the same items,
   gaps, `answers` and `asked`, and differs from the asked run in the answer's name in `built_from` and in the `Route` rows. The brief asked for
   the same bytes; the contract's own two rules cannot give them. **Settled in revision 4 (D9): see the end; `--save-answers` is gone.**
8. **Size.** A `.json` record is at most 200,000 bytes. The real HUNT catalogue (about 398 KB) and ASSESS's (about 314 KB) are therefore `unusable`
   handed in as inputs. `--catalogue FILE` reads a snapshot up to 16 MB itself (as PLANS's own `snapshot.py` does), but HUB's checker, given such an
   input, will call it unusable and disagree. The shipped snapshots are cuts of 2 to 4 items. **Settled in revision 4 (D4): a catalogue is read up to 16 MiB as an input.**
9. **The registry lacks what `plans phase` needs.** HUB's entry for `plans` holds `item`, `criteria`, `outcome`, `decision` and five schemas.
   Missing: kinds `step` (`STEP-[0-9]{4,}`), `collection` (`COL-[0-9]{4,}`), `limit` (`LIM-[0-9]{4,}`) (the checker only notes them) and the schema
   `plans-limits/1` (a record of that schema is `unusable` in HUB's checker with HUB's registry, so a plan made from one fails "with inputs"
   unless the registry is extended). `planslib/phasereg.py` extends it in memory; `describe --json` `phase.registry_adds` says what to add. The vendored `registry.toml` is unchanged. **Settled in revision 4 (D2): HUB lists them; the in-memory extension is gone.**
10. **A limits record.** The spec speaks of "limits" and the contract has only proposals and decisions. A new record `plans-limits/1` (`id`,
    `have`, `max_steps_per_goal`, `exclude`, `waits`, `order`, `rank`) was made; each statement is a `limit` item. The owner's TEXT with taken
    proposals as a source of limits is NOT built: an owner's text is listed `unused`. **Built in revision 4; see the end.**
11. **A goal's rank.** The spec says it comes from the owner's limits or criteria. A goal carries no impact, urgency or effort, so a `rank` row of
    the limits record gives them for a goal; the rest read the defaults of the criteria named by `--criteria`, else the shipped ones, stated as
    an assumption. Within a goal: what a later step waits for first, then hunt, clear, harden, assess, then other libraries by token, then
    EVAL's record step, then the ID; a circle of waits is a gap and is not used.
12. **PLANS's own records** (`plans-item/1`, `plans-outcome/1`, `plans-decision/1`) are not used by `phase` (listed `unused`, not a fault), except
    `plans-criteria/1`. The spec says a folder built with the record commands is a valid input whose items are "limits, criteria and steps a
    person wrote by hand": only the criteria are built. **Built in revision 4 for `work` records; see the end.**
13. **A decision stays set.** A step a person's `reject` retired, whose goal and library item are derived again, comes back under a NEW ID (a
    retired item never returns). Nothing remembers the rejection except the retired item. **Fixed in revision 4; see the end.**
14. **Retirement by absence.** A goal retired upstream retires its steps with the goal as the cause (C14; the checker accepts it). A goal that is
    absent from a GOALS document handed in again, or a reference the goal stops naming, retires the step the same way. A library item that the
    catalogue handed in again no longer holds does NOT retire the step (C11's reading of "only a decision retires"): the step is kept as it was and
    `GAP-kept` says so.
15. **`--supersede` takes no value in `describe` and a value in the brief.** Both: bare `--supersede` replaces the newest own plan among the
    inputs (what the kit calls); `--supersede FILE` names it and adds it to the inputs. Options after inputs and inputs after options both work
    (`parse_known_args`).
16. **`arguments`** records `have`, `criteria`, `incorporate` and `supersede` (file names only), as the brief asked, though the last two are also
    in the document's structure.
17. **An outcome that is not whole** is `unused` with `fault: false` ("goes to EVAL"): HUB's checker asks for exactly that row for any outcome
    not named by a `beside` row, whatever its form; a decision that is not whole is `fault: true`, as 17.12.8 says.
18. **A step's identity is read back from the earlier document** through its `detail` and its `Goal` row; both are in the hash. A step from an
    incorporated plan that no goal or catalogue here derives has its text, role, concerns and measure COPIED (carried) and its order and
    deferral re-stated here.

### A bug in the vendored spine (not changed: the files are HUB's, held equal to HUB's by a test)

`phasedoc.read` takes a short one-line text for a PATH: `inputs.read_file` hands it the CONTENT of an owner's text file, and a text of one line
without a final line feed ("a b") is looked up as a file name, found not to be a file, and the input is `unusable` ("a phase document whose data block
cannot be used"), where HUB's checker calls it text. Worse: a one-line owner's text with no final line feed that happens to name a file that exists
is READ AS THAT FILE. The fuzz therefore always ends an owner's text with a line feed.

### What was awkward in reading GOALS's document and the real catalogues

- (Out of date: GOALS now carries the sorted union of the effect's AND the tasks' `concerns`, so `clear:T1053.005` reaches the goal and has a step.)
- No shipped GOALS goal names `path:<type>` or only subject words. The goals document with two more goals is made by the make script (invented,
  re-sealed) for the degraded and PATH examples.
- GOALS's cycle-2 document retires the second goal; three steps retire with it, and the outcome about one of them is `unused` ("no step of this plan").
- Real catalogue IDs: HUNT and CLEAR share `T1053.005`; ASSESS's IDs hold a colon (`detect:T1053.005`, `state:M1018`), so a reference is
  `assess:detect:T1053.005` and is split at the FIRST colon; HARDEN's are `M1018`. A title is MITRE's own words, hostile for our purposes, so a
  step is `carried`. DETECT, DISSECT, ASQ and PUBLISH catalogues were run and read but no goal names them, so no fixture was cut from them.
- The captured PATH answers: real, run read-only against its shipped sample (`pivot routes --start address --goal account`, and with `--goal
  email`, which PATH answers "unknown type: email"). The envelope around them is PLANS's (item 6).

### Numbers

Lines of each example (the text; the data block is one line): complete 76, degraded 83, path 91, cycle-2 114, incorporate-a 63, incorporate-b 62,
incorporate 84, supersede 91. Cycle 2 (revise) carries 6 of the 9 items of cycle 1 with the same hash and state; 3 retire because GOALS retired
their goal, 1 is added (the lesson's step, once a person accepted it); `changes` is exactly those 4 rows.

### Changes to the existing tests (the 351 are otherwise untouched)

`test_mcp` and `test_cli_read` list one more tool and command (`plans_phase`, `phase`); `test_rulings` lets `planslib/ask.py` import
`subprocess` (and only it); `test_docs` lets HUB's `contract-17.md`, held unchanged, name a drive-letter path as an example.

## Following revision 4

PLANS follows part 17 revision 4 (`part17_revision: 4`): the seven spine files, HUB's registry and `contract-17.md` are HUB's again, byte for byte (the
tests hold them equal where HUB is beside); the in-memory registry extension (`phasereg.extended`, `toml_text`, `registry_adds`) is gone, as HUB lists
`step`, `collection`, `limit` and `plans-limits/1` now. GOALS and Strat2Task changed upstream too (a goal's `concerns` holds its tasks' as well; a task
carries its own `concerns`, a `Role` and `under`), and the fixtures and examples are regenerated from their documents.

### What changed

- **Who does a step.** A step takes its `Role` from the task or tasks under the goal's effect (the goal's `rests_on` names them) whose own `concerns`
  hold its reference: both roles in task ID order; `no task names it` where only the effect names it; no role and one gap (`GAP-role`) without the
  Strat2Task document. Older Strat2Task documents handed in are `unused` (the newest is read).
- **A done step and its lane.** A step whose latest outcome says `done` has `lane` `Already done by record` (outside the hash); its item is
  unchanged, recommendation included, and the lane wins. A deferred step that a done step's slot frees changes, with the cause `outcome` (D5). A done
  step keeps the deferral it had (the cap is counted over the steps that are not done). The headline counts to hand on, deferred and done apart.
- **Headings and words.** The group of a step is the goal's own words and its ID in brackets; `<title> (<token>:<id>)`, `Record <indicator>`; shown
  columns `Module`, `Role`, `Order`, `Deferred by` (then `From`); `Goal` is no longer a shown row, so the goal is read from `rests_on`
  (`goal_of`). The reason is the line under the table (D11).
- **A rejected step stays rejected.** The decision is laid beside the retired step (`Decision`, `rejected`); a retired step with that row keeps its
  pair (goal, library item) and ID, and is neither made again, ranked nor counted for a cap. `ASM-rejected` and `GAP-rejected-<STEP>` say so. A later
  `accept` that is the last decision handed in about it, or a changed title in the catalogue, lets the pair go: a NEW step under a new ID (a retired
  item never returns: 17.4, 17.5), caused by the decision or by the catalogue.
- **`not_taken_in`** in place of `ASM-notin-*`; an incorporated plan is read with `documents_of(exclude=...)`, may be newer or older than the one
  revised, is always in `built_from` and `incorporates` and is never `unused`. Items of it that are not steps (a limit, a collection) are listed
  `not-re-derived`; `replaced` is not used.
- **Answers replay exactly.** An answer is `answer-<asked id>.json` in `built_from` whether handed in under any name or asked for, the `Route`
  `beside` rows are the same either way, and `--out DIR` writes `<document>.answer-<asked id>.json` beside the document (never over a file).
  `--save-answers` is removed. The kit rule `a-saved-answer-replays-exactly` passes (the test runs the kit with `ask=`).
- **Whole catalogues as inputs.** `--catalogue` reads like any input; the spine reads a catalogue up to 16 MiB. A test hands the real catalogues of
  HUNT, HARDEN, ASSESS and CLEAR (made by running each `catalogue --json`) to `plans phase` with GOALS's example document: the 4 library references
  of its goals and the 2 measures become 6 steps with the real titles, in under a tenth of a second (the test prints it); skipped where a sibling is
  absent. An ASSESS ID such as `detect:T1001` splits at the first colon.
- **Limits from the owner's own text.** A line of a plain text becomes a `limit` only through a taken `phase-proposal/1` (`becomes.kind` `limit`);
  untaken it is a `proposed` limit under "Needs a person"; the rest of the lines are ONE gap with the count. It is shown, not applied
  (`ASM-owner-limits`). **Hand-written work:** `plans-item/1` records of kind `work` with a `PLN-nnnn` ID are steps (`From` `hand-written`, ranked with
  their own numbers), resting on the record by `member`, aligned to a goal by `aligns` (`goals:<goal ID>`) or listed apart with a gap. A record with no
  `id` cannot be rested on and is `unused` (the stored records have one; a bare fixture does not).
- **`for`.** A lesson of LEARN is addressed to `plans` by the key `for`; a document with no `for` anywhere is read by the old label.
- **A cause for a catalogue entry** is `record` with no ID (17.5: a catalogue has no `id` of its own); `upstream-item` is for a phase document only. This
  was wrong before and showed only when a revise changed a step because of a catalogue, with the inputs.

### What was still awkward

- **The 60-character heading.** The contract holds a `group` heading to 60 characters (the checker fails a longer one: a hard problem, not a note),
  and a goal's own text is about 105 characters. A heading `<goal's words> [<ID>]` therefore fits only a short goal. Where it does not, the
  period clause GOALS puts first is left to the goal's `Period`, the rest is cut at a word with `...`, and the recommendation's `because` carries the
  whole goal text. Nothing is lost from the document; the heading is shorter than the brief wanted. A longer heading is a contract change.
- **HUB's two checkers disagree about an answer asked for.** The independent checker accepts a `beside` row that names an answer PLANS asked for
  (D9: `answer_rows`); HUB's own `phasedoc.check` has no such exception. So the kit rule `checkers-agree` cannot pass for a plan that asks and lays the
  route beside a step. PLANS keeps the rows (D9 asks for the same rows either way). The kit run with `ask=` uses a goal that names only a kind of
  data, so there is no step to put the route beside; `tests/test_phase_hub.py` pins the one disagreement to exactly that sentence.
- **The kit's two screens.** The kit fails a document of more than two screens (80 lines of sections 1 to 5) as a note. The shipped examples run 72 to
  128 lines in all and 84 for the complete one; the length is only reported, nothing is cut, and the kit runs on small inputs.
- **A retired item never returns**, so "stays retired until a later decision" can only mean a later decision lets a NEW step be made, not that the old
  one comes back. A rejected step that a cap would have counted still counts in the cycle in which it is rejected (the decision is applied last).
- A hand-written step that aligns to no goal has no goal to rank under: it is listed after every goal, with its own numbers where it has them.
  `Module` is the module of its first link, else `no module named`.
- A limit in the owner's words changes nothing: a sentence cannot be parsed into a cap by exact matching, so it is shown and an assumption says so.

### Numbers

Lines of each example (the whole text, the data block is one line) and counts of current steps, gaps and assumptions: complete 84 (6, 0, 2), cycle-2
128 (4, 0, 2), degraded 93 (5, 7, 3), path 104 (6, 5, 3), incorporate-a 74 (4, 3, 2), incorporate-b 72 (3, 3, 2), incorporate 94 (5, 3, 2), supersede 96
(3, 0, 2). Cycle 2 (revise) carries 9 of the 10 items of cycle 1 with the same hash (the done hunt step among them: only its lane changed); 3 of the 9
are retired because GOALS retired their goal; the record step changes (its deferral is freed, cause `outcome`) and one step is added (the lesson's, once a
person took it); `changes` is exactly those 5 rows. 483 tests (448 before).

## Following revision 5 (patch 1)

PLANS follows part 17 revision 5, patch 1 (`part17_revision: 5`, `part17_patch: 1`; `phase.kinds` says `step` and `collection` act, `limit` does not, equal
to HUB's registry): the seven spine files, HUB's `registry.toml` and `contract-17.md` are HUB's again, byte for byte (only the import paths differ in
HUB's own copy, and there is no difference in the files), and the equality tests are kept. They were written after the walk of
one story through the five real libraries (HUB's `tests/loop/REPORT.md`), whose misfits 1, 5, 6, 7 and 8 and the reading in (e) are what this is about.
The walk was run again (`tests/loop/run_loop.py --out <folder>`, read only, the five libraries as processes): see "The loop, walked again" below.

### What changed

- **A lesson reaches PLANS (E1; misfit 1).** `Builder.lessons_early` and `lessons_late` read every item of a handed-in document of another module that
  carries `for` = `plans`, whatever its state (a `retired` one is withdrawn: nothing is proposed), by the spine's own `phasedoc._lessons_for` (a document
  with no `for` anywhere is still read by the shown label `For`). Each lesson is PLANS's own `proposed` row, cause `{kind: lesson, input, id, name}`, and
  an item in state `proposed` (a `limit` where the words say `Add to the prerequisites of`, else a `step`; `detail` `lesson:<library>:<ID>:<12 hex digits
  of its hash>`), with its ID reserved at once so that a person can decide on the row as well as on the lesson. A person's decision about the lesson
  (library `learn`, its ID and its hash: what `hub decision new` writes) or about PLANS's own row accepts or rejects it. An accept applies the two
  wordings LEARN really writes: `Add to the prerequisites of <step>: <what>` makes the limit `<step> waits for: <what>` (and where `<what>` names other
  steps, orders the step after them), `Plan first, before <step>: <what>` makes a new step (`From` `lesson`) ordered before the step, in its goal.
  Anything else, `Reword <step>` included, stays waiting and says `accepted, and this module does not know how to apply it: a person edits the input`
  (the lesson and the decision are `nothing-to-change`). A reject retires the item, removes the row and is not proposed again while the lesson's hash is
  unchanged. A `model:` or `persona:` decision is `counts-for-nothing`, `unused` with `fault: false`, and the row stays. One `read` row for each lesson
  (each copy of it, where a view and the full document are both handed in), one `none-for-this-module` for a LEARN document that holds nothing for
  PLANS; a LEARN document with a lesson is never `unused`. An item that is applied RESTS ON THE DECISION: HUB's checker refuses an item that is not
  `proposed` and rests on an upstream item that is only proposed ("never relied on", 17.8), and a lesson in LEARN's own document is always `proposed`.
- **What "done" means (E6; misfit 7).** `done` and `done-differently` put the step under `Already done by record`, `not-applicable` under `Not applicable
  by record`; `partly` and `not-done` stay planned with the record beside them. A step in a lane does not hold a slot of the cap and is not planned again
  by a plan that supersedes. No hash changes.
- **A carried item (E7; misfit 6).** `not_carried` lists no item whose ID appears again in the document (the limits of a superseding plan).
- **One row for noise (E5; misfit 8).** Rows set aside for the same reason (outcomes, issues, ledgers, folders, catalogues) are one `unused` row
  `{name: "8 outcomes", count, names: the first five, sorted}`; the same gap for several goals (`nomeasure`, `notarget`, `concerns`, `words`, `nostep`, `aligns`)
  is one gap `GAP-<key>` with `items`; one goal alone keeps its own gap and words, so no earlier text changed. An `unused` row names a folder member by its path.
- **Layout 4.1 (misfit 5).** The spine prints each table's line under that table, lists a proposed child once, and allows a heading of 160 characters; the
  heading is the goal's words, whole, and its ID in brackets (the cutting with `...` is kept only for a goal whose words and ID pass 160).
- **Forms (E9), help and catalogues (E8).** `plans outcome new DOCUMENT ITEM` and `plans issue new DOCUMENT [ITEM]` fill the item, its hash, the
  document's and a ready `id` in (a `limit` gets the first comment line); `--library --item --sha256` still works. `plans phase --help` exits 0 and a
  catalogue is a positional input: the kit passes `a-catalogue-is-an-input`, `phase-help-works` and both lesson rules.
- **A catalogue with no hash.** The kit's own invented snapshot carries no `content_sha256`; PLANS used to call any snapshot it could not believe a
  fault (exit 3). Now only a snapshot that says what it is made of and is wrong is a fault (the existing test holds that); one with no hash is `unused`
  with `fault: false`, and `GAP-nocat-<token>` says the one handed in cannot be used.
- **Tests that said the old thing.** Changed, each because the contract moved and not to make a test pass: the spine says revision 5, patch 1; the heading
  test (`60` is `160`, and the long goal now needs 160+ characters to be cut); the test that pinned the one disagreement of HUB's two checkers about an
  answer asked for (HUB 4.1 E1 fixed it: both accept); the copy of GOALS's cycle-2 example (the sibling's file changed). The examples are regenerated.

### The loop, walked again

`run_loop.py` asserts that `outcome new` leaves a `# id = ""` line to uncomment; every form of PLANS now fills the id in (E9), so the walk was run through
a copy of the script's source with that one assertion skipped (HUB is unchanged). Read in PLANS's cycle-2 document (`PLANS_20261222T110000Z.md`): LEARN's
proposal for `plans` (`PRP-0001`, state `proposed`, "Add to the prerequisites of STEP-0001: There is no runbook for removing a scheduled task.") is
read; the owner's decision (made on the hub's own form) makes `LIM-0005`, "STEP-0001 waits for: There is no runbook for removing a scheduled task.",
`changes` row `LIM-0005 added`, cause `{kind: decision, id: dec-c2-owner}`, `also` `{kind: lesson, id: PRP-0001}`; the model's decision (about a lead)
is `read` `counts-for-nothing`, `unused` with `fault: false`, and its row stays; HUB's checker, alone and with the inputs, finds no problem in the three
plans of the walk. The loop closes.

### What is still awkward

- **Every lead and every look is a row too.** The contract reads every item of LEARN's document that is `for` `plans`, and LEARN addresses its
  leads ("Look into STEP-0001 of plans.") and its looks to `plans` as well as its proposals. So the cycle-2 plan of the walk has ten `proposed`
  rows under "Needs a person", seven leads and three looks, none of which any wording of LEARN's tells PLANS how to apply; the plan grows from 139 to 201 lines
  (cycle 3 from 125 to 170). Only reported, nothing is cut. A way out is LEARN's or the contract's: address only proposals to a module.
- **Only two wordings are applied**, and only to a step that is current in the earlier plan: a lesson that names a step PLANS does not have (LEARN's own
  example names `PLN-0004`) stays waiting with the message. `<what>` of a prerequisite is LEARN's issue text, not a step title, so the new step of
  `Plan first` has that text as its words (the lesson's whole sentence).
- **An applied lesson not handed in again** is carried as it was (not handed in is not taken back): a step of a lesson is then not ranked again,
  and so does not follow a changed goal, until LEARN's document is handed in once more. A plan that supersedes carries the same rows as they were.
- **The decision on PLANS's own row** needs the row's ID in a plan that was made; in the same run the ID is known because it is reserved before any new
  step is numbered, so the number of an ordinary new step is now after those of the lessons.
- **Lessons in two LEARN documents.** The newest copy (by `made_at`, then hash) says the lesson's state; every copy has its `read` row.
- **A merged gap loses its goal's words.** `GAP-nomeasure` says `goals have no measure` and lists the goals; one goal alone keeps the old sentence.
- **The hub's loop runner and the filled-in id** (above).
- **A heading over 160** is still cut with `...` (a goal of 200 characters and an ID); the contract has no way for it.

### Numbers

Lines of each example (the whole text, the data block is one line), current steps, gaps, assumptions, and screens of sections 1 to 5 (the legend not
counted): complete 84 (6, 0, 2; 2), cycle-2 152 (3, 0, 2; 3), degraded 93 (5, 7, 3; 3), path 105 (6, 5, 3; 3), incorporate-a 74 (4, 3, 2; 2),
incorporate-b 72 (3, 3, 2; 2), incorporate 94 (5, 3, 2; 2), supersede 91 (3, 0, 2; 2). Cycle 2 grew from 128 to 152 lines because it now holds a second
LEARN document, a person's accept, a model's decision and the rows of two lessons. `planslib/phase.py` is 1,886 lines (1,577 before), `planslib/phasecmd.py`
209. The loop's PLANS documents: 107, 201 and 170 lines (107, 139 and 125 before). 505 tests (483 before), 22 of them in `tests/test_phase_rev5.py`.

## Following patch 5.2

PLANS follows part 17 patch 5.2 (`part17_revision: 5`, `part17_patch: 2`): the seven spine files, `registry.toml` and `contract-17.md` are HUB's again (byte for
byte; the equality tests are kept). What changed in the library: an item `for` `plans` becomes PLANS's own `proposed` row only when it carries `asks: change`
(`Builder.lessons_early` splits what `phasedoc.asks_of` calls attention off at once); the others are one `read` row `noted` with `from` and `text` and a line under
`### For your attention` (the spine derives and prints it), plus ONE assumption when any had no `asks`; a decision about such an item is `read`
`nothing-to-change` (`counts-for-nothing` for a model) and is consumed; the decisions about another module's items are one `unused` row (`count`, `names`).
Everything about `asks: change` lessons is as built: an accept applies, a reject removes the row, a model's decision counts for nothing.

- **Tests.** The helpers that write LEARN-shaped documents now write `asks: change` (the contract moved, the assertions did not); the spine tests say patch 2;
  `tests/test_phase_rev52.py` is new (6 tests: the noted row and the line, no `asks` and one assumption, a proposal with no `asks` is not proposed, a decision about
  an attention item, the closing case with a person's accept making the limit with the decision as cause and the lesson in `also`, the one `unused` row).
  The documents of that file are judged by HUB's independent checker. 511 tests (505 before).
- **Examples.** `inputs/learn/` stays GOALS's copy (held equal where GOALS is beside); the generator makes `inputs/derived/LEARN_20261216T090000Z.md` from it with
  `asks: change` on its two proposals and one lead (`LED-0003`) that asks for attention, and the cycle-2 example hands that one in: the lead is shown under
  `### For your attention`. Cycle 2 is 157 lines (152 before); the other examples are unchanged. HUB's independent checker, alone, with the inputs and with the
  registry, and the whole kit (`an-item-for-attention-is-not-a-decision` included) find nothing.
- **The loop, walked again** (`tests/loop/run_loop.py --out <folder>`, read only, LEARN already writing `asks`): the cycle-2 plan is 189 lines (it was 206), and
  "Needs a person" holds 11 rows as before, but one is a `Take or leave` row (LEARN's second proposal, `STEP-0010`) and ten are lines under `### For your
  attention` (seven leads, three looks); the owner's accept of the first proposal makes `LIM-0005` (cause the decision, the lesson in `also`), the model's counts
  for nothing; cycle 3 is 144 lines; the replay is byte-identical. The one decision about another module (the confirmation of `T-07`) is one `unused` row, as before;
  it would be a counted row from two. Only reported: nothing was cut.

## What is pinned to the hub

The spine code is held byte-equal to HUB's; `registry.toml` is a consistent part of HUB's (every entry it holds equals HUB's, HUB may hold more); `contract-17.md` equals HUB's while both report the same `part17_revision` and `part17_patch`.
No other HUB document is copied: see HUB's `docs/adopting.md`, section 10 "What a library pins, and what it does not".

## Following revision 6 (delegated decisions), version 0.2.0

PLANS follows part 17 revision 6, patch 0 (`part17_revision: 6`, `part17_patch: 0`, `phase.decisions: "delegable"`): the seven spine files, `registry.toml` and
`contract-17.md` are HUB's again (the import lines were already HUB's). What changed in the library: every decision read goes through `Builder.counted`, which is
`records.counts(decision, {library, kind, change}, inputs)` and nothing else; the `read` row of one that counts under an entry carries `under`; the `changes` row
cites the decision and has the lesson and `{record, <list>, <entry>}` in `also`; a list and a level are marked used, never `unused`; `Builder.same_item` puts the
`Also about this item` rows and the one gap. Choices made where the text left room: (1) the kind a lesson's decision is asked about is the kind of the row the
lesson is while it waits (a prerequisite is a `limit`), else the kind of the item its `concerns` entry `plans:<ID>` names, else none (an entry that asks for a kind is
then not matched, so a delegate's decision handed in again in a later cycle, when no row of the document is the lesson, counts for nothing): this is how HUB's
independent checker reads it, although the worked example of HUB's `adopting.md` section 11 says `step` for a prerequisite; (2) the item a row concerns for the same-item rule is the step its wording names, else its `concerns` entry `plans:<ID>`, else its `About` row (LEARN's real
retire proposal has only the `About` row); (3) only rows from lessons count for the rule, not a limit taken from the owner's words by a `phase-proposal/1`;
(4) a decision whose `as_role` is no token is not whole: PLANS lists it `unused` with `fault: true` and HUB's independent checker expects `fault: false` and a
`read` row, so the one test of that case does not use the checker. A document made with no list is byte-identical to what 0.1.0 wrote except the version in its
header and the hashes that follow from it; the one other difference is the reason word under `unused` for a model's decision (the rule's: `no list of authorized actions was handed in`).
The kit passes all its rules; `a-saved-answer-replays-exactly` is `not run` without `--ask` words, `a-view-is-not-a-case-document` has no view, and
`rows-about-the-same-item-are-named-beside-each-other` finds no two rows with an `item` (PLANS's rows are new items) and passes with its note. Tests: 11 new in
`tests/test_phase_rev6.py`.
A second finding, found by HUB's loop test `test_the_plans_documents_pass_both_checkers_with_their_inputs` (plans-3, the supersede run): a plan that supersedes
carried verbatim a step an earlier decision had planned first, resting on the old GOALS document that is not handed in. It is now left out and listed under
`not_carried` (`no-longer-serves-a-goal`) when no spec makes it again; a person's accept did the same before, the walk only never exercised it.

## Following patch 6.1 (`part17_patch: 1`), version 0.2.1

The spine files and `contract-17.md` are HUB's again. What changed: (P1) the kinds `counts` is handed are those of the EXISTING items a lesson names in `concerns` as
`plans:<ID>` (`phasedoc.lesson_concerns`), else the kind of the row the lesson is while it waits; the fallbacks through the lesson's wording and its `About` row are
gone, LEARN being changed to always name the step in `concerns` (P2). A lesson that adds a prerequisite to a step therefore concerns the step (kind `step`). (P3)
`Also about this item` rows are `{label, id, text}` with no `input`, made afresh for each document (every old one is dropped, `merge_beside` ignores them); they sit
on each row and, because HUB's kit looks for them there, on the existing item the rows are about. (P5, P6) every reason is the rule's, word for word; a decision
`records.problems` faults is `unused` with `fault: true` and no `read` row (HUB's checker now agrees, so that test uses it). (P7) a decision whose lesson is not handed in
is not asked of `counts`.
P4 was narrowed by HUB the same day (`docs/revision-6.md`, "Patch 1, corrected the same day"): the rows beside each other are those waiting or applied in THIS document; a row applied earlier and only carried is not named (both checkers accept an `Also about this item` id only for a `proposed` row or the item of a `changes` row), and a lesson accepted in one cycle and a proposal about the same item in a later one are not named beside each other. PLANS does exactly that, putting the rows on the concerned item and on each row.
Also found: HUB's independent
checker (`lint._known_items`) tests `leaf.kind == "document"` where its leaves say `phase-document`, so it never reads the superseded plan's items as known (the supersede
test uses an entry with no `about_kind` for that reason). The shipped GOALS and Strat2Task copies were refreshed from the GOALS repository's working tree (GOALS 0a07535, Strat2Task c832312, both clean; unchanged). A document made with no list differs from the last commit only in the version line and the hashes that follow from it.


## Following patch 6.2 (`part17_patch: 2`), version 0.2.2

`phasedoc.py` and `contract-17.md` are HUB's again (Q1: the document's own `made_at` is kept whole when strings are set aside; no change in the module). Q2: the same-item gap is
now ONE gap for each item the rows concern, `GAP-same-item-<ID>`, text `these concern <ID> and may not all be wanted` (`plans:<ID>` where the item is not in the document),
closes `decide which of them is wanted; deciding one does not decide the other`, `items` the row IDs. Own fix: a step's own score and its measure's score no longer sit
under one label: `Scored (step)` and `Scored (measure <ID>)` (`Scored (measure)` where the ID would not fit the 40 characters a label holds). Every other `beside` or
`shown` label PLANS prints is either one row per label or (`Outcome`, `Issue`) one row per record, each with its own `id` and `input`; `Route` rows each name their kind of data.
The shipped GOALS and Strat2Task example copies were taken again from GOALS 65d87b6 (its `documents`, `upstream`, ledger and LEARN example), Strat2Task being at 745667e.

## Version 0.2.3

A measure's score row is always labelled `Scored (measure)` and its text starts with the measure's ID (`credential-store-reads: not-met`), so a long ID is no longer lost from the label; a step's own score is `Scored (step)`; the examples are made again.
