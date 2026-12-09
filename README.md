# PLANS

PLANS: Prioritize, Link, Align, Next Steps.

**PLANS runs no work and produces no tasking.** It keeps records, ranks them and prints a plan; no network contact, no credentials, no change
to any system. A rank is arithmetic over numbers a person gave, not a judgement. Stated outcomes (`done-stated`, `dropped-stated`) and
approvals (`approved-stated`) are claims written in a file by someone who typed a name; they are not authenticated and nothing is done
because of them. This library is expected to change: it is small on purpose, and the ranking, the collection plan, the alignment
and the gaps are the parts most likely to be reshaped.

**Status: usable for exercises only. It has not been reviewed by a person.**
Built (stages A and B of `docs/design.md`): the four records (`plans-item/1`, `plans-criteria/1`, `plans-outcome/1`,
`plans-decision/1`), `add` from TOML or JSON files read as hostile input, `approve` and `reject` on one item or on one printed plan,
the state and flags derived on every read, the ranking, the plan (`plans-plan/1`), the gaps in their exact wording, reference
checks against catalogue snapshots, the private overlay, the read-only MCP server (600 calls a minute at most), invented examples
made by running the library, nine scenarios, a seeded fuzz and the caps. The independent checker (`planslib/lint.py`, written from
the design alone and reconciled with the library) judges every answer and every plan in the tests, is run before every write (a write
that would add a hard problem is refused) and is `plans check`. Not built: a `decide` command (`approve` and `reject` stand in its
place), authenticated decisions (the host's work, so `approved` and `rejected` do not exist yet), consuming an outcome to move an
item to `tested`, a model proposing rankings (inputs marked `by_model` are only labelled and set aside), dependency graphs beyond
`waits_for`, multi-owner scheduling, a web interface. Real plans live in your own data folder, never in this repository, which ships
invented examples. Python 3.11 or later, standard library only. Package `planslib`, command `plans`, token `plans`.

## Use

Every command takes `--json` (print the `library-answer/1` document), `--data DIR` (a data folder of stored records; without it the
invented examples shipped in `planslib/data/examples` are read and a writing command is a dry run) and `--context DIR`.

```sh
plans describe --json
plans list
plans list --state blocked --json
plans list --kind collection
plans list --query dashboard
plans get PLN-0004 --as-of 2026-06-01
plans get PLN-0004 --section ranking --json
plans get PLN-0002   # an outcome that says blocked makes the item blocked, with the outcome's number shown
plans get DEC-0002   # outweighed by the later decision DEC-0003, still served
plans get PLN-9999   # exit 2: an unknown ID, with the nearest valid IDs
plans gaps --as-of 2026-06-01
plans gaps --as-of 2026-06-01 --catalogue planslib/data/catalogues/goals-example.json --catalogue planslib/data/catalogues/asq-example.json
plans plan --as-of 2026-06-01
plans plan --as-of 2026-06-01 --catalogue planslib/data/catalogues/goals-example.json --catalogue planslib/data/catalogues/asq-example.json --json
plans plan --criteria CRT-0002 --as-of 2026-06-01
plans plan --criteria CRT-0099   # exit 2: no such criteria
plans plan --document
plans catalogue --json
plans template item
plans template criteria --json
plans template outcome
plans add item planslib/data/inputs/itm-01.toml --date 2026-01-02   # a dry run: nothing is written without --data
plans add item planslib/data/inputs/itm-06.toml --date 2026-01-02 --catalogue planslib/data/catalogues/asq-example.json --json
plans add criteria planslib/data/inputs/crt-1.toml --date 2026-01-02
plans add outcome planslib/data/inputs/out-1.toml --date 2026-01-02 --json
plans approve PLN-0002 --by "Reviewer Two" --date 2026-03-12   # a dry run
plans reject PLN-0002 --by "Reviewer Two" --date 2026-03-12 --reason "Not now." --json
plans reject PLN-0002 --by "Reviewer Two" --date 2026-03-12   # exit 1: a reject needs a reason
plans scenarios
plans check --as-of 2026-06-01   # the independent checker over the data folder; exit 3: the examples hold one deliberate gap (0 is clean, 1 a problem, 2 unreadable)
plans check --data planslib/data/examples --catalogue planslib/data/catalogues/goals-example.json --json   # exit 3
```

Exit codes: 0 done; 3 served but incomplete (a damaged or odd data folder, a stale decision, outcome or reference, a cut, an
unreadable file, a waits_for cycle on a damaged folder); 1 refused (a reject with no reason, a decision on a replaced item, a name the
private folder does not allow, two files of one ID, a `waits_for` or `replaces` cycle at `add`, a write the checker refuses); 2 input
not known or unreadable (an unknown ID or criteria, a data folder that cannot be read, a command line that cannot be read). A gap is
never an error: `gaps` and `plan` exit 0 however many gaps they print. A traceback never reaches standard output.

To approve a printed plan, give `approve` the `plan_sha256` the plan prints and the same `--as-of`, `--criteria` and `--catalogue` the
plan was printed with; the plan is printed again and the hash must be the same, else nothing is written. The decision binds to that
hash and counts for nothing against a plan that changed.

## PLANS as a phase

`plans phase [INPUT...]` hands back ONE Markdown document (family contract part 17, revision 6, patch 0, held in `docs/contract-17.md`): a
course of action for the goals handed in. PLANS is third in the main loop, after Strat2Task and GOALS; the hub (or an agent, or a person)
hands it the goals and the catalogue snapshots of the other libraries, and the plan says which library item to carry out toward each goal
and which module to hand each step to next (HUNT, CLEAR, HARDEN, ASSESS, DETECT, DISSECT, ASQ, PUBLISH; EVAL for a measure to record).
It matches by EXACT comparison of a goal's `concerns` with the snapshots; what it cannot ground it lists as a gap with what would close it,
and it still plans the rest. A person or an agent acts and decides; the document only prepares. `docs/phase-spec.md` is the specification,
`docs/phase-document.md` says what a reader of a plan can rely on, `docs/notes.md` ("Phase: points settled while building") says where the
contract or the spec had to be settled.

**PLANS runs nothing**, except that, only when the hub names the command (`--ask path=COMMAND`, or `plans/ask.toml` of the private
overlay), it runs PATH's read-only planner (`routes --start TYPE ... --goal TYPE`, plain type tokens only, no shell, a time and a size limit)
once for each question PATH is asked. That one call is `planslib/ask.py`; no other module starts a process, and the MCP tool `plans_phase`
never does. The command comes from the hub's argument or the overlay and never from an input document.

Three modes, all of them in the document's own words: **revise** (its own earlier document is among the inputs: every step is carried
forward unchanged unless an input changes it, and `changes` is exactly the difference), **incorporate** (`--incorporate FILE`: another
plan's steps that still serve a goal of the GOALS document are taken in, each resting on the plan it came from and showing `From`; the rest
are listed with why) and **supersede** (`--supersede`: start fresh from the goals, name the plan it replaces, list EVERY current step of it
that is not carried, with why). A plan revises one earlier plan or supersedes one, never both (exit 2). A plan handed in to incorporate may be
newer or older than the one revised; it is built from, never `unused`, and what was not taken in is listed with why (`not_taken_in`).

