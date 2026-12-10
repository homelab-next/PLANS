# Phase spec: what `phase` does in this module

Date: 2026-12-08. It applies part 17 of the family contract (the phase-document contract, held in the HUB repository as
`docs/contract-17.md`, revision 5, patch 2) to this module. Schema first: the "complete input" is the automated case; anything
less is an honest best effort that states its assumptions and gaps. The module prepares; a person or an agent acts and
decides.

## The job

Handed the goals, turn them into a course of action: how to get from where we are to the goals. PLANS is third in the
main loop, after Strat2Task and GOALS. What it hands back is read by whoever runs the next loop, and each step says
which module carries it out next: a hunt (HUNT), a check (ASSESS), an analysis (DISSECT), a hardening measure
(HARDEN), a detection (DETECT), a response procedure (CLEAR), a product (PUBLISH), a question (ASQ).

PLANS produces the course of action itself. It can because it draws on what the family already knows: the catalogues
of the other libraries, and PATH for where data lives. It invents nothing those do not hold. What it cannot ground it
lists as a gap, and it still plans the rest.

## What it is handed

| Input | Used for |
|---|---|
| a GOALS document | the goals: each with what it concerns, its measure and target, its line and period, who decides |
| catalogue snapshots of other libraries | what exists that could serve a goal |
| PATH's answers, or a way to ask PATH | where the data a step needs lives, and the route to it |
| limits and considerations (PLANS's own records, or the owner's text with taken proposals) | caps, exclusions, an order the owner wants |
| its own earlier document | to revise it |
| another plan document, earlier or from elsewhere | to incorporate it, or to supersede it |
| an EVAL ledger, outcomes, a PUBLISH report's data | where we are: what was done |
| a LEARN document | lessons addressed to `plans` |
| a Strat2Task document, or only the objectives that matter | the tasks and roles behind a goal, where the goal alone does not say |
| decisions | a person's accept or reject of a proposed change |

Complete input, the automated case: a GOALS document whose goals say what they concern, the catalogues of the
libraries those concerns name, and PATH's answers. Handed that, the plan has no gap about matching.

## How a goal becomes steps

Exact matching, no guessing.

1. A goal carries `concerns`: each a `<token>:<id>` reference or a subject word.
2. For each reference, the item with that ID in that library's catalogue snapshot is a candidate. One candidate, one
   `step`: `<title> (<token>:<id>)`, the title from the catalogue. The step names the module that carries it out, and the
   role of the task under the goal's effect whose own `concerns` hold the reference (`no task names it` where only the effect does; no role, and one
   gap, where the Strat2Task document was not handed in).
3. A reference whose library has no snapshot among the inputs is a gap: `no catalogue of <token> was handed in`.
4. A reference the snapshot does not hold is a gap: `<token>:<id> is not in the <token> catalogue`.
5. A subject word matches nothing by itself. It is carried on the step for a person, and where a goal has only words
   the gap is `goal <id> names nothing a catalogue holds`.
6. A goal with no `concerns` at all: `goal <id> does not say what it concerns`.
7. A step that records a measure is added for each goal that carries one: `Record <indicator>`. EVAL scores it.

A `concerns` entry of the form `path:<type>` names a kind of data the goal needs. It makes no step of its own. It is
what PLANS asks PATH about.

## Asking PATH

For each goal that names `path:<type>`: "from the kinds of data we have, how is `<type>` reached?" The kinds we have
come from the limits (`have = ["address", "host"]`) or from `--have TYPE`. PATH's own planner answers from types
alone; no data is touched.

- Where an answer was handed in as an input, it is used.
- Where the hub named PATH's command (`--ask path=COMMAND`, or the overlay), PLANS runs that one command, read-only,
  with arguments built only from plain type tokens, no shell, a time limit and a size limit. What comes back is read as
  hostile data. The command comes from the hub's argument or the overlay, never from an input document.
- Otherwise the question is a gap that says PATH would close it.

The best route is shown beside the steps of that goal (`beside`, label `Route`). A goal PATH cannot reach is a gap
with PATH's own reason. The answer's hash is part of what the plan was built from, so a replay with the same answer
gives the same plan.

## Order

Steps are ordered by the ranking PLANS already has, in whole numbers: weights for impact and urgency, against
effort, from its criteria record. A goal's rank comes from the owner's limits or criteria where they give one, else
the defaults, stated as an assumption. Within a goal: steps a later step waits for come first; then by library in
the mini-loop order hunt, clear, harden, assess; then by ID. The arithmetic is shown. A limit such as "no more than
three steps per goal at a time" defers the rest, and each deferred step says which limit deferred it.

## Where we are

Outcomes and ledger rows handed in are laid beside the step they concern (`beside`). They never edit a step.
A step whose latest record says `done` or `done-differently` is listed under the lane "Already done by record" (the difference is beside it) and
one that says `not-applicable` under "Not applicable by record" (no work is owed); neither is ranked again, so
the cap it held is free for a deferred step (that step changes, its cause is the outcome). The step's own item is not
edited, recommendation included: the lane wins. The plan is for what remains. A step with no record is planned. `partly` and `not-done` are planned, with what was
recorded beside them (revision 5, E6).

