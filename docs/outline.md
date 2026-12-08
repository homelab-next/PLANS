# PLANS: Prioritize, Link, Align, Next Steps — outline

Date: 2026-12-07. An outline for the owner to review, not a design.

## 1. Purpose

PLANS is the cross-library work planner. It ranks work, links each planned item to the library items it uses, aligns each item to a GOALS objective and authority, and states the ordered next steps. It also holds the collection plan: which ASQ question is answered from which PATH source, by whom, by when. PLANS takes no action: no network contact, no credentials, no change to any system. An executor (CASE, an agent framework, or a person) carries out the work; a person passes every gate.

The four words, as jobs:

- **Prioritize**: rank questions, hunts, hardening measures, assessments and lesson proposals by stated criteria with the reason recorded.
- **Link**: each planned item links to the library items it uses by ID (an ASQ question, a HUNT plan, a CLEAR procedure, a HARDEN measure, an ASSESS check, a LEARN proposal).
- **Align**: each planned item names the GOALS objective and authority it serves; work with no objective, and objectives with no work, are stated gaps.
- **Next Steps**: the ordered next actions with owner, due date and what each waits for.

In the lifecycle PLANS sits above the operational libraries (HUNT, CLEAR, HARDEN, ASSESS) and beside Strat2Task. Strat2Task is the chain engine (strategy → objective → effect → task); PLANS is the prioritised plan across the libraries, not the chain.

## 2. What it owns (and what it does not own)

PLANS owns: the ranked work list, the collection plan, the alignment map (planned item → GOALS objective), the next-steps schedule, and the gap statements (unlinked work, unworked objectives, unanswered questions with no source).

PLANS does not own: strategy content or authorities (GOALS), the chain from strategy to task (Strat2Task), question definitions or answers (ASQ), hunt plans (HUNT), response plans (CLEAR), hardening measures (HARDEN), assessment checks (ASSESS), lesson records (LEARN), agent workflows or equipment (LOADOUT), product formats (PUBLISH), or execution (CASE).

## 3. The objects

### 3.1 The item: a planned work item, pulled by ID

One item per unit of planned work. The ID scheme is `PL-NNNN` (e.g. `PL-0001`). Each item has sections:

| section | content |
|---|---|
| `summary` | what the work is, one paragraph |
| `priority` | rank, criteria used, reason for the ranking |
| `links` | library items this work uses, each as `<token>:<id>` |
| `align` | the GOALS objective id and authority role it serves |
| `next` | ordered next actions, each with owner, due date, what it waits for |
| `collection` | for collection items: which ASQ question, which PATH source, by whom, by when |
| `gaps` | what is missing: no objective, no source, no owner, no due date |
| `sources` | where the ranking criteria came from |

Catalogue item: `kind = "work"` or `kind = "collection"`, `action_effect = "read-only"` (PLANS plans, it does not act).

### 3.2 The composed document: `plans/1`

Output is a JSON document with `schema: "plans/1"`, holding the ranked list, the collection plan, the alignment map and the next-steps schedule. A person approves it; a model may propose a ranking, labelled `suggested` until accepted.

### 3.3 Trust status

Status per item, computed from hash-named records: `skeleton` (id exists, no content), `drafted` (content written, unchecked), `reviewed` (a person not the author passed this hash), `tested` (the work was done and the result recorded). A plan states the weakest status it rests on.

### 3.4 Private parts

`bindings/<env>.toml`: environment-specific owner names, due-date overrides, ranking criteria weights, and which items are already done. Kept outside every repository.

## 4. Inputs and outputs

| From | What | Record | To |
|---|---|---|---|
| GOALS | objectives, authorities, lines of effort | GOALS catalogue snapshot | alignment map |
| ASQ | questions (PIRs, CCIRs, FFIRs, RFIs) with priority and due date | ASQ catalogue snapshot | collection plan, ranked work list |
| HUNT | hunt plans per technique | HUNT catalogue snapshot | linked items |
| CLEAR | response plans | CLEAR catalogue snapshot | linked items |
| HARDEN | hardening measures | HARDEN catalogue snapshot | linked items |
| ASSESS | assessment checks | ASSESS catalogue snapshot | linked items |
| LEARN | proposals (content changes) | LEARN proposals | ranked work list |
| Strat2Task | taskings | tasking export | linked items, next steps |
| PATH | source catalogue | PATH catalogue snapshot | collection plan |
| Owner | ranking criteria, priorities | `--context DIR` overlay | priority section |

Gaps nobody produces: no library currently emits a "work done" signal that PLANS can consume to move an item past `drafted`; the `tested` path depends on an executor recording outcomes.

With nothing supplied: PLANS degrades with stated defaults. No GOALS snapshot means every item shows `align: gap`. No ASQ snapshot means the collection plan is empty with a gap note. No overlay means default ranking criteria with a note.

The one private overlay: `--context DIR` or `FAMILY_PRIVATE_DIR`, subfolder `plans/`, holding `bindings/<env>.toml`.

## 5. Boundaries with neighbouring repositories

