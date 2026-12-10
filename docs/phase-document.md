# The phase document of PLANS: the hand-off for whoever reads a plan next

For the author of whatever reads `PLANS_<time>.md`: HUNT, CLEAR, HARDEN, ASSESS, DETECT, DISSECT, ASQ or PUBLISH (what a step is handed to),
EVAL (the measures a plan records), LEARN, and the hub or the person who runs the loop. It says what `plans phase` hands back: every item
kind, its ID shape, and the keys each carries. The contract is `contract-17.md` (revision 6, patch 2); `phase-spec.md` says what the module does; this
says what you can rely on when you read the data block (the last section of the document, a `phase-document/1`). Read the data, never the
text above it. Where a key is absent, nothing was said.

## Items

An item is never dropped, only retired. A step, collection or limit that is carried forward has the same `sha256` in the next cycle.

| Kind | ID shape | What it is | Keys beside the common ones |
|---|---|---|---|
| `step` | `STEP-` and 4 or more digits, kept across cycles | one thing to do toward one goal, by one library item (or: record the goal's measure; or: work a person wrote by hand). The same step while it serves the same goal by the same library item; an ID is never reused | `detail`, `group`, `concerns`, `shown`, `recommended`, `because`, `measure`, `beside`, `lane` |
| `collection` | `COL-` and 4 or more digits | a question to answer from a source: the best route PATH found to a kind of data a goal names | `detail`, `group`, `shown`, `recommended`, `because` |
| `limit` | `LIM-` and 4 or more digits | a limit or consideration in force: a cap of steps per goal, a kind of data on hand, an exclusion, a wait, an order, the ranking of a goal, or a limit in the owner's own words | `detail`, `group` |

The common keys are `id`, `kind`, `text` (one line, `carried: true`), `state`, `rests_on` and `sha256`. An item that waits for a person because of a lesson
(an item of another module's document addressed to `plans`, see "Lessons") is a `step`, or a `limit` where the lesson is a prerequisite, with
`state: proposed`, `detail` `lesson:<library>:<its ID>:<12 hex digits of its hash>` and no goal. The registry
(`planslib/spine/data/registry.toml`, entry `plans`) is HUB's, unchanged: it holds all of the above, and the record schema `plans-limits/1`
(revision 4, D2). Nothing is added to it here. `describe` says `part17_revision: 5`, `part17_patch: 1` and, under `phase.kinds`, `{kind, acts}`
for each item kind: a `step` and a `collection` are things an operator does and writes an outcome against (`acts: true`), a `limit` is not
(`acts: false`); the flags are the registry's.

## What a step says

`text` is `<title from the catalogue> (<token>:<id>)` for a library item (`Scheduled Task (clear:T1053.005)`), `Record <indicator>` for the step that
records a goal's measure (`Record count at the weekly check`) and a hand-written step's own title. It never names the goal: the heading does.

`group` is the goal's heading: the goal's own words from the GOALS document, whole, then its ID in brackets (`Known tasks [GOAL-LOE-0001-E-01]`).
Since 4.1 (E3) the contract holds a heading to 160 characters, and a goal's text is about 105, so the heading is printed whole and is never cut with
`...`. Only a goal whose words and ID together pass 160 characters cannot be one heading: the period clause GOALS puts first (`By the end of
<period>: `) is left to the goal's `Period`, the rest is cut at a word with `...`, and the recommendation's reason (`because`) carries the goal's whole
text, so no word of it is lost. The goal's ID is in `rests_on` and in the heading, so a program reads the goal from `rests_on`, never from the
heading. Since 4.1 (E4) the line under a table (`<ID>: Why: ...; Outcome: ...`) is printed under THAT table, not at the end of the goal.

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
- **`lane`** (revision 4, D6; outside the hash, never a change; what "done" means is revision 5, E6): `Already done by record` for a step whose
  latest handed-in outcome says `done` or `done-differently` (what differed is in the `Outcome` row beside it), and `Not applicable by record` for
  one that says `not-applicable` (no work is owed). `partly` and `not-done` leave the step planned, with the record beside it and no lane. The record
  is named in the step's `beside` (`Outcome`). The step is listed under its own line `*<lane>*` after the steps with no lane, it is not counted for
  the cap and the headline counts each lane apart. None of this changes the step's hash. A step that was deferred and is then recorded as done keeps its deferral: only
  the lane changes. When the record is not handed in again the lane stays (a step not derived now keeps what it had); when a later outcome says
  something else the lane goes.
- **A cap freed by a step in a lane** lets a deferred step of the same goal become planned: that OTHER step changes (`Deferred by` goes, it becomes
  recommended) and its `changes` row has the cause `outcome`, the record of the done step (D5). The done step itself has no row.
- **`measure`** (the record step): the goal's own measure, copied, so that EVAL is handed one.
- **`beside`** (outside the hash, never a change): `Outcome` (`<result>` or `<result>: <what>`; the last row is the latest), `Issue`, `Scored (step)` or `Scored (measure)` (a
  row of an EVAL ledger about the step itself or about its measure, each labelled by what it is about; the measure's ID starts the text of a measure row (`<ID>: <score>`), so the label is always plain; `id` its citable row ID), `Route` (the pivots of PATH's best route and the hop count; the
  same rows whether the answer was handed in or asked for, D9) and `Decision` (`rejected` or `rejected: <reason>`, on a step a person rejected). Each
  row has `text` (carried), `input` (the hash of the record) and, where it has one, `id`.

## What a person rejected stays rejected

A step a person's decision rejected is retired, with the decision laid beside it (`Decision`). When its goal is derived again (the same GOALS
document, or a newer one that names the concern afresh) the pair (goal, library item) keeps that retired ID and stays retired: no step is made, ranked
or counted for a cap. The document says so: the assumption `ASM-rejected`, and a gap for a person, `GAP-rejected-STEP-nnnn`, `STEP-nnnn was rejected
and its goal still names it: decide again`, listed under "Needs a person". What lets the pair go is a later decision of a person (an `accept` that is
the last decision handed in about the retired step: then a NEW step is made under a new ID, with that decision as its cause, and the old one stays
retired) or a changed library item (the catalogue's title for it differs from the retired step's words). A changed GOALS document is not enough.

## Lessons that arrive

An item of another module's document (LEARN's) that carries `for` = `plans` is addressed to this module and says what it asks (patch 5.2, H1): `asks: "change"` or
`asks: "attention"`. Only `asks: change` is a lesson in the sense below. An item that asks for attention, or says nothing, is NOT put up for a decision: it makes
no `proposed` row and no `changes` row, and is one `read` row `{kind: lesson, input, id, effect: "noted", from: <the sending library>, text: <the item's text>}`,
printed as `<from> <ID>: <text>` under `### For your attention` at the end of section 2 (the rows of `for_a_person` of the kind `attention`). Where any such item
said nothing, ONE assumption (`stands_for` `an item that is for this module and does not say what it asks`) says it was read as asking for attention. A person's
decision about such an item changes nothing and is `read` `nothing-to-change` (`counts-for-nothing` when a model made it). What follows is about `asks: change`.

