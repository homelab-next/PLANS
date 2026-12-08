# The phase document of PLANS: the hand-off for whoever reads a plan next

For the author of whatever reads `PLANS_<time>.md`: HUNT, CLEAR, HARDEN, ASSESS, DETECT, DISSECT, ASQ or PUBLISH (what a step is handed to),
EVAL (the measures a plan records), LEARN, and the hub or the person who runs the loop. It says what `plans phase` hands back: every item
kind, its ID shape, and the keys each carries. The contract is `contract-17.md` (revision 4); `phase-spec.md` says what the module does; this
says what you can rely on when you read the data block (the last section of the document, a `phase-document/1`). Read the data, never the
text above it. Where a key is absent, nothing was said.

## Items

An item is never dropped, only retired. A step, collection or limit that is carried forward has the same `sha256` in the next cycle.

| Kind | ID shape | What it is | Keys beside the common ones |
|---|---|---|---|
| `step` | `STEP-` and 4 or more digits, kept across cycles | one thing to do toward one goal, by one library item (or: record the goal's measure; or: work a person wrote by hand). The same step while it serves the same goal by the same library item; an ID is never reused | `detail`, `group`, `concerns`, `shown`, `recommended`, `because`, `measure`, `beside`, `lane` |
| `collection` | `COL-` and 4 or more digits | a question to answer from a source: the best route PATH found to a kind of data a goal names | `detail`, `group`, `shown`, `recommended`, `because` |
| `limit` | `LIM-` and 4 or more digits | a limit or consideration in force: a cap of steps per goal, a kind of data on hand, an exclusion, a wait, an order, the ranking of a goal, or a limit in the owner's own words | `detail`, `group` |

The common keys are `id`, `kind`, `text` (one line, `carried: true`), `state`, `rests_on` and `sha256`. A proposed step (a lesson of LEARN addressed
to `plans`, waiting for a person) is a `step` with `state: proposed`, `detail` `proposal:<PRP id>` and no goal. The registry
(`planslib/spine/data/registry.toml`, entry `plans`) is HUB's, unchanged: it holds all of the above, and the record schema `plans-limits/1`
(revision 4, D2). Nothing is added to it here.

## What a step says

`text` is `<title from the catalogue> (<token>:<id>)` for a library item (`Scheduled Task (clear:T1053.005)`), `Record <indicator>` for the step that
records a goal's measure (`Record count at the weekly check`) and a hand-written step's own title. It never names the goal: the heading does.

`group` is the goal's heading: the goal's own words from the GOALS document, then its ID in brackets (`Known tasks [GOAL-LOE-0001-E-01]`). The contract
holds a heading to 60 characters (17.3), so where the whole does not fit, the period clause GOALS puts first (`By the end of <period>: `) is left to
the goal's `Period` and the rest is cut at a word with `...`; the recommendation's reason (`because`) then carries the goal's whole text, so no
word of it is lost. The goal's ID is in `rests_on` and in the heading, so a program reads the goal from `rests_on`, never from the heading.

## The keys, and what each means

- **`detail`** (all three kinds): the key of the item, data for programs, never printed. A step: the library item (`hunt:T1053.005`), or
  `measure:<id>` for the step that records the goal's measure, or `item:<PLN id>` for hand-written work, or `proposal:<id>`. A collection:
  `path:<type>`. A limit: `cap`, `have:<type>`, `exclude:<ref>`, `wait:<ref>><ref>`, `order`, `rank:<goal>`, or `owner:<ln-id>` (a limit in the
  owner's words). A step is the same step across cycles while goal and `detail` are the same.
- **`group`**: the heading under which the item is printed: the goal's heading (above) for a step and a collection, `Not aligned to a goal` for hand-written
  work that names no goal of the document, `Limits in force` for a limit, `Proposed by a lesson` for a proposed step. There is no `under`: the goal is an
  item of GOALS's document, not of this one (17.3, D12: `under` names items of the same document).
- **`rests_on`**: for a step, the goal (`{input: the GOALS document's data hash, id: the goal's ID}`), the catalogue entry, the Strat2Task tasks its
  role came from, the plan it was taken in from (incorporate), the earlier plan's step it keeps the ID of (supersede), a hand-written work record
  (`{input: its folder, id: PLN-nnnn, member: the record's hash}`). A limit from the owner's words rests on the line of the text (`ln-` and 12 digits).
- **`concerns`**: the library item reference and the goal's subject words, sorted (a hand-written step: its links). The record step carries the words only.
- **`shown`** (printed as columns; in the hash), at most four columns, in this order: `Module` (the module to hand it to), `Role` (see below), `Order`
  (the arithmetic of the goal's rank, `3×4 + 2×5 − 1×2 = 20`, with `(defaults)` where no ranking input was given; then the place in the mini-loop, then
  `; after STEP-nnnn` for a wait), `Deferred by` (the `LIM-` ID of the cap, only where deferred); then `From` (`hand-written`, or the name of the plan
  a step was incorporated from) is the fifth and is printed on the line under the table. A collection shows `Module` (PATH) and `Route`.
- **`Role`, who does a step**: where the Strat2Task document is among the inputs, a step made from a goal's `<token>:<id>` takes its role from the
  task or tasks under the goal's effect (the goal's `rests_on` names its tasks) whose own `concerns` hold that reference; two tasks give both roles, in
  task ID order (`Infrastructure Support; Threat Analysis`); a reference only the effect names has no task and the cell says `no task names it`. The
  record step and a hand-written step have no role. Without the Strat2Task document there is no `Role` and ONE gap for a person says
  `hand in the Strat2Task document to see which role does each step`.
- **`recommended`** and **`because`**: every step a limit does not defer is recommended, with the reason, to hand to the module its `Module`
  names (the reason is printed on the line under the table, `Why: ...`; there is no `Why` column). `recommended` is a hashed field and does NOT depend
  on what was recorded: a step whose record says done keeps its recommendation, text and hash exactly. **The lane wins**: where the lane says
  `Already done by record`, the step is not to be handed on, whatever `recommended` says.
- **`lane`** (revision 4, D6; outside the hash, never a change): `Already done by record` for a step whose latest handed-in outcome says `done`. The
  record is named in the step's `beside` (`Outcome`). The step is listed under its own line `*Already done by record*` after the steps with no lane,
  it is not counted for the cap and the headline counts it apart. A step that was deferred and is then recorded as done keeps its deferral: only
  the lane changes. When the record is not handed in again the lane stays (a step not derived now keeps what it had); when a later outcome says
  something else the lane goes.
- **A cap freed by a done step** lets a deferred step of the same goal become planned: that OTHER step changes (`Deferred by` goes, it becomes
  recommended) and its `changes` row has the cause `outcome`, the record of the done step (D5). The done step itself has no row.
- **`measure`** (the record step): the goal's own measure, copied, so that EVAL is handed one.
- **`beside`** (outside the hash, never a change): `Outcome` (`<result>` or `<result>: <what>`; the last row is the latest), `Issue`, `Scored` (a
  row of an EVAL ledger about the step or the measure, `id` its citable row ID), `Route` (the pivots of PATH's best route and the hop count; the
  same rows whether the answer was handed in or asked for, D9) and `Decision` (`rejected` or `rejected: <reason>`, on a step a person rejected). Each
  row has `text` (carried), `input` (the hash of the record) and, where it has one, `id`.

## What a person rejected stays rejected

A step a person's decision rejected is retired, with the decision laid beside it (`Decision`). When its goal is derived again (the same GOALS
document, or a newer one that names the concern afresh) the pair (goal, library item) keeps that retired ID and stays retired: no step is made, ranked
or counted for a cap. The document says so: the assumption `ASM-rejected`, and a gap for a person, `GAP-rejected-STEP-nnnn`, `STEP-nnnn was rejected
and its goal still names it: decide again`, listed under "Needs a person". What lets the pair go is a later decision of a person (an `accept` that is
the last decision handed in about the retired step: then a NEW step is made under a new ID, with that decision as its cause, and the old one stays
retired) or a changed library item (the catalogue's title for it differs from the retired step's words). A changed GOALS document is not enough.