**GOALS** holds the content of strategy and guidance documents, objectives, authorities and lines of effort. PLANS reads GOALS to align each planned item; PLANS does not hold strategy content or decide authorities. The line: GOALS states what is wanted and who may decide; PLANS ranks and schedules the work that serves it.

**Strat2Task** is the chain engine that checks strategy → objective → effect → task and writes taskings. PLANS consumes taskings as linked items but does not check or produce chains. The line: Strat2Task verifies the chain; PLANS prioritises and schedules across libraries.

**ASQ** holds the question register: PIRs, CCIRs, FFIRs and RFIs with kind, priority, due date and answers. PLANS reads ASQ to build the collection plan and rank work. The line: ASQ defines and answers questions; PLANS decides which questions drive which work and in what order.

**LOADOUT** holds agents' equipment: workflows, SOPs, action catalogues, roles, personas, skills, domain knowledge, utilities and tools. PLANS does not hold workflows or equipment. The line: LOADOUT says how an agent works; PLANS says what work to do and when.

**PUBLISH** holds product types, templates and formats for reports. PLANS does not write products. The line: PUBLISH formats the output for an audience; PLANS schedules the work that produces it.

## 6. Trust and review model

Status per item is computed from records that name a hash, never typed into a data file. The words are `skeleton`, `drafted`, `reviewed`, `tested`. A `reviewed` status requires a person other than the author to pass the item's hash. A `tested` status requires the work to have been done and the result recorded.

A model may only propose a ranking or a link, labelled `suggested` in every output. A model never makes an item `reviewed` or `tested`. A person-only gate applies: a person accepts, approves or confirms every ranking and every plan.

Hostile-text rules: text from packs, models, web and hand-overs is hostile data (single printable lines, a danger screen). No command lines or product names in public content.

## 7. Risks

1. **Stale rankings.** A plan ranked today may be wrong tomorrow when a new question arrives or an incident starts. The plan must state its date and the criteria used so a reader can judge freshness.
2. **Orphaned work.** An item linked to no GOALS objective is work nobody asked for. The gap statement must be prominent, not buried.
3. **Unworked objectives.** A GOALS objective with no planned work is a commitment nobody is keeping. PLANS must state this as a gap, not silently ignore it.
4. **Collection plan drift.** A PATH source may become unavailable or a question may be answered before the collection runs. The plan must note when a collection item is no longer needed.
5. **Model-proposed rankings accepted without review.** A model's ranking is a lead, not advice. The `suggested` label must be visible in every output, and a person must accept before the ranking counts.
6. **Scope creep into execution.** PLANS says what and when; it never runs the work. The boundary with CASE must be clear: CASE executes, PLANS plans.
7. **Duplicate planning.** If PLANS and Strat2Task both produce taskings, the executor may get conflicting orders. PLANS consumes taskings; it does not produce them.
8. **Missing outcome feedback.** Without an executor recording that work was done, items stay at `drafted` forever. The `tested` path needs an outcome record from CASE or a person.

## 8. Staged build plan

**Stage A: the library by ID with the shared contract.** Token `plans`. Commands: `plans get PL-0001 --section S [--json]`, `plans list [--kind work|collection --status S] --json`, `plans catalogue --json`, `plans describe --json`, `plans gaps --json`. MCP tools: `plans_describe`, `plans_get`, `plans_list`, `plans_gaps`. Contract test copied from HUNT. Skeleton items for every linked library item that appears in a catalogue snapshot. Shippable when `plans catalogue --json` lists items with honest status and `plans gaps --json` states unlinked work and unworked objectives.

**Stage B: the first useful slice.** Collection plan from ASQ and PATH snapshots. Alignment map from GOALS snapshot. Next-steps schedule with owner and due date. Binding with ranking criteria. Shippable when a GOALS snapshot and an ASQ snapshot produce a ranked collection plan with stated gaps.

**Stage C: later.** Model-proposed rankings with `suggested` label. Outcome consumption to move items to `tested`. Integration with LOADOUT workflows. Deferred: automatic re-ranking on new events, multi-owner scheduling, dependency graphs between planned items.

## 9. Owner decisions needed

1. **Item key**: `PL-NNNN` sequential ids (recommended: simple, unique, no collision with library ids) or ids derived from the linked library item.
2. **Does PLANS compose plans** (recommended: yes, for the collection plan and next-steps schedule) or only serve items in stage A?
3. **Ranking criteria**: owner-supplied weights in the binding (recommended: flexible, environment-specific) or fixed criteria in the library?
4. **Gate words**: reuse the family's person-only gate vocabulary (recommended: `none`, `approve`, `two-person`).
5. **Package and command names**: `plans` (recommended: short, matches the token) or `workplan`.
6. **Collection plan scope**: ASQ questions answered from PATH sources only (recommended: start narrow) or also from HUNT gaps and LEARN proposals?
7. **Outcome consumption**: does PLANS read executor outcome records to advance status (recommended: yes, but defer to stage C) or stay at `drafted` until a person updates the binding?