An item of another module's document (LEARN's) that carries `for` = `plans` and `asks: change` is a lesson addressed to this module. PLANS reads EVERY such item,
whatever its state: `proposed` is the normal state in LEARN's own document (nobody has taken it yet) and says nothing about whether PLANS should read
it; a `retired` one is withdrawn and proposes nothing. A document with no `for` on any item is read by the old shown label `For`. For each lesson PLANS
makes its OWN `proposed` row, caused by `{kind: "lesson", input: the document's data hash, id: the item's ID}`, with the item that row would make
(`proposed`, listed under "Needs a person"), and writes a `read` row for it. It changes nothing by itself.

A person's `phase-decision/1` ACCEPTS or REJECTS it in either of two ways: about the lesson item (`about`: library `learn`, the item's ID and its own
hash: `hub decision new LEARN-DOCUMENT PRP-0001` fills it) or about PLANS's own proposed row (library `plans`, the row's ID). Only a `person:` counts: a
`model:` or `persona:` decision is `read` with `counts-for-nothing`, is `unused` with `fault: false`, and the row stays. A decision whose hash is not the
lesson item's is `stale`.

What an accept applies is what PLANS knows how to apply, in the words LEARN writes its proposals in:

| LEARN writes | Accepted, it makes |
|---|---|
| `Add to the prerequisites of <step>: <what>` | a `limit`, `<step> waits for: <what>`; where `<what>` names other steps of the plan (`STEP-nnnn`) the step is ordered after them, as for a wait of a limits record |
| `Plan first, before <step>: <what>` | a new `step` (`From` `lesson`, no module named) in the goal of `<step>`, ordered before it (`<step>` shows `after STEP-nnnn`) |
| `Reword <step>: <what>` and any other | nothing: a step's words come from the catalogue. The row stays and says `accepted, and this module does not know how to apply it: a person edits the input`; the lesson and the decision are `nothing-to-change` |