## What `arguments` holds

`arguments` is present only when an argument decided what the document says: `have` (the kinds of data on hand given with `--have`, sorted),
`criteria` (the ID given with `--criteria`), `incorporate` (the names of the files given) and `supersede` (the name of the plan replaced).
Replay needs them. File NAMES only, never a path.

## A small excerpt

A step of the first invented cycle (`planslib/data/phase-examples/documents/complete/`) and two of the second (`.../cycle-2/`): the step that is done,
with its lane and the record beside it, and the record step, with an outcome and a ledger row beside it. The hashes are cut, and `rests_on`,
`carried` and `sha256` are left out, here; a test holds this excerpt to the shipped documents.

```json
{"because":"hand it to CLEAR next, if no outcome beside it says done: GOAL-LOE-0001-E-01 (\"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained.\") concerns clear:T1053.005, and the clear catalogue holds it","concerns":["clear:T1053.005","scheduled-tasks"],"detail":"clear:T1053.005","group":"Every new scheduled task on a... [GOAL-LOE-0001-E-01]","id":"STEP-0001","kind":"step","recommended":true,"shown":[{"label":"Module","text":"CLEAR"},{"label":"Role","text":"Incident Response"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 2 of 4"}],"state":"current","text":"Scheduled Task (clear:T1053.005)"}
{"because":"hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0001-E-01 (\"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained.\") concerns hunt:T1053.005, and the hunt catalogue holds it","beside":[{"id":"out-hunt-done","input":"e0453fc0...","label":"Outcome","text":"done"}],"concerns":["hunt:T1053.005","scheduled-tasks"],"detail":"hunt:T1053.005","group":"Every new scheduled task on a... [GOAL-LOE-0001-E-01]","id":"STEP-0002","kind":"step","lane":"Already done by record","recommended":true,"shown":[{"label":"Module","text":"HUNT"},{"label":"Role","text":"Threat Analysis"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 1 of 4"}],"state":"current","text":"Scheduled Task (hunt:T1053.005)"}
{"because":"hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0001-E-01 (\"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained.\") has a measure to record","beside":[{"id":"out-record-partly","input":"85ffdf6c...","label":"Outcome","text":"partly: The weekly check was made once."},{"id":"ROW-goals-unexplained-scheduled-tasks","input":"07abed97...","label":"Scored","text":"partly"}],"concerns":["scheduled-tasks"],"detail":"measure:unexplained-scheduled-tasks","group":"Every new scheduled task on a... [GOAL-LOE-0001-E-01]","id":"STEP-0003","kind":"step","measure":{"id":"unexplained-scheduled-tasks","indicator":"count at the weekly check","kind":"moe","target":0,"target_in_words":null},"recommended":true,"shown":[{"label":"Module","text":"EVAL"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); after the mini-loop"}],"state":"current","text":"Record count at the weekly check"}
```