Read the plan from the top: each goal is a heading (its own words, then its ID in brackets); under it each step reads `<title> (<token>:<id>)` and
the table says the module, the role (from the Strat2Task document, when it is handed in), the order and what deferred it; the reason to hand a step
on is the line under the table. A step whose latest record says `done` or `done-differently` is listed apart under `*Already done by record*` (what
differed is beside it) and one that says `not-applicable` under `*Not applicable by record*`; `partly` and `not-done` stay planned. The lane wins,
the step's own item is not edited. A step a person rejected stays rejected, and its goal still naming it is a question for a person, not a new step. Work a
person wrote by hand (`plans-item/1` records in a folder) is ranked with the rest, marked `From` `hand-written`, and a limit the owner wrote in a
plain text becomes one only through a proposal a person took.

```sh
plans phase planslib/data/phase-examples/inputs/goals/GOALS_20261212T090000Z.md   # handed only the goals: every reference is a gap, exit 0
plans phase planslib/data/phase-examples/inputs/goals/GOALS_20261212T090000Z.md planslib/data/phase-examples/inputs/catalogues/hunt.json planslib/data/phase-examples/inputs/catalogues/harden.json planslib/data/phase-examples/inputs/limits.toml --case C-EXAMPLE --made-at 2026-12-14T09:00:00Z --json
plans phase planslib/data/phase-examples/inputs/derived/GOALS_20261212T120000Z.md planslib/data/phase-examples/inputs/path/answer-account.json planslib/data/phase-examples/inputs/catalogues/hunt.json --have address --json
plans phase planslib/data/phase-examples/documents/complete/PLANS_20261214T090000Z.md planslib/data/phase-examples/inputs/goals/GOALS_20261218T090000Z.md planslib/data/phase-examples/inputs/catalogues/hunt.json --supersede --made-at 2026-12-21T09:00:00Z --json
plans phase --out /nonexistent-folder   # exit 2: --out needs --made-at
plans outcome new --library plans --item STEP-0001   # the blank outcome form to fill
```