An item that is applied has the decision as its cause and the lesson in `also`; it rests on the decision (a lesson that is only proposed is never
relied on, 17.8). A reject removes the row; the item it would have made is retired (resting on the decision), and the lesson is not proposed again
while its hash is unchanged: new words are a new lesson. Every lesson addressed to PLANS has a `read` row (`proposed`, `applied`, `rejected`,
`nothing-to-change`, `stale`, `counts-for-nothing`, or `noted` for an item that asks for attention); a LEARN document that holds nothing for PLANS has ONE row, `none-for-this-module`, whose `id` is
the document's name. A LEARN document is never `unused`. From the second cycle of the invented example (`.../cycle-2/`): the change a person's accept
made, the row that waits because only a model "accepted" it, and the `read` rows. A test holds these lines to the shipped document.

```json lesson
{"also":[{"id":"PRP-0003","input":"ac376504...","kind":"lesson","name":"LEARN_20261217T090000Z.md"}],"cause":{"id":"dec-lesson-owner","input":"76af41f7...","kind":"decision","name":"decision-lesson.toml"},"change":"added","item":"LIM-0005"}
{"carried":true,"cause":{"id":"PRP-0004","input":"ac376504...","kind":"lesson","name":"LEARN_20261217T090000Z.md"},"change":"added","id":"STEP-0008","item":null,"text":"Plan first, before STEP-0002: Nobody has looked at the scheduled tasks list yet."}
{"effect":"counts-for-nothing","id":"dec-lesson-model","input":"1e010e64...","kind":"decision"}
{"effect":"applied","id":"dec-lesson-owner","input":"76af41f7...","kind":"decision"}
{"effect":"applied","id":"PRP-0003","input":"ac376504...","kind":"lesson"}
{"effect":"proposed","id":"PRP-0004","input":"ac376504...","kind":"lesson"}
```

## What `arguments` holds

`arguments` is present only when an argument decided what the document says: `have` (the kinds of data on hand given with `--have`, sorted),
`criteria` (the ID given with `--criteria`), `incorporate` (the names of the files given) and `supersede` (the name of the plan replaced).
Replay needs them. File NAMES only, never a path.

## A small excerpt

A step of the first invented cycle (`planslib/data/phase-examples/documents/complete/`) and two of the second (`.../cycle-2/`): the step that is done,
with its lane and the record beside it, and the record step, with an outcome and a ledger row beside it. The hashes are cut, and `rests_on`,
`carried` and `sha256` are left out, here; a test holds this excerpt to the shipped documents.

```json
{"because":"hand it to CLEAR next, if no outcome beside it says done: GOAL-LOE-0001-E-01 concerns clear:T1053.005, and the clear catalogue holds it","concerns":["clear:T1053.005","scheduled-tasks"],"detail":"clear:T1053.005","group":"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]","id":"STEP-0001","kind":"step","recommended":true,"shown":[{"label":"Module","text":"CLEAR"},{"label":"Role","text":"Incident Response"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 2 of 4"}],"state":"current","text":"Scheduled Task (clear:T1053.005)"}
{"because":"hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0001-E-01 concerns hunt:T1053.005, and the hunt catalogue holds it","beside":[{"id":"out-hunt-done","input":"e4dd78a5...","label":"Outcome","text":"done"}],"concerns":["hunt:T1053.005","scheduled-tasks"],"detail":"hunt:T1053.005","group":"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]","id":"STEP-0002","kind":"step","lane":"Already done by record","recommended":true,"shown":[{"label":"Module","text":"HUNT"},{"label":"Role","text":"Threat Analysis"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 1 of 4"}],"state":"current","text":"Scheduled Task (hunt:T1053.005)"}
{"because":"hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0001-E-01 has a measure to record","beside":[{"id":"out-record-partly","input":"bdb60cf6...","label":"Outcome","text":"partly: The weekly check was made once."},{"id":"ROW-goals-unexplained-scheduled-tasks","input":"07abed97...","label":"Scored (measure)","text":"unexplained-scheduled-tasks: partly"}],"concerns":["scheduled-tasks"],"detail":"measure:unexplained-scheduled-tasks","group":"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained. [GOAL-LOE-0001-E-01]","id":"STEP-0003","kind":"step","measure":{"id":"unexplained-scheduled-tasks","indicator":"count at the weekly check","kind":"moe","target":0,"target_in_words":null},"recommended":true,"shown":[{"label":"Module","text":"EVAL"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); after the mini-loop"}],"state":"current","text":"Record count at the weekly check"}
```