## The rest of the document, as it matters to a reader

- **`gaps`**, each with `closes` and `for`: `GAP-nocat-<token>` (`no catalogue of <token> was handed in`, for `hub`), `GAP-notin-<ref>`
  (`<ref> is not in the <token> catalogue`), `GAP-words-<goal>` (`goal <id> names nothing a catalogue holds`), `GAP-concerns-<goal>` (`goal <id>
  does not say what it concerns`), `GAP-nostep-<goal>`, `GAP-nomeasure-<goal>`, `GAP-notarget-<goal>`, `GAP-role` (once: `hand in the Strat2Task
  document to see which role does each step`, for a person), `GAP-rejected-<STEP>` (see above), `GAP-aligns-<PLN>` (`<PLN> aligns to no goal of this
  document`: hand-written work), `GAP-lines-<file>` (`N lines of <file> were not turned into a limit`: one gap with the count), `GAP-path-<type>` (`PATH
  was not asked: hand in its answer, or name its command`, for `path`, with `question`), `GAP-unreach-<type>` (PATH's own reason), `GAP-have`,
  `GAP-nogoals`, `GAP-kept` (items kept as they were because their inputs were not handed in again), `GAP-waitcycle-<goal>`, `GAP-criteria`.
- **`assumptions`**: `ASM-rank-defaults`, `ASM-catalogue-current`, `ASM-have`, `ASM-concerns-dropped-<goal>`, `ASM-rejected` (a new GOALS document does not
  bring a rejected step back) and `ASM-owner-limits` (a limit in the owner's words is shown, not applied: only a `plans-limits/1` record changes the plan).
- **`asked`**, **`answers`**: one question `ASK-path-<type>` for each `path:<type>` a goal names; an answer names the question and the canonical-JSON hash
  of what came back. An answer is a `built_from` row of kind `answer` named `answer-<asked id>.json` whether it was handed in (under any file name) or
  asked for, and with `--out` each answer obtained is saved beside the document as `<document name without .md>.answer-<asked id>.json` (never over
  one that exists). Those files handed in again with no command give the SAME BYTES (D9).
- **`changes`**: exactly the items whose hash or state differ from the earlier document, each with a cause (`upstream-item` for a goal, a Strat2Task task
  or a step of an incorporated plan; `record` for a catalogue (no ID: a catalogue has none of its own), a limits or criteria record or a work record;
  `outcome`; `answer`; `decision`; `proposal` and `owner-line` for a limit from the owner's words). **`not_carried`** (supersede):
  `no-longer-serves-a-goal`, `done-by-record` (with `by`) or `not-re-derived`. **`not_taken_in`** (incorporate, D10): for each incorporated plan, each
  current item nothing rests on, with its old text and why: `serves-no-goal`, `done-by-record`, `no-longer-in-the-catalogue`, `not-re-derived`. A plan
  may be incorporated whether it is newer or older than the one revised; it is in `built_from` and is never `unused`.
- **Limits in the owner's words**: a plain text file of limits is carried as numbered source lines; a line becomes a `limit` item only through a
  `phase-proposal/1` (`becomes.library` `plans`, `kind` `limit`) that a person took (`taken_by`); a proposal nobody took gives a limit in state `proposed`,
  listed under "Needs a person"; lines nobody turned into anything are ONE gap with the count.
- **Hand-written work**: PLANS's own `plans-item/1` records of kind `work` (with an `id` of the shape `PLN-nnnn`) in a handed-in folder are steps with
  `From` `hand-written`, ranked with the rest (its own `impact`, `urgency` and `effort`, else the defaults), each resting on its record (`member`), aligned to
  a goal where its `aligns` names one (`goals:<goal ID>`) and listed under `Not aligned to a goal` with a gap where it does not.
- **Lessons**: an item of LEARN's document is addressed to `plans` by its key `for`; a document with no `for` on any item is read by the shown label `For`.
- **`unused`**: what was understood and set aside (an outcome for no step, an EVAL ledger with no row for a step, a model's decision) with
  `fault: false`; what could not be used at all with `fault: true`. The exit code is 3 for those.

What this module does NOT say: that a goal is met, or which library item is best: it matches the goal's own words, exactly, and says so where it cannot.
That a step was done is the record's word, laid beside it and shown by the lane.
