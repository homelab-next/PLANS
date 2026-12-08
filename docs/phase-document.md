# The phase document of PLANS: the hand-off for whoever reads a plan next

For the author of whatever reads `PLANS_<time>.md`: HUNT, CLEAR, HARDEN, ASSESS, DETECT, DISSECT, ASQ or PUBLISH (what a step is handed to),
EVAL (the measures a plan records), LEARN, and the hub or the person who runs the loop. It says what `plans phase` hands back: every item
kind, its ID shape, and the keys each carries. The contract is `contract-17.md` (revision 3); `phase-spec.md` says what the module does; this
says what you can rely on when you read the data block (the last section of the document, a `phase-document/1`). Read the data, never the
text above it. Where a key is absent, nothing was said.

## Items

An item is never dropped, only retired. A step, collection or limit that is carried forward has the same `sha256` in the next cycle.

| Kind | ID shape | What it is | Keys beside the common ones |
|---|---|---|---|
| `step` | `STEP-` and 4 or more digits, kept across cycles | one thing to do toward one goal, by one library item (or: record the goal's measure). The same step while it serves the same goal by the same library item; an ID is never reused | `detail`, `group`, `concerns`, `shown`, `recommended`, `because`, `measure`, `beside` |
| `collection` | `COL-` and 4 or more digits | a question to answer from a source: the best route PATH found to a kind of data a goal names | `detail`, `group`, `shown`, `recommended`, `because` |
| `limit` | `LIM-` and 4 or more digits | a limit or consideration in force: a cap of steps per goal, a kind of data on hand, an exclusion, a wait, an order, the ranking of a goal | `detail`, `group` |

The common keys are `id`, `kind`, `text` (one line, `carried: true`), `state`, `rests_on` and `sha256`. A proposed step (a lesson of LEARN addressed
to `plans`, waiting for a person) is a `step` with `state: proposed`, `detail` `proposal:<PRP id>` and no goal. The registry
(`planslib/spine/data/registry.toml`, entry `plans`) holds `item`, `criteria`, `outcome` and `decision`; the three kinds above and the schema
`plans-limits/1` are added in memory by `planslib/phasereg.py` and are what HUB's registry should be given (`describe --json`,
`phase.registry_adds`).

## The keys, and what each means

- **`detail`** (all three kinds): the key of the item, data for programs, never printed. A step: the library item (`hunt:T1053.005`), or
  `measure:<id>` for the step that records the goal's measure, or `proposal:<id>`. A collection: `path:<type>`. A limit: `cap`, `have:<type>`,
  `exclude:<ref>`, `wait:<ref>><ref>`, `order`, `rank:<goal>`. A step is the same step across cycles while goal and `detail` are the same.
- **`group`**: the heading under which the item is printed: the goal's ID for a step and a collection, `Limits in force` for a limit,
  `Proposed by a lesson` for a proposed step. There is no `under`: the goal is an item of GOALS's document, not of this one (docs/notes.md).
- **`rests_on`**: for a step, the goal (`{input: the GOALS document's data hash, id: the goal's ID}`), the catalogue entry, the Strat2Task task
  its role came from, the plan it was taken in from (incorporate), the earlier plan's step it keeps the ID of (supersede).
- **`concerns`**: the library item reference and the goal's subject words, sorted. The record step carries the words only.
- **`shown`** (printed as columns; in the hash): `Goal`, `Module` (the module to hand it to), `Role` (only where Strat2Task gives one), `Order`
  (the arithmetic of the goal's rank, `3×4 + 2×5 − 1×2 = 20`, with `(defaults)` where no ranking input was given; then the place in the
  mini-loop, then `; after STEP-nnnn` for a wait), `Deferred by` (the `LIM-` ID of the cap, only where deferred) and `From` (incorporate). A
  collection shows `Goal`, `Module` (PATH) and `Route`.
- **`recommended`** and **`because`**: every step a limit does not defer is recommended, with the reason, to hand to the module its `Module`
  names. It does not depend on what was recorded, so an outcome never edits it: where an outcome beside the step says done, do not hand it on.
- **`measure`** (the record step): the goal's own measure, copied, so that EVAL is handed one.
- **`beside`** (outside the hash, never a change): `Outcome` (`<result>` or `<result>: <what>`; the last row is the latest), `Issue`, `Scored` (a
  row of an EVAL ledger about the step or the measure, `id` its citable row ID) and `Route` (the pivots of PATH's best route and the hop
  count, for an answer of PATH that was handed in). Each row has `text` (carried), `input` (the hash of the record) and, where it has one, `id`.

## What `arguments` holds