## The rest of the document, as it matters to a reader

- **`gaps`**, each with `closes` and `for`; gaps that say the same thing about several goals are ONE gap with `items`, the goal IDs, printed after
  its text (`GAP-nomeasure`, `GAP-notarget`, `GAP-concerns`, `GAP-words`, `GAP-nostep`, `GAP-aligns`: revision 5, E5), and a single goal keeps its
  own gap and words: `GAP-nocat-<token>` (`no catalogue of <token> was handed in`, for `hub`), `GAP-notin-<ref>`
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
- **Lessons**: see "Lessons that arrive". `read` holds one row for each lesson addressed to `plans`, and for each decision about one.
- **`unused`**: what was understood and set aside (the decisions about another module's items are ONE row with `count` and `names`, `fault: false`: patch 5.2) (an outcome for no step, an EVAL ledger with no row for a step, a model's decision) with
  `fault: false`; what could not be used at all with `fault: true`. The exit code is 3 for those. Inputs set aside for the same reason are ONE
  row `{name, why, fault, count, names}` (`8 outcomes`, the first five names, the total: revision 5, E5). A catalogue that says what it is made of
  (a `content_sha256`) and is not is a fault; one with no hash at all is only not used, and the gap `GAP-nocat-<token>` says the one handed in
  cannot be used.

- **Decisions made under delegation** (revision 6). A decision counts when a person made it, or when its maker was allowed to make it by a list of authorized
  actions (`hub-actions/1`, issued by a person) at the level in force (`hub-level/1`). Both are inputs PLANS reads (never `unused`) and names in `built_from`; it
  calls the spine's one rule, `records.counts(decision, about_item, inputs)`, for every decision it reads and decides nothing itself. `about_item` holds the KINDS of the existing items the lesson names in its `concerns` as `plans:<ID>` (patch 6.1, P1: a lesson that adds a prerequisite to a step concerns the step, kind `step`, though it becomes a new limit; an entry that allows it says `about_kind = "step"`); the `change` word is the lesson's `Change` row. A decision that counts under an entry is applied exactly as a person's accept: the limit is made, the `changes` row's
  cause is the decision and `also` holds the lesson and the list entry (`{kind: "record", input: <the list's hash>, id: "ACT-01"}`), and the decision's `read` row
  carries `under: {entry, level}`. A decision that does not count (below the level, a restraint, a list no person issued, an entry that does not fit) is `read` as
  `counts-for-nothing`, and its `unused` row holds the rule's own reason, word for word; the row it was about stays proposed. A person's decision counts whatever
  the list says. With no list handed in a document is as it was; the one change is the reason word of a model's decision (`no list of authorized actions was
  handed in`). An example, names invented: a list `ACTIONS-0001` allows `ACT-01` (accept; `plans`; limit; add-prerequisite; role `loop-manager`; from level
  `routine`); the level in force is `routine`; `dec-d` by `model:helper` is made under `ACT-01`: `STEP-0003 waits for: the directory team is asked` becomes a
  limit, cause `dec-d`, `also` the lesson and `ACT-01`.
- **Rows about the same item** (revision 6). Two or more rows of PLANS that came from lessons (waiting, or applied in this document) and concern the same existing step (named in the lessons' `concerns`) each carry a `beside` row `Also about this item` `{label, id, text}` naming the others (the other row's ID in this document and its text, no `input`; made afresh for every document and never carried; the step they are about carries one for each of them), and the document holds ONE gap for a person, `these concern the same item and may not all be wanted`, with `items`. PLANS chooses none of them; deciding
  one does not decide the other. A proposal to retire a step and an accepted prerequisite on that step are the usual case.

What this module does NOT say: that a goal is met, or which library item is best: it matches the goal's own words, exactly, and says so where it cannot.
That a step was done is the record's word, laid beside it and shown by the lane.