The inputs are a GOALS document, catalogue snapshots (`--catalogue FILE`, or as inputs), `plans-limits/1` records (what is on hand, a cap of
steps per goal, exclusions, waits, an order, the ranking of a goal), `plans-criteria/1` (used with `--criteria ID`), outcomes and an EVAL
ledger (laid `beside` a step: they never edit it), a LEARN document (every item addressed to `plans` by its key `for`, whatever its state, is read: it
becomes PLANS's own `proposed` row under "Needs a person", caused by the lesson; a person's decision about the lesson item, or about that row, applies
it where PLANS knows how, or rejects it; a model's counts for nothing; a LEARN document that holds nothing for `plans` is one row
`none-for-this-module`), decisions, a Strat2Task document (the role of each step; without it the plan says so in one gap), PATH's answers, the owner's text
with the proposals a person took, and `plans-item/1` work records. A catalogue snapshot is read whole (up to 16 MiB), as an input. With `--out`,
an answer obtained by `--ask` is saved beside the document as `<document>.answer-<asked id>.json`; handed in again with no command it gives the same
bytes. `plans outcome new DOCUMENT ITEM` and `plans issue new DOCUMENT [ITEM]` fill the item, its hash, the document's hash and a ready `id` in
from the document (`--library --item --sha256` says the same by hand); `plans phase --help` prints usage. The record commands below stay as they were.

## The records

A data folder holds one JSON file for each record, written once and never edited by the library: `items/PLN-NNNN.json`,
`criteria/CRT-NNNN.json`, `outcomes/OUT-NNNN.json`, `decisions/DEC-NNNN.json`. A change is a NEW record that names the old one in
`replaces`. IDs are the highest number plus one; a gap is kept. Nothing computed is stored: state, flags, trust, standing and score are
derived on every read.

| State of an item | What makes it |
|---|---|
| `planned` | nothing below applies |
| `blocked` | it waits for an item that is not `done-stated` (or one that is not stored), or the latest outcome says `blocked` (or a word not in the list): listed after the ready ones, with what it waits for |
| `done-stated`, `dropped-stated` | the latest outcome bound to the item's current hash says `done` or `dropped` |
| `superseded` | another item names it in `replaces`; a decision or an outcome on it counts for nothing |

Beside the state: `overdue` (with `--as-of D`, a `due` before D on an item still to do; without `--as-of` nothing is checked and the
answer says so), `approved-stated` (the winning decision, the non-stale one with the later date, then the higher number, is an approve; a
rejection changes no state and shows no flag). A decision or an outcome written against another version of its item is stale and counts for nothing. Trust words are
`skeleton`, `drafted`, `reviewed`, `tested`; nothing a file says can make a record more than `drafted`.

## The ranking

`score = w_impact x impact + w_urgency x urgency - w_effort x effort`, whole numbers only. The shipped criteria are weights 3, 2, 1 and a
missing input read as 3 for impact, urgency and effort alike, so a missing effort never favours an item; a `plans-criteria/1` record
holds other weights (0 to 10) and defaults, chosen with `--criteria CRT-NNNN`. An input outside 1 to 5, or not a whole number, is read as
missing with a gap note. Items are ordered by score (highest first), then the earlier `due` (none last), then the lower number; blocked
items follow the ready ones; done, dropped and superseded items are not in the plan (`plans list --state done-stated` finds them). Inputs a model suggested
(`by_model = true`) are ranked with the defaults and shown as `suggested` until a person writes a new item that takes them. Each row of the
plan shows its sum, for example `3×4 + 2×5 − 1×2 = 20`.

## The plan

`plans plan` prints `plans-plan/1` as the `data` of the answer: `ranked_items` (each with its score, its arithmetic, state, flags, owner,
due, what it waits for, and its label `stated`, `suggested` or `draft`), `collection_plan` (question, source, collector, by when),
`alignment_map` (objective to items), `next_steps` (each ready item), every gap in its exact wording, `plan_sha256` (the hash of every
other key but `decisions`) and the stated decisions bound to that hash. Gaps: an item that aligns to no objective; an objective of a supplied GOALS snapshot with no item; a
question of a supplied ASQ snapshot with no collection item; a collection item with no question, source, collector or date; an item
with no owner, no due date, or no ranking input (the default used is stated); a `waits_for` naming an item that is not stored; an
item past its due date. The plan only prints: it writes nothing and runs nothing.

## Reading input

`plans add item|criteria|outcome FILE...` reads TOML or JSON as hostile input. Only a file that is not valid TOML or JSON, not a table,
or says another `schema`, is turned away (named, with the others stored, exit 3; exit 2 when none is readable). Everything else is kept
with a default or a gap note. A text is one printable line of at most 1000 characters; text that is plainly a trap is shown as
`[withheld: <class>]` and never acted on. A `<token>:<id>` reference is checked against the `--catalogue` snapshots (exact ID); the
answer is stored as `reference_checks` rows, and staleness is only known on a read that is given a snapshot. The one thing `add`
refuses is a cycle.

## More

`docs/design.md` (the design), `docs/decisions.md` (the owner's decisions, which win), `docs/notes.md` (the design points settled while
building), `docs/testing.md`, `docs/context.md` (the private overlay), `docs/contract.md` (the family's shared contract, unchanged).

Licence: Apache-2.0.