`arguments` is present only when an argument decided what the document says: `have` (the kinds of data on hand given with `--have`, sorted),
`criteria` (the ID given with `--criteria`), `incorporate` (the names of the files given) and `supersede` (the name of the plan replaced).
Replay needs them. File NAMES only, never a path.

## A small excerpt

A step of the first invented cycle (`planslib/data/phase-examples/documents/complete/`) and the record step of the second
(`.../cycle-2/`), the latter with an outcome and a ledger row beside it (`rests_on`, `carried` and `sha256` are left out, and the hashes are cut,
here; a test holds this excerpt to the shipped documents):

```json
{"because":"hand it to HUNT next, if no outcome beside it says done: GOAL-LOE-0001-E-01 concerns hunt:T1053.005, and the hunt catalogue holds it","concerns":["hunt:T1053.005","scheduled-tasks"],"detail":"hunt:T1053.005","group":"GOAL-LOE-0001-E-01","id":"STEP-0001","kind":"step","recommended":true,"shown":[{"label":"Goal","text":"GOAL-LOE-0001-E-01"},{"label":"Module","text":"HUNT"},{"label":"Role","text":"Threat Analysis"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); mini-loop 1 of 4"}],"state":"current","text":"Do hunt:T1053.005 toward GOAL-LOE-0001-E-01: Scheduled Task"}
{"because":"hand it to EVAL next, if no outcome beside it says done: GOAL-LOE-0001-E-01 has a measure to record","beside":[{"id":"out-record-partly","input":"170b5610...","label":"Outcome","text":"partly: The weekly check was made once."},{"id":"ROW-goals-unexplained-scheduled-tasks","input":"07abed97...","label":"Scored","text":"partly"}],"concerns":["scheduled-tasks"],"detail":"measure:unexplained-scheduled-tasks","group":"GOAL-LOE-0001-E-01","id":"STEP-0002","kind":"step","measure":{"id":"unexplained-scheduled-tasks","indicator":"count at the weekly check","kind":"moe","target":0,"target_in_words":null},"recommended":true,"shown":[{"label":"Goal","text":"GOAL-LOE-0001-E-01"},{"label":"Module","text":"EVAL"},{"label":"Order","text":"3×3 + 2×3 − 1×3 = 12 (defaults); after the mini-loop"}],"state":"current","text":"Record count at the weekly check for GOAL-LOE-0001-E-01"}
```

## The rest of the document, as it matters to a reader

- **`gaps`**, each with `closes` and `for`: `GAP-nocat-<token>` (`no catalogue of <token> was handed in`, for `hub`), `GAP-notin-<ref>`
  (`<ref> is not in the <token> catalogue`), `GAP-words-<goal>` (`goal <id> names nothing a catalogue holds`), `GAP-concerns-<goal>` (`goal <id>
  does not say what it concerns`), `GAP-nostep-<goal>`, `GAP-nomeasure-<goal>`, `GAP-notarget-<goal>`, `GAP-path-<type>` (`PATH was not asked: hand
  in its answer, or name its command`, for `path`, with `question`), `GAP-unreach-<type>` (PATH's own reason), `GAP-have`, `GAP-nogoals`,
  `GAP-kept` (items kept as they were because their inputs were not handed in again), `GAP-waitcycle-<goal>`, `GAP-criteria`.
- **`assumptions`**: `ASM-rank-defaults`, `ASM-catalogue-current`, `ASM-have`, `ASM-concerns-dropped-<goal>`, and one `ASM-notin-...` for each
  reason a step of an incorporated plan was not taken in (`serves no goal of this period`, `already done by record`, `its library item is no
  longer in the catalogue`).
- **`asked`**, **`answers`**: one question `ASK-path-<type>` for each `path:<type>` a goal names; an answer names the question and the hash of
  what came back (an answer asked for has the question's ID as its name in `built_from`).
- **`changes`**: exactly the items whose hash or state differ from the earlier document, each with a cause (`upstream-item` for a goal, a
  catalogue entry, a Strat2Task task or a step of an incorporated plan; `record` for a limits or criteria record; `outcome`; `answer`;
  `decision`). **`not_carried`** (supersede): `no-longer-serves-a-goal`, `done-by-record` (with `by`) or `not-re-derived`.
- **`unused`**: what was understood and set aside (an outcome for no step, an EVAL ledger with no row for a step, a model's decision) with
  `fault: false`; what could not be used at all with `fault: true`. The exit code is 3 for those.

What this module does NOT say: that a step was done (a `beside` row is a recording, not a verdict), whether a goal is met, or which library
item is best: it matches the goal's own words, exactly, and says so where it cannot.