## Three modes

| Mode | When | What it does |
|---|---|---|
| Revise | its own earlier document is handed in | carries every step forward unchanged unless an input changes it; plans what remains; `changes` is exactly the difference |
| Incorporate | another plan document is handed in with `--incorporate` | takes in that plan's current steps that still serve a goal of the GOALS document; each says which plan it came from; every current item that nothing rests on is listed in `not_taken_in`, with why. The plan may be newer or older than the one revised |
| Supersede | an earlier plan is handed in with `--supersede` | starts fresh from the goals; names the plan it replaces; lists EVERY current step of the old plan it does not carry, each with why |

In all three, something new or unanticipated arrives as an input and is named as the cause of what it changes.
A plan revises one earlier plan or supersedes one, never both. It may incorporate any number.

## Items

| Kind | ID | What it is |
|---|---|---|
| `step` | `STEP-` + four digits, kept across cycles | one thing to do toward a goal. Same step while it serves the same goal by the same library item. Fields: `group` (the goal's heading), `concerns` (the library item, and the goal's subject words), `shown` rows `Module`, `Role`, `Order`, `Deferred by`; `beside` rows `Outcome`, `Scored (step)` / `Scored (measure)` (the measure's ID starts its text), `Route`, `Decision`; `lane` |
| `collection` | `COL-` + four digits | a question to answer from a source: for a goal that names data PATH can reach |
| `limit` | `LIM-` + four digits | a limit or consideration in force |

## Recommends, assumes, gaps

- **Recommends:** the order; and for each ready step, which module to hand it to next. Each recommendation says what
  it rests on.
- **Assumes:** default ranking weights where none were given; that a catalogue it was handed is current; that the
  kinds of data on hand are only those it was told.
- **Gaps, each with what would close it:** a goal with no step; a goal that does not say what it concerns; a goal that
  names nothing a catalogue holds; a reference to a library whose catalogue was not handed in; a reference the
  catalogue does not hold; data PATH cannot reach, with its reason; PATH was not asked; no GOALS document was handed
  in; a goal whose measure has no target; a goal no step can show progress on.

## What stays

PLANS's record commands (add, template, approve, reject, list, get, gaps, check, plan) stay. A folder built with them
is a valid input: its items are limits, criteria and steps a person wrote by hand, shown as such.

## Revision 4

- **Who does a step**, **headings and words**, **lane**, **a rejected step**, **answers**, **limits from the owner's text** and **hand-written work**
  are as `docs/phase-document.md` says; this file says what the module is for, that one says what it hands back.
- A limit the owner wrote in plain text is shown and never applied: only a `plans-limits/1` record changes the cap, the order, the waits or the ranking.
- A step a person rejected is not made again when its goal is derived again; the owner is asked to decide again.

## Patch 5.2

- **An item for `plans` asks for a change or for attention (H1).** Only `asks: change` becomes PLANS's own `proposed` row (everything under "Revision 5" below
  is about those). An item with `asks: attention`, or with `for` and no `asks`, is one `read` row `noted` (`from`, `text`), no `proposed` row and no `changes`
  row, and one line under `### For your attention` at the end of "Needs a person"; any item with no `asks` adds ONE assumption saying it was read as asking for
  attention. A person's decision about it changes nothing (`nothing-to-change`). A document with no `for` anywhere is still read by the old shown label.
- **Decisions about another module's items are one `unused` row** (`count`, `names`, `fault: false`), not one row each (REPORT (b) 8).
- The vendored spine, `registry.toml` and `contract-17.md` are HUB's patch 5.2 again; `describe` says `part17_patch: 2`. A length or a screen count is only
  reported: nothing is cut.

## Revision 5

- **A lesson reaches the module it is for (E1).** Every item of a handed-in document that carries `for` = `plans`, whatever its state, is read; each is
  PLANS's own `proposed` row caused by the lesson, and nothing is applied by PLANS itself. A person's decision (about the lesson item, or about the row)
  accepts or rejects it: an accept of `Add to the prerequisites of <step>: <what>` makes a limit `<step> waits for: <what>`, of `Plan first, before
  <step>: <what>` a new step ordered before it, and of anything else (`Reword ...`) leaves the row waiting with the words `accepted, and this module
  does not know how to apply it: a person edits the input`. A reject removes the row and it is not proposed again while the lesson's hash is
  unchanged; a model's decision counts for nothing. See `docs/phase-document.md`, "Lessons that arrive".
- **What done means (E6)**, **a carried item (E7)**: a plan that supersedes lists no item that appears again under the same ID in `not_carried`.
- **One row for rows that say the same (E5)**: inputs set aside for one reason are one `unused` row with `count` and `names`; gaps with the same wording
  about several goals are one gap with `items`.
- **Layout (4.1)**: a goal's heading is its words, whole, and its ID in brackets (up to 160 characters); the line under a table is under that table.
