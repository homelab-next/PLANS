PLANS: Prioritize, Link, Align, Next Steps — design of the first slices

Date: 2026-12-07, reconciled 2026-12-08. Status: design for stages A and B; usable for exercises only, not reviewed by a person. A rank is arithmetic over numbers a person gave, not a judgement. This library is expected to change (section 6).
Package `planslib`, command `plans`, token `plans`. Python 3.11+, standard library only. Apache-2.0.

Sources: the family's shared contract, docs/decisions.md and the outline. This design overrides the outline; the decisions override this design.

## Intent

PLANS is the cross-library work planner. It ranks work, links each planned item to the library items it uses, aligns each item to a GOALS objective and authority, and states the ordered next steps. It also holds the collection plan: which ASQ question is answered from which PATH source, by whom, by when. It takes no action: no network contact, no credentials, no change to any system. An executor (CASE, an agent framework, or a person) carries out the work; a person passes every gate.

The hard part is **ranking**: every item must carry enough stated input (impact, urgency, effort) and every criteria record must carry enough stated weights so that the arithmetic is deterministic, reproducible and auditable. PLANS never computes a ranking a person cannot trace back to the records that produced it.

## Scope of these slices

**Stage A** (the library by ID with the shared contract): `plans describe --json`, `plans catalogue --json`, `plans get ID [--section S] --json`, `plans list [--kind K] [--state S] --json`, `plans gaps [--as-of D] --json`, `plans template KIND --json`, and the read-only MCP server.

**Stage B** (the first useful slice): `plans add item|criteria|outcome FILE [--catalogue FILE] [--json]`, `plans decide ID --by N --date D --decision approve|reject [--reason R] --json`, `plans plan [--as-of D] [--criteria CRT-NNNN] [--catalogue FILE]... [--json]`, `plans approve ID --by N --date D --json`, `plans reject ID --by N --date D --reason R --json`.

Not in these slices: model-proposed rankings with `suggested` label, outcome consumption to move items to `tested`, integration with LOADOUT workflows, automatic re-ranking on new events, multi-owner scheduling, dependency graphs between planned items.

## Goals

- Deterministic ID assignment: the same input gives the same IDs, in any process, at any time.
- Deterministic ranking: the same records and criteria give the same order, in any process, at any time.
- Nothing required or refused: missing or strange input degrades with stated defaults and gap notes.
- Nothing computed is stored: lifecycle state, trust status and ranking scores are derived on every read.
- An authority can only add caution: no record of PLANS ever lowers a gate a library states.
- Every gap is stated, never an error.

## Anti-goals

- A model's approval treated as accepted.
- A data file claiming `reviewed` or `tested` status.
- A command line, product name or real host in public content.
- Text from records acted on as an instruction.
- Silent dropping of any input file.
- A stored field that holds a computed value (state, trust, score, staleness).
- PLANS producing a tasking or checking a chain (that is Strat2Task).
- PLANS executing work (that is CASE).
- Resolving a conflict between two authorities.

## 1. The records

### 1.1 `plans-item/1`

A planned work item, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"plans-item/1"` |
| `id` | string | `PLN-NNNN`, four digits, sequential within the data folder |
| `kind` | string | `"work"` or `"collection"`; an unknown kind is kept as `"work"` with a note |
| `title` | string | the item title, max 1000 characters, folded to a single printable line |
| `links` | list of strings | `<token>:<id>` references to library items the work uses; at most 50 entries |
| `aligns` | list of strings | references `goals:OBJ-NNNN`; optional `goals:AUT-NNNN` for the authority; at most 20 entries |
| `owner` | string or null | a ROLE (never a person's name in public data), max 1000 characters |
| `due` | string or null | `YYYY-MM-DD`, or null |
| `waits_for` | list of strings | PLN IDs this item waits for; at most 20 entries |
| `impact` | integer or null | 1 to 5, or null; an out-of-range value is kept as null with a note |
| `urgency` | integer or null | 1 to 5, or null; an out-of-range value is kept as null with a note |
| `effort` | integer or null | 1 to 5, or null; an out-of-range value is kept as null with a note |
| `impact_reason` | string or null | one-line reason for the impact value, max 1000 characters |
| `urgency_reason` | string or null | one-line reason for the urgency value, max 1000 characters |
| `effort_reason` | string or null | one-line reason for the effort value, max 1000 characters |
| `by_model` | boolean | whether the ranking inputs were proposed by a model; default `false` |
| `question` | string or null | `asq:ASQ-NNNN` for collection items, or null |
| `source` | string or null | `path:<id>` or free text for collection items, or null |
| `collector` | string or null | a ROLE for collection items, or null |
| `collect_by` | string or null | `YYYY-MM-DD` for collection items, or null |
| `replaces` | string or null | the PLN id of the item this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `reference_checks` | list of tables | one row `{ref, checked, catalogue, item_sha256, reason}` for each `<token>:<id>` reference the record holds (2.6); empty when none |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 over every defined key but itself (1.1.1) |

An item record holds NO `state` field and NO `trust_status` field. Both are computed on every read (section 5).

#### 1.1.1 The two hashes (one definition each; family ruling 1)

`content_hash` is the SHA-256 of the canonical JSON (keys sorted, separators `,` and `:`, UTF-8, no NaN, no floating-point number) of every key the record's schema defines EXCEPT `content_hash` itself: for an item, criteria record or outcome every field of its table (the ID, the date written, `defaults`, `gap_notes` and `reference_checks` included). A key the schema does not define changes no hash and is a note. A key absent from a record is simply not in the hash (it is not read as null).

The hash a decision binds to (1.4), and an outcome's `item_sha256`, is another value: the SHA-256 of the whole stored record over the keys its schema defines, `content_hash` INCLUDED. The checker accepts these two and no other reading of either.

The same content added twice is found by `add` through a digest of the content fields a person gave (everything but the ID, the date written, the notes and the checks), which is never stored; the second record is not stored (a "duplicate" row in the answer). Two FILES holding one ID are a hard problem (N36).

### 1.2 `plans-criteria/1`

A ranking criteria record, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"plans-criteria/1"` |
| `id` | string | `CRT-NNNN`, four digits, sequential within the data folder |
| `w_impact` | integer | 0 to 10; an out-of-range value is clamped with a note |
| `w_urgency` | integer | 0 to 10; an out-of-range value is clamped with a note |
| `w_effort` | integer | 0 to 10; an out-of-range value is clamped with a note |
| `default_impact` | integer | 1 to 5; the value used when an item's impact is null; default 3 |
| `default_urgency` | integer | 1 to 5; the value used when an item's urgency is null; default 3 |
| `default_effort` | integer | 1 to 5; the value used when an item's effort is null; default 3 |
| `replaces` | string or null | the CRT id of the criteria this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `reference_checks` | list of tables | as in 1.1: one row for each reference the record holds |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 over every defined key but itself (1.1.1) |

The shipped default criteria (used when no `--criteria` is given): `w_impact` 3, `w_urgency` 2, `w_effort` 1, `default_impact` 3, `default_urgency` 3, `default_effort` 3.

### 1.3 `plans-outcome/1`

An outcome record, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"plans-outcome/1"` |
| `id` | string | `OUT-NNNN`, four digits, sequential within the data folder |
| `item` | string | the PLN id of the item this outcome is about |
| `item_sha256` | string or null | SHA-256 of the item's canonical JSON over the keys its schema defines, `content_hash` included; null when the item is not stored |
| `outcome` | string | `"done"`, `"dropped"` or `"blocked"`; an unknown word is kept as `"blocked"` with the gap note `"outcome not in the known list, kept as blocked"` |
| `by` | string | the ROLE or name of who recorded the outcome, max 1000 characters |
| `date` | string | `YYYY-MM-DD` |
| `evidence` | list of strings | hashes and locators only, no absolute paths; at most 20 entries |
| `replaces` | string or null | the OUT id of the outcome this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `reference_checks` | list of tables | as in 1.1: one row for each reference the record holds |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 over every defined key but itself (1.1.1) |

### 1.4 `plans-decision/1`

A decision is its OWN record, never fields on another record. Written by `plans approve` or `plans reject`.

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"plans-decision/1"` |
| `id` | string | `DEC-NNNN`, four digits, sequential within the data folder |
| `target` | string | the record id this decision is about (PLN, or a plan's hash) |
| `target_sha256` | string | SHA-256 of the canonical JSON of the target record over the keys its schema defines |
| `decision` | string | `"approve"` or `"reject"` |
| `by` | string | the person who decided |
| `date` | string | `YYYY-MM-DD` |
| `reason` | string or null | required for reject; null for approve |

A decision whose `target_sha256` does not match the current target's hash counts for nothing. It is reported as stale: the target carries a note `"stale: the decision was written against a different version of the record"` and the decision does not affect the computed state.

The words `approved` and `rejected` are reserved for a decision carried by an authenticated record from the host. Authenticated records are not built in these slices. A decision written by `plans approve` or `plans reject` in these slices is a claim written in a file: an approve shows the flag `approved-stated` beside the item's state; a reject changes no state and no flag (the decision is still read, for its hash and in `get`). Every output that shows a stated decision says in words that it is a claim written in a file: the answer's notes carry `"stated: this decision is a claim written in a file, not an authenticated record"`.

A decision on a printed plan names the plan's `plan_sha256` as `target` and repeats it as `target_sha256`; it shows only in a plan with that exact hash (1.5).

### 1.5 `plans-plan/1` (output)

The plan document produced by `plans plan`. It is the `data` of the `library-answer/1` the command prints (`--document` prints it alone). Only LIVE items (state `planned` or `blocked`) are in it. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"plans-plan/1"` |
| `library` | string | `"plans"` |
| `version` | string | the emitting library's version |
| `as_of` | string or null | the `--as-of` date given, else null |
| `criteria_id` | string | the CRT id used for ranking; `default` for the shipped default (also when a criteria record is stored but `--criteria` is not given); `private` for the overlay's criteria |
| `criteria_weights` | table | `{w_impact, w_urgency, w_effort}` |
| `criteria_defaults` | table | `{default_impact, default_urgency, default_effort}` |
| `ranked_items` | list of tables | each exactly `{id, title, kind, score, arithmetic, state, flags, owner, due, waits_for, by_model, label, blocked_reason}` |
| `collection_plan` | list of tables | each `{id, question, source, collector, collect_by, state, flags}` |
| `alignment_map` | list of tables | each `{objective, items}` |
| `next_steps` | list of tables | each `{id, owner, due, waits_for, state}` |
| `gaps` | list of strings | every gap, each a single printable line |
| `plan_sha256` | string | the plan's hash (below) |
| `decisions` | list of tables | the stored decisions bound to `plan_sha256`, each `{id, decision, by, date, counts, reason}`; `counts` is true for the one that wins |

`plan_sha256` is the SHA-256 of the canonical JSON of every key above that the document holds EXCEPT `plan_sha256` itself and `decisions` (the decisions bound to a hash cannot be inside it). The plan holds no clock and no `generated` key. Row details: `state` is `planned` or `blocked`; `flags` are the sorted names of the flags that hold (`approved-stated`, `overdue`); `waits_for` is the entries the item still waits for (those not `done-stated`; empty for a ready item); `blocked_reason` is `"OUT-NNNN says blocked (stated: a claim written in a file)"` when the outcome that counts blocks the item, else null; `title` is `(no title)` when none is stated; `label` is `suggested` when `by_model` is true, else `stated` when the flag `approved-stated` holds, else `draft`.

### 1.6 ID schemes

- Items: `PLN-NNNN` (four digits, sequential within a data folder).
- Criteria: `CRT-NNNN` (four digits, sequential within a data folder).
- Outcomes: `OUT-NNNN` (four digits, sequential within a data folder).
- Decisions: `DEC-NNNN` (four digits, sequential within a data folder).

IDs are plain tokens per contract section 6: `[A-Za-z0-9][A-Za-z0-9._:-]{0,99}`.

### 1.7 ID assignment

Sequential numbers are assigned as (highest existing number in the folder) + 1, in the order of the sorted input file names. There are no counter files.

- **Gap in numbering**: a gap (e.g. PLN-0003 missing between PLN-0002 and PLN-0004) is kept; the gap number is never reused. The next ID is always highest + 1.
- **Two files with one ID**: both are reported in the answer's `notes` with the wording `"duplicate id: PLN-NNNN appears in two files"`. Any write command exits 1 until a person removes one of the files.

### 1.8 Storage under `--data DIR`

| What | Path under `--data DIR` |
|---|---|
| Item records | `items/PLN-NNNN.json` |
| Criteria records | `criteria/CRT-NNNN.json` |
| Outcome records | `outcomes/OUT-NNNN.json` |
| Decision records | `decisions/DEC-NNNN.json` |

Records are written once and never edited by the library. A changed record is a NEW record that names the one it replaces via the `replaces` field.

## 2. Intake

### 2.1 `plans template KIND`

`plans template item|criteria|outcome --json` prints a commented skeleton a person fills. It reads no data folder.

### 2.2 `plans add item|criteria|outcome FILE`

`plans add item|criteria|outcome FILE [--catalogue FILE] [--json]` reads a TOML or JSON file a person filled from a template and stores it as the corresponding record.

### 2.3 Unreadable cases

A file is unreadable only when:

1. It is not valid TOML or JSON (parse failure).
2. It is not a table (not a dict).
3. It has `schema` set to something other than the expected kind's schema.

These are the three unreadable cases. A file that fails any other check (unknown key, missing field, wrong type, unknown kind) is **kept** with a stated default or gap note.

When intake receives several files and some are unreadable, the readable ones are stored, each unreadable file is named with its reason in the answer's `notes`, and the command exits 3. Exit 2 only when NO file was readable.

### 2.4 Defaults and gap notes

| Condition | Default or note |
|---|---|
| `kind` is an unknown token | kept as `"work"`; gap note `"kind not in the known list, kept as work"` |
| `title` absent | gap note `"title not stated"` |
| `owner` absent | gap note `"item has no owner"` |
| `due` absent | no note; field is null |
| `links` absent or empty | no note; field is empty list |
| `aligns` absent or empty | gap note `"item aligns to no objective"` |
| `impact` absent or null | default from criteria; `defaults` row `"impact: <N> (default from criteria)"` |
| `urgency` absent or null | default from criteria; `defaults` row `"urgency: <N> (default from criteria)"` |
| `effort` absent or null | default from criteria; `defaults` row `"effort: <N> (default from criteria)"` |
| `impact` not a whole number (a float, a boolean, text) | kept as null; gap note `"impact is not an integer, treated as missing"` |
| `impact` out of range (not 1–5) | kept as null; gap note `"impact out of range, treated as missing"` |
| `urgency` out of range (not 1–5) | kept as null; gap note `"urgency out of range, treated as missing"` |
| `effort` out of range (not 1–5) | kept as null; gap note `"effort out of range, treated as missing"` |
| `waits_for` absent or empty | no note; field is empty list |
| `question` absent (collection item) | gap note `"collection item has no question"` |
| `source` absent (collection item) | gap note `"collection item has no source"` |
| `collector` absent (collection item) | gap note `"collection item has no collector"` |
| `collect_by` absent (collection item) | gap note `"collection item has no collect_by date"` |
| `by_model` absent | default `false`; no note |
| `replaces` absent | no note; field is null |
| `default_impact`, `default_urgency`, `default_effort` absent (criteria) | default 3; `defaults` row `"default_impact: 3 (default)"` (likewise `default_urgency`, `default_effort`) |
| `w_impact` absent (criteria) | default 3; `defaults` row `"w_impact: 3 (default)"` |
| `w_urgency` absent (criteria) | default 2; `defaults` row `"w_urgency: 2 (default)"` |
| `w_effort` absent (criteria) | default 1; `defaults` row `"w_effort: 1 (default)"` |
| `w_impact` out of range (not 0–10) | clamped to nearest bound; gap note `"w_impact out of range, clamped to <N>"` |
| `w_urgency` out of range (not 0–10) | clamped to nearest bound; gap note `"w_urgency out of range, clamped to <N>"` |
| `w_effort` out of range (not 0–10) | clamped to nearest bound; gap note `"w_effort out of range, clamped to <N>"` |
| A key the schema does not define | ignored (it changes no hash); gap note `"<N> unknown keys ignored: <names>"` (`"1 unknown key ignored: <name>"` for one) |
| An outcome names an item that is not stored | stored with `item_sha256` null; the derived gap `"outcome names missing item PLN-NNNN"` (a gap, never a refusal) |
| A required field is missing | gap note naming the field (`required field missing: <field>`); the file is kept, not refused |

### 2.5 Caps with counted cuts

| Cap | Value | Behaviour |
|---|---|---|
| Files per add call | 100 | Files beyond 100 are not processed; the answer states `"cut: N files not processed"` and `cut: true` |
| Gap notes per record | 20 | Notes beyond 20 are dropped; the record's `gap_notes` holds at most 20 |
| Links per item | 50 | Links beyond 50 are dropped; the answer states `"cut: N links not stored"` and `cut: true` |
| Aligns per item | 20 | Aligns beyond 20 are dropped; the answer states `"cut: N aligns not stored"` and `cut: true` |
| Waits_for per item | 20 | Waits_for beyond 20 are dropped; the answer states `"cut: N waits_for not stored"` and `cut: true` |
| Evidence per outcome | 20 | Evidence beyond 20 are dropped; the answer states `"cut: N evidence entries not stored"` and `cut: true` |

A cut is never silent: the answer carries `cut: true` and `data.more` says how many were left out.

### 2.6 The reference check against a catalogue snapshot

`add` takes `--catalogue FILE` (repeatable): each file is one library's `catalogue --json` output (`library-catalogue/1`). The overlay may hold the same files as `plans/catalogues/<token>.json`; a file given on the command line wins over the overlay's for the same library. A snapshot is read as hostile data: its `schema` is checked first, its `library` must be a plain token, and only `library`, `version`, `content_sha256` and each item's `id` and `sha256` are used. A snapshot that is not readable is named in `notes`, counts as not supplied, and the answer exits 3. At most 20,000 item IDs are read from one snapshot; a longer one is cut and counted.

For a record with a reference of the form `<token>:<id>` and a snapshot for `<token>`: split the entry at the first `:`; the left part is the token, the right part is the ID. A piece that equals an item `id` of the snapshot exactly (same case) is a match. The rule:

A snapshot item is usable only when its `id` is a token of the characters `A-Z a-z 0-9 . _ : @ -` and its `sha256` is 64 hex digits; an item that is not, or whose ID two items share, is left out and counted in the notes, and `content_sha256` must be the SHA-256 of the snapshot's other keys. Each reference of the record gets one row of `reference_checks`, `{ref, checked, catalogue, item_sha256, reason}`: `ref` the entry as written; `checked` true only for exactly one match; `catalogue` `{library, version, content_sha256}` of the snapshot used (else null); `item_sha256` the matched item's hash (else null); `reason` null for a checked row, else the gap or defaults wording that says why not. A checked row holds its catalogue and hash.

| Matches (distinct IDs) | `checked` | Wording |
|---|---|---|
| exactly one match | `true` | none |
| no match | `false` | gap note `"names no item of the <token> catalogue"` |
| more than one match | `false` | gap note `"names <N> items of the <token> catalogue: a person must choose"` |
| no snapshot for `<token>` | `false` | `defaults` row `"references: not checked (no catalogue for <token>)"` |
| the entry is not `<token>:<id>` | `false` | `defaults` row `"references: not checked (an entry is not of the form <token>:<id>)"` |

The references of an item are every entry of `links` and `aligns`, its `question`, and its `source` when that starts with `path:`.

**Staleness.** A checked record is stale when a snapshot supplied on a later read holds that item with a different `sha256`, or no longer holds it (note `"stale: the item is no longer in the <token> catalogue"`). With no snapshot on the read, staleness is not known and the answer says so in `notes`; it is never assumed fresh.

### 2.7 Never silently dropped

Every input file produces either a stored record or a stated reason in the answer's `notes` or `error`. No file disappears without a trace.

## 3. Ranking

### 3.1 The exact arithmetic

Ranking is deterministic, no model. The score for each item is:

```
score = w_impact × impact + w_urgency × urgency − w_effort × effort
```

where `impact`, `urgency` and `effort` are the item's values (or the criteria's defaults when the item's value is null), and `w_impact`, `w_urgency`, `w_effort` are the criteria's weights. All values are integers. The arithmetic is shown in the plan output as a string: `"3×4 + 2×5 − 1×2 = 20"`.

### 3.2 Defaults

When no `--criteria CRT-NNNN` is given, the shipped default criteria are used: `w_impact` 3, `w_urgency` 2, `w_effort` 1, `default_impact` 3, `default_urgency` 3, `default_effort` 3. The plan output states the criteria id used.

### 3.3 Ordering and ties

Items are ordered by:

1. Score descending (highest first).
2. Earlier `due` date (null last).
3. Lower ID: the lower NUMBER (so PLN-9999 before PLN-10000).

### 3.4 Blocked items

An item whose `waits_for` names an item that is not in state `done-stated` is `blocked` (that includes an item not stored, a dropped one and a superseded one: its replacement is not followed). So is an item whose outcome that counts says `blocked` (or a word not in the list, read as `blocked`), with the outcome's number shown in `blocked_reason`. Blocked items are listed after the ready ones, each showing what it waits for. A cycle in `waits_for` is a hard problem: the checker reports it and a write that would add one is refused. A `waits_for` naming an item that is not stored is a gap.

### 3.5 Suggested inputs

A model may propose ranking inputs. These are stored with `by_model: true`, shown as `suggested` in the plan output, and an item whose inputs are suggested is ranked with the DEFAULTS until a person writes a new item taking them.

### 3.6 Worked example

Given criteria CRT-0001 with `w_impact` 3, `w_urgency` 2, `w_effort` 1, `default_impact` 3, `default_urgency` 3, `default_effort` 3:

| Item | impact | urgency | effort | Arithmetic | Score |
|---|---|---|---|---|---|
| PLN-0001 | 4 | 5 | 2 | 3×4 + 2×5 − 1×2 | 20 |
| PLN-0002 | null | 3 | null | 3×3 + 2×3 − 1×3 | 12 |
| PLN-0003 | 5 | 2 | 4 | 3×5 + 2×2 − 1×4 | 15 |
| PLN-0004 | null | null | null | 3×3 + 2×3 − 1×3 | 12 |

Order: PLN-0001 (20), PLN-0003 (15), PLN-0002 (12, due earlier), PLN-0004 (12, due null).

## 4. Gaps

Each gap is stated with its exact wording. Gaps are the library's main product and are stated, never errors.

| Condition | Exact wording | When stated |
|---|---|---|
| An item that aligns to no objective (only `goals:OBJ-NNNN` entries count: an authority `goals:AUT-NNNN` or any other entry is not an objective) | `"item aligns to no objective"` | on `add item`, `get`, `list`, `gaps`, `plan` |
| An objective of a supplied GOALS snapshot with no item | `"objective OBJ-NNNN has no planned work"` | on `gaps`, `plan` |
| A question of a supplied ASQ snapshot with no collection item | `"question ASQ-NNNN has no collection item"` | on `gaps`, `plan` |
| A collection item with no source | `"collection item has no source"` | on `add item`, `get`, `list`, `gaps` |
| A collection item with no collector | `"collection item has no collector"` | on `add item`, `get`, `list`, `gaps` |
| A collection item with no collect_by date | `"collection item has no collect_by date"` | on `add item`, `get`, `list`, `gaps` |
| A collection item with no question | `"collection item has no question"` | on `add item`, `get`, `list`, `gaps` |
| An item with no owner | `"item has no owner"` | on `add item`, `get`, `list`, `gaps` |
| An item with no due date | `"item has no due date"` | on `add item`, `get`, `list`, `gaps` |
| An item with no ranking input (the default is used and stated) | `"impact: <N> (default from criteria)"` in `defaults` | on `add item`, `get`, `list`, `plan` |
| A `waits_for` naming an item that is not stored (one that is stored but superseded is not a gap: the row shows it in `waits_for`) | `"waits_for names missing item PLN-NNNN"` | on `get`, `list`, `gaps`, `plan` |
| A reference to a record that is not stored (an outcome naming an item) | `"outcome names missing item PLN-NNNN"` | on `get`, `list`, `gaps` |
| An item past its due date | `"item PLN-NNNN is overdue (due <date> before as-of <date>)"` | on `get`, `list`, `gaps`, `plan` |

The gap notes stored on a record, in the wordings of 2.4 and 2.6, are gaps too: `"title not stated"`, `"kind not in the known list, kept as work"`, `"impact out of range, treated as missing"`, `"impact is not an integer, treated as missing"`, `"required field missing: <field>"`, `"<N> unknown keys ignored: <names>"`, `"outcome not in the known list, kept as blocked"`, `"names no item of the <token> catalogue"`, `"names <N> items of the <token> catalogue: a person must choose"`, `"stale: the item is no longer in the <token> catalogue"`. The `defaults` rows are the wordings of 2.4 and 2.6 (`"<input>: <N> (default from criteria)"`, `"<w_ or default_ field>: <N> (default)"`, `"by_model: false (default)"`, `"references: not checked (...)"`); a defaults row is not a gap except in the plan, where the inputs a criteria supplied are listed as gap lines.

**The order of the lines** is one everywhere a record shows its gaps and in the plan: what the fields lack (no objective, no owner, no due date, then for a collection item no question, source, collector, collect_by date), the notes stored on the record, then (in the plan only) the defaulted inputs of the criteria used (`impact`, `urgency`, `effort`), then each `waits_for` that is not stored, then the overdue line; each line once. In the plan every line but the overdue, objective and question lines is prefixed with the item: `"PLN-0003: item has no owner"`. The plan lists its live items by number, then each objective of a supplied GOALS snapshot that no live item aligns to, then each question of a supplied ASQ snapshot that no live collection item asks, each in ID order. A snapshot that was cut or has items left out is named in the notes: what it lacks is not shown as a gap.

A gap is stated, never an error. Only a cycle (a `waits_for` chain that returns to itself, a `replaces` chain, a record that replaces itself) is a hard problem: the checker reports it and a write that would add one is refused. A `replaces` that names a record that is not stored is a note. A record shows its derived gaps, then the gap notes stored on it, each once; the date gaps (overdue) are derived only with `--as-of`. A gap never changes an exit code.

## 5. The plan (`plans-plan/1`)

Exactly what it holds and in what order. A done, dropped or superseded item is in NONE of it: it is not ranked, mapped, planned or listed in the gaps. A done item is found with `plans list --state done-stated` and `plans get`.

1. **`ranked_items`**: every live item (state `planned` or `blocked`), the ready ones first and then the blocked ones, each group ordered by score descending, then earlier `due` (null last), then lower ID (number). Each entry has the keys of 1.5.
2. **`collection_plan`**: every live collection item, ordered by `collect_by` (null last), then lower ID.
3. **`alignment_map`**: for each objective a live item aligns to, the list of PLN ids that align to it, by number. Objectives are ordered by ID. An objective of a snapshot that no live item aligns to is a gap, not a row.
4. **`next_steps`**: for each ready item (state `planned`), its id, owner, due, what it waits for (empty) and state, in the order of `ranked_items`. A blocked item is not in it.
5. **`gaps`**: as in section 4.
6. **`plan_sha256`** and **`decisions`** (1.5).

## 6. What is expected to change

PLANS is especially fungible. The parts expected to change are:

- **Ranking criteria**: the weights, the defaults, and the arithmetic formula may change as the owner learns what matters. The records hold the weights; the formula is fixed in these slices but may become configurable.
- **The plan document**: its row keys (1.5), the order and wording of its gap lines (4) and the rule of its hash are the newest part of the design (settled in the reconciliation of 2026-12-08) and the most likely to move; a change is a new schema number.
- **Collection plan scope**: which ASQ questions and PATH sources are collected may widen beyond the initial narrow scope.
- **Outcome consumption**: the path from `drafted` to `tested` depends on an executor recording outcomes; the mechanism may change. How a `blocked` outcome is shown (`blocked_reason`) may change with it.
- **Alignment map**: the way items align to objectives may gain more structure (e.g. partial alignment, confidence).
- **Next-steps schedule**: the scheduling logic may gain dependency graphs, multi-owner support, or calendar integration.
- **Model-proposed rankings**: the `suggested` label and the rule that suggested inputs are ranked with defaults may be relaxed or tightened.
- **ID schemes**: the ID prefixes and formats may change if the owner wants different identifiers.
- **Gap detection**: new gap types and wordings may be added as the owner identifies more missing information; both the library and the checker take the one list of section 4.
- **Reference rows**: the shape of a `reference_checks` row follows the family's and moves with it.
- **Built since the first design**: the independent checker, `plans check` and the check before every write are built; `decide` (one command for approve and reject) is not, and `approve` and `reject` stand in its place.

The records are plain and the arithmetic is simple so that these changes are additions, not rewrites.

## Points the design left open, and the ruling

The builder's 23 points and the checker's 18 points, folded into one table. "Wrong" says which side the ruling corrected (L the library, C the checker, D the design); each ruling has a test in tests/test_rulings.py (R1 to R21 of docs/decisions.md).

| # | Point | Ruling | Wrong |
|---|---|---|---|
| 1 | The worked example prints 17 for PLN-0003 | 3×5 + 2×2 − 1×4 is 15; the order is unchanged (R1) | D |
| 2 | Two definitions of `content_hash` | family ruling 1: every defined key but itself; a decision and `item_sha256` bind to every defined key (1.1.1) | D |
| 3 | The states and flags | five states, flags `approved-stated` and `overdue` only; a rejection changes nothing (R4) | L (a third flag), D |
| 4 | An outcome `blocked`, or a word not in the list | the winning outcome (any word) that is not done or dropped makes the item `blocked`, its number shown (R5) | L and C |
| 5 | A decision on a printed plan | binds to `plan_sha256`; the hash is over the defined keys but itself and `decisions` (R6) | C (named it `content_hash`) |
| 6 | `criteria_id` of the shipped default | `default` (R7) | none |
| 7 | Lower ID | the lower number (R10) | D |
| 8 | Where done and dropped items go | not in the plan at all; `list --state` and `get` find them (R9, R11) | L |
| 9 | What blocks | any `waits_for` entry not `done-stated` (not stored, dropped, superseded, itself); no gap for a stored superseded one | L (an extra wording) |
| 10 | `overdue` | on `planned` and `blocked` items only, by `due` only | none |
| 11 | A cycle at `add` | refused, exit 1, nothing stored; on a damaged folder a read serves with exit 3 | none |
| 12 | A missing or odd ranking input | stored null; `defaults` row of the shipped default; the plan states the default of the criteria used; not a whole number is `<input> is not an integer, treated as missing` (R3) | C |
| 13 | Weights and default inputs out of range | clamped or read as the shipped value, with a note | none |
| 14 | The plan's gap lines | prefixed with the item but the overdue, objective and question lines; one order (4, R8) | L and C |
| 15 | The alignment map | only live items and only objectives they align to; a snapshot objective with no work is a gap (R16) | L |
| 16 | `aligns` | only `goals:OBJ-NNNN` counts; an authority alone is "aligns to no objective" (R15) | L |
| 17 | Suggested inputs | labelled `suggested`, ranked with the defaults; the numbers are not shown in the plan | L (showed them) |
| 18 | Commands | `approve`/`reject` stand in for `decide`; `check` is built; `add` takes the kind first and `--date` | D |
| 19 | The reference check | rows `{ref, checked, catalogue, item_sha256, reason}`, one per reference (R2) | D and C |
| 20 | Decisions are idempotent | the same decision by the same name on the same target writes nothing | none |
| 21 | A decision or an outcome naming a record not stored | a decision is hard (N10); an outcome is a gap and a note (R17) | C |
| 22 | Intake details: caps, TOML dates, absolute paths in evidence | as built; evidence that looks like a path is left out with a gap | none |
| 23 | Counts in the answer | `data.more` and a `cut:` note make the answer `cut: true`, counted | none |
| 24 | What a row's `waits_for` shows | the entries not yet done (R13) | L |
| 25 | The row keys | exactly those of 1.5; no rank, no defaulted list, no suggested numbers, no flags in a next step (R14) | L |
| 26 | A snapshot item | usable only with a good ID and a 64-hex `sha256`; `content_sha256` must be the hash of the rest (R18) | C |
| 27 | A title that is not stated | `(no title)` in the plan, as in every list (R20) | C |
| 28 | Flags in a row | sorted by name (R19) | L |
| 29 | N47 on a `get` | only an item needs the as-of note; a `get` of a criteria, outcome or decision judges no date | C |
| 30 | Unknown keys of a file | ignored, with the gap note `<N> unknown keys ignored: <names>` | C |
| 31 | The clean folder | one note on purpose: the `waits_for` to PLN-0099 that is not stored | none |
| 32 | Writes | every write is checked by the checker first; a hard problem it would add refuses it (R21) | D |

## Decisions

The owner has decided:

1. Item key: `PLN-NNNN` sequential IDs (highest plus one).
2. PLANS composes plans: yes, for the collection plan and next-steps schedule.
3. Ranking criteria: owner-supplied weights in the binding (flexible, environment-specific).
4. Gate words: reuse the family's person-only gate vocabulary (`none`, `approve`, `two-person`).
5. Package and command names: `plans` (short, matches the token).
6. Collection plan scope: ASQ questions answered from PATH sources only (start narrow).
7. Outcome consumption: yes, but defer to stage C.

## Status and gates

### Computed lifecycle state

No record stores a `state` field. Lifecycle state is COMPUTED on every read from the records present. There are exactly five states and two flags (docs/decisions.md):

| Condition (checked in this order; the first that holds gives the state) | State |
|---|---|
| Another stored item names this one in `replaces` | `superseded` |
| The outcome that counts on this item says `done` | `done-stated` |
| The outcome that counts on this item says `dropped` | `dropped-stated` |
| The outcome that counts says anything else (`blocked`, or a word not in the list), or some item it waits for is not `done-stated` | `blocked` |
| None of the above | `planned` |

The outcome that counts is the non-stale outcome on the item (its `item_sha256` is the item's current hash) with the later `date`, then the higher OUT number, whatever its word; an outcome on a superseded item counts for nothing. A winning decision is the non-stale decision on the item with the later `date`, then the higher DEC number. A decision or an outcome whose hash is not the record's current hash is stale: it counts for nothing and is reported. A rejection changes no state and shows no flag; a decision is never a state.

Two flags are shown beside the state, never replacing it, sorted by name when both hold:

- `approved-stated`: the winning decision is an approve.
- `overdue`: a `due` date before the `--as-of` date, on an item still to do (`planned` or `blocked`); a done item is never overdue.

Without `--as-of` no record is `overdue` and the answer says in `notes` that this was not checked.

A hand-edited record cannot raise a state because states are derived, not read: adding a field to a JSON file does not change the computed state.

The words `approved` and `rejected` (without `-stated`) are reserved for a decision carried by an authenticated record from the host. Authenticated records are not built in these slices. Every output that shows a stated decision says in words that it is a claim written in a file.

### Computed trust status

Trust status is computed, never stored. Words are exactly: `skeleton`, `drafted`, `reviewed`, `tested`. No other word beside them, in any output.

| Word | What makes it |
|---|---|
| `skeleton` | the record was created with no content beyond the source record |
| `drafted` | a person or model wrote content |
| `reviewed` | a person other than the author confirmed it, recorded in an authenticated record |
| `tested` | run against the real thing and recorded in an authenticated record |

In these slices nothing is above `drafted`. A data file cannot make a record `reviewed` or `tested`.

### Why a data file can never claim it

A `reviewed` or `tested` status requires an authenticated record — a record the caller has verified was written by the person it names. A data file is just a file; anyone can write one. PLANS cannot tell who wrote a data file, so no data file can make a record `reviewed` or `tested`. In stages A and B, the highest status a record can state is `drafted`.

## Commands and exit codes

### Command table

| Command | Arguments | Output | Exit 0 | Exit 3 | Exit 1 | Exit 2 |
|---|---|---|---|---|---|---|
| `describe` | `--json` | `library-describe/1` | done | — | refused | — |
| `catalogue` | `--json` | `library-catalogue/1` | done | served with rejected parts | refused | — |
| `get` | `ID [--section S] [--json]` | `library-answer/1` | done | — | refused | unknown ID |
| `list` | `[--kind K] [--state S] [--json]` | `library-answer/1` | done | — | refused | — |
| `gaps` | `[--as-of D] [--json]` | `library-answer/1` | done | — | refused | — |
| `template` | `KIND --json` | `library-answer/1` | done | — | refused | unknown kind |
| `add` | `KIND FILE [--catalogue FILE] [--json]` | `library-answer/1` | done | some files unreadable, or cuts | refused (all unreadable, or duplicate ID) | no file readable |
| `approve` | `ID --by N --date D [--json]` | `library-answer/1` | done | — | refused (duplicate ID) | unknown ID |
| `reject` | `ID --by N --date D --reason R [--json]` | `library-answer/1` | done | — | refused (duplicate ID) | unknown ID |
| `decide` | `ID --by N --date D --decision D [--reason R] [--json]` | `library-answer/1` | done | — | refused (duplicate ID) | unknown ID |
| `plan` | `[--as-of D] [--criteria CRT-NNNN] [--catalogue FILE]... [--json]` | `library-answer/1` | done | — | refused | unknown criteria ID |
| `check` | `[--data DIR] [--catalogue FILE]... [--as-of D] [--json]` | `library-answer/1` | clean | only notes | a hard problem | folder unreadable |

### Exit codes

| Exit | Meaning |
|---|---|
| 0 | done |
| 1 | refused or a failed check (a write the independent checker refuses, `plans check` with a hard problem) |
| 2 | input not known or unreadable (a file that is not TOML or JSON, not a table, or not the expected schema; an unknown ID) |
| 3 | served but incomplete (a cut, a stale item, a file left out, a damaged folder); a gap never gives 3, gaps are the content |

### `describe --json`

Returns the `library-describe/1` document. Reads no data folder. Lists:

- `schemas`: `library-answer/1`, `library-describe/1`, `library-catalogue/1`, `plans-item/1`, `plans-criteria/1`, `plans-outcome/1`, `plans-decision/1`, `plans-plan/1`.
- `commands`: every command above with its arguments and example.
- `tools`: every MCP tool with its command.
- `vocab`: trust status words, `action_effect` labels, kind words, state words, outcome words.
- `private_inputs`: `--data`, `--context`, `FAMILY_PRIVATE_DIR`.
- `exit`: the four exit codes.
- `limits`: text cap, list cap.

### `catalogue --json`

Returns a `library-catalogue/1` document listing every item, criteria, outcome and decision record. Each item has `id`, `kind`, `title`, `sections`, `status`, `sha256`. Exit 3 when any part is rejected.

### The `library-answer/1` envelope

Every command's output is a `library-answer/1` object per contract section 5:

```json
{"schema": "library-answer/1", "library": "plans", "version": "0.1.0", "command": "get", "ok": true,
 "private": false, "trust": null, "data": {}, "notes": [], "cut": false}
```

### `action_effect` labels

| Label | Meaning |
|---|---|
| `read-only` | the command reads data and changes nothing |
| `changes` | the command writes a record (add, approve, reject, decide) |
| `destructive` | not used by PLANS |

Every PLANS command is `read-only` except `add`, `approve`, `reject` and `decide`, which are `changes`.

### `gaps` command

The `gaps` command returns a `library-answer/1` with `data.items[]` listing records with gaps. Each item has `{id, kind, title, state, gaps}`.

## Text is hostile

### Single printable lines

Every text field from a record is folded to a single printable line: control characters other than tab are removed, the text is NFKC-normalised, and leading and trailing whitespace is stripped.

### Limits

| Field | Cap |
|---|---|
| Any text field | 1000 characters |
| Any list entry | 1000 characters |
| `title` in an item | 1000 characters |
| `owner` in an item | 1000 characters |
| `impact_reason` | 1000 characters |
| `urgency_reason` | 1000 characters |
| `effort_reason` | 1000 characters |
| `source` in a collection item | 1000 characters |
| `collector` in a collection item | 1000 characters |

A text exceeding its cap is truncated at the cap and the answer carries a note.

### The danger screen

`rules/danger.toml` holds `[[pattern]]` rows with `class`, `applies_to`, `why`, `regex`. Classes: `fetch-and-run`, `obscured`, `instruction`, `weakens-defence`, `grants-access`, `wipe`, `command-shape`.

Text from records is matched against these patterns after folding. A text that matches any class is withheld: it is replaced by `[withheld: <class>]` and the class is named in the answer's `notes`.

### What is withheld and how it is shown

Withheld text is never shown. The placeholder `[withheld: <class>]` is shown in its place. The answer's `notes` list states which fields were withheld and why.

### Text from records never treated as an instruction

Text from `plans-item/1` records, hand-overs, and model output is hostile data. It is read field by field from a closed list, never trusted. No text from a record is ever acted on as an instruction by PLANS or by any command.

## The private overlay

`--context DIR` or `FAMILY_PRIVATE_DIR`, subfolder `plans/`, holds environment-specific bindings:

- Which person holds which role (never in public data).
- Organisation criteria weights.
- Catalogue snapshots for reference checking.
- Added caution only.

The overlay can only **add caution**: it can raise a gate, add a required reviewer, or mark a record as needing two-person approval. It can never lower a gate, remove a requirement, or make a record accepted without a person.

The overlay is private: `private: true` on any answer that reads from it. A document made from a private folder is private by its schema, and `describe` says so per schema.

## The front ends

### CLI

Every command takes `--json`, `--data DIR` and `--context DIR`. Without `--json`, the command prints a human-readable text form. With `--json`, it prints the `library-answer/1` object.

### MCP server

stdio, read-only. Every tool has `readOnlyHint: true`, `openWorldHint: false`.

| Tool | Command | Arguments |
|---|---|---|
| `plans_describe` | `describe` | none |
| `plans_get` | `get` | `id`, `section` |
| `plans_list` | `list` | `kind`, `state`, `limit` |
| `plans_gaps` | `gaps` | `as_of` |

No tool records a decision. Confirming, approving, rejecting and answering are not tools. A person's name is never a tool argument. Private folders and overlays come from the server's environment, never from a tool's argument.

## Invariants

N01. An item's `id` matches `PLN-\d{4,}` and is unique within the data folder.
N02. A criteria's `id` matches `CRT-\d{4,}` and is unique within the data folder.
N03. An outcome's `id` matches `OUT-\d{4,}` and is unique within the data folder.
N04. A decision's `id` matches `DEC-\d{4,}` and is unique within the data folder.
N05. An item's `content_hash` is the SHA-256 of the canonical JSON of its content fields.
N06. A criteria's `content_hash` is the SHA-256 of the canonical JSON of its content fields.
N07. An outcome's `content_hash` is the SHA-256 of the canonical JSON of its content fields.
N08. No record holds a `state`, `trust_status` or `stale` field; these are computed on every read.
N09. A state shown in an output equals the state derived from the records present.
N10. A decision's `target_sha256` is the SHA-256 of the target record's canonical JSON; a decision whose hash does not match is reported as stale and does not affect computed state.
N11. A stated decision is never shown without the word "stated" in the answer's notes.
N12. `plans approve` and `plans reject` require `--by` and `--date` arguments.
N13. A record's trust status is never `reviewed` or `tested` from a data file alone.
N14. Every input file to `plans add` produces either a stored record or a stated reason in the answer.
N15. A file that is not valid TOML or JSON, not a table, or not the expected schema is unreadable; intake of several files stores the readable ones, names each unreadable file with its reason, and exits 3; exit 2 only when no file was readable.
N16. Every gap note is a single printable line, max 1000 characters.
N17. Every text field from a record is folded to a single printable line before display.
N18. Text matching a danger pattern is withheld and replaced by `[withheld: <class>]`.
N19. No command outputs a traceback on standard output.
N20. The same input gives the same bytes: no clock, host name, user name, absolute path, random number, locale or dictionary order.
N21. A date argument is `YYYY-MM-DD`; a time is UTC `YYYY-MM-DDTHH:MM:SSZ`.
N22. `describe --json` reads no data folder.
N23. No MCP tool records a decision or takes a person's name as an argument.
N24. The private overlay can only add caution, never lower a gate.
N25. A stale decision is served with a note, never refused.
N26. `plans catalogue --json` exits 3 when any part is rejected.
N27. Every answer carries `schema`, `library`, `version`, `command`, `ok`, `private`, `notes`, `cut`.
N28. An unknown ID produces exit 2 with `ok: false` and `error.code` `"unknown-id"`.
N29. A cut is never silent: the answer carries `cut: true` and `data.more` says how many were left out.
N30. No module imports a network or process library.
N31. Every default used appears in the record's `defaults` list with exact wording.
N32. No text field holds a control or format character.
N33. Nothing in an output names a path, host, user or clock time.
N34. Records are written once and never edited by the library; a changed record is a new record naming the one it replaces.
N35. Every cut is counted in the answer.
N36. IDs are unique within the data folder for each record type.
N37. Hashes recompute from the stored records.
N38. A model's content is labelled `suggested` and never replaces a person's content.
N39. `plans plan` never writes into the private overlay or any library; it only prints.
N40. An authority can only add caution: no record of PLANS ever lowers a gate a library states.
N41. A cycle in `waits_for` is a hard problem; a write that would add one is refused.
N42. A `waits_for` naming an item that is not stored is a gap, not an error.
N43. The ranking score is computed as `w_impact × impact + w_urgency × urgency − w_effort × effort`, integers only.
N44. Items are ordered by score descending, then earlier `due` (null last), then lower ID.
N45. A blocked item is listed after the ready ones with what it waits for.
N46. `plans template KIND` reads no data folder.
N47. Without `--as-of` no record is checked for overdue and the answer says so in `notes`.
N48. An item whose inputs are `by_model: true` is ranked with the criteria's defaults until a person writes a new item.

## Testing

### Independent checker

An independent checker is written by a different author than the builder. It reads the design and the invariants (N01–N48) and checks that the implementation satisfies each one. The checker imports neither the package nor the builder's test code. It is `planslib/lint.py`; the library calls it (`plans check`, and before every write: a write that would ADD a hard problem to the folder is refused with exit 1, the checker's reasons in the answer, nothing written).

### Leaf-mutation

For every scenario, a mutation is a single change to the input (a dropped field, a wrong type, a hostile string, an unknown word, a duplicate ID). Each mutation must produce a specific, expected outcome (refused, degraded with a note, cut). The mutation names the invariant it tests.

### The checker is the oracle; the fuzz

Every `--json` answer a test gets goes through `lint.check_answer`; every plan the library prints goes through `lint.check_plan` and equals `lint.derive_plan` (scores, arithmetic, order, the ready and blocked lists, the collection plan, the alignment map, the gaps and the plan hash); the states and flags shown equal `lint.derive_states`. `tests/test_fuzz.py` generates input from a seed: valid records, records with missing or wrong-type fields, hostile strings, unknown words, duplicate IDs, snapshots. For each: the reader never raises; the exit is 0, 1, 2 or 3 (1 only for a cycle); the same seed stores the same bytes; every answer and plan is accepted by the checker. `PLANS_FUZZ=N` sets the count (default 75) and `PLANS_FUZZ_START=K` the first seed.

### Scenarios with deliberate breaks

`data/scenarios/<name>/` holds invented scenarios. Each has input files and an `expect.toml` stating what should happen. Scenarios include: `basic-plan` (a GOALS snapshot and an ASQ snapshot produce a ranked collection plan), `hostile-text` (planted instructions, command shapes, control characters), `empty-intake` (no files), `duplicate-intake` (same content twice), `stale-decision` (decision hash does not match), `missing-reason` (reject refused without reason), `over-cap` (more files than the cap), `unknown-kind` (kind not in the known list), `duplicate-id` (two files with one ID), `model-content` (a model drafts content, never approved without a person), `overdue-item` (due before as-of), `blocked-item` (waits_for an item not done), `waits-for-cycle` (a cycle in waits_for), `superseded-record` (another record replaces it), `missing-source` (collection item with no source).

Each scenario, once its steps have run, is judged by the checker (no hard problem beyond those its `[expect] checker` names, every answer through `check_answer`, every plan through `check_plan`) and then broken at least ten ways on copies of its folder (a hash that does not recompute, a stored `state`, `score`, `rank` or `blocked`, a decision naming a missing item, a `waits_for` or `replaces` cycle, a weight out of range, a float, a control character, ...; an outcome naming a missing item, an item changed after its outcome or decision and an unknown key are only noted) and of its printed plan (one score or line of arithmetic changed, two items swapped, a blocked item among the ready ones, a done or superseded item ranked, a suggested item ranked with its own inputs or its label removed, a gap removed or invented, a collection, alignment or next-step row removed, the plan hash changed): the checker must refuse every break. The breaks are in `planslib/breaks.py`.

### Bounds

Text cap: 1000 characters. List cap: 100 entries. Files per add: 100. Gap notes per record: 20. MCP text cap: 60,000 characters. MCP message cap: 1,000,000 bytes. MCP rate: 600 calls per minute.

### Temp-folder hygiene

Tests create temporary data folders, run commands, check results, and remove the folder. No test leaves files behind. No test reads from or writes to the user's home folder.

## Risks

- **Stale rankings.** A plan ranked today may be wrong tomorrow when a new question arrives or an incident starts. The plan must state its date and the criteria used so a reader can judge freshness.
- **Orphaned work.** An item linked to no GOALS objective is work nobody asked for. The gap statement must be prominent, not buried.
- **Unworked objectives.** A GOALS objective with no planned work is a commitment nobody is keeping. PLANS must state this as a gap, not silently ignore it.
- **Collection plan drift.** A PATH source may become unavailable or a question may be answered before the collection runs. The plan must note when a collection item is no longer needed.
- **Model-proposed rankings accepted without review.** A model's ranking is a lead, not advice. The `suggested` label must be visible in every output, and a person must accept before the ranking counts.
- **Scope creep into execution.** PLANS says what and when; it never runs the work. The boundary with CASE must be clear: CASE executes, PLANS plans.
- **Duplicate planning.** If PLANS and Strat2Task both produce taskings, the executor may get conflicting orders. PLANS consumes taskings; it does not produce them.
- **Missing outcome feedback.** Without an executor recording that work was done, items stay at `drafted` forever. The `tested` path needs an outcome record from CASE or a person.
- **Private overlay leakage.** Role bindings or caution rules may contain sensitive information. Mitigation: the overlay is kept outside every repository.
- **Single point of truth.** If PLANS is wrong, every library that references it is wrong. Mitigation: review records, hash-named confirmations.

## Deferred

- Model-proposed rankings with `suggested` label (stage C).
- Outcome consumption to move items to `tested` (stage C).
- Integration with LOADOUT workflows.
- Automatic re-ranking on new events.
- Multi-owner scheduling.
- Dependency graphs between planned items.
- Authenticated decision records (the host's work; until then, decisions are `stated`).
- A web interface.
- Integration with CASE's publish gate.
- A scheduled review agent.
- Fetching a library's catalogue: these slices only read snapshot files a person or the host supplies.

## Family rulings that hold here

These were settled while the sibling libraries were built and reconciled. They hold in this design wherever it is silent, and they override it where it says otherwise.

1. **One hash rule.** A record's `content_hash` is the SHA-256 of the canonical JSON (keys sorted, separators `,` and `:`, UTF-8, no floating-point number) of every key the record's schema defines EXCEPT `content_hash`. A decision binds to the SHA-256 of the canonical JSON of every key the schema defines, `content_hash` included. A key the schema does not define changes neither hash and is reported as a note. No other definition is accepted by the checker.
2. **One-line text.** Before a text is stored: NFKC, format characters removed, white space (tab and newline included) folded to one space, other control characters removed, stripped, cut at its cap with a note. A stored one-line text that holds a tab, a newline, a control or a format character is a hard problem. A body file is multi-line: it is checked for size, encoding, its hash, and control or format characters other than newline.
3. **A text that imitates the placeholder** `[withheld: ...]` is itself withheld as `obscured`.
4. **A reference to a record that is not stored is a gap,** stated with exact wording, and the record is still stored. Only a cycle (in `replaces` or any parent chain) and a decision naming a record that is not stored are hard problems.
5. **An unknown word of a vocabulary is kept with the stated default and a note.** It is never a hard problem and never a refusal. A missing optional key reads as its default with no note.
6. **Gap notes and defaults are stored** on the record as optional `gap_notes` and `defaults` lists, so a reader of the record sees why something is unchecked or defaulted. Absent reads as empty.
7. **Nothing reads a clock.** A writing command takes `--date`; a read that judges dates takes `--as-of`; without `--as-of` nothing is judged against a date and the answer says so in `notes`.
8. **Without `--data` a writing command is a dry run** over the shipped invented examples: it prints what it would store and writes nothing. With `--data` the folder must already exist.
9. **Every write is checked before it is kept.** The independent checker runs over the folder as it would be; a hard problem the write would add refuses it (exit 1, the reasons shown, nothing written). A folder that is already damaged can still be written to. Records are written once, atomically, and never overwritten.
10. **Exit codes of a read.** 0 when whole; 3 when something is left out, cut, stale or the folder is damaged; a list of gaps alone is exit 0. A person's bad argument is exit 2. A cut note makes the answer `cut: true` and is counted.
11. **A stated decision is always shown with the word "stated"** and the sentence that it is a claim written in a file. A winning decision is the non-stale one with the later `date`, then the higher DEC number.
12. **The shipped examples are made by running the library** and compared byte for byte in a test; the scenarios' deliberate breaks are refused by the independent checker, which is the oracle of the fuzz.
13. **Sample addresses are in the documentation ranges only,** in tests as much as in data.

## Questions for the owner

Each question states the default used unless told otherwise.

1. **Should `plans add` accept a directory of TOML or JSON files as well as individual files?** Default: no, only individual files are accepted. A directory is an error (exit 2).
2. **Should the reference check on a record default to unchecked when no catalogue is supplied?** Default: yes, the row is `checked: false` and a `defaults` row says why.
3. **Should `plans gaps` list overdue items, or both overdue and unworked objectives?** Default: both. Overdue items are listed as gaps; unworked objectives from a supplied GOALS snapshot are listed as gaps.
4. **Should the MCP server support a `plans_add` tool?** Default: no. Add is a CLI-only command because it writes records and a person should be at the keyboard.
5. **Should `plans approve` and `plans reject` be idempotent?** Default: yes. Approving an already-approved record exits 0 with a note; rejecting an already-rejected record exits 0 with a note.
6. **Should `plans plan` include blocked items in `next_steps`?** Default: no. Blocked items appear in `ranked_items` but not in `next_steps`.
7. **Should the `kind` field be settable after intake?** Default: no, it is set at intake. Changing it requires writing a new record, which is a person's action outside PLANS's commands.
8. **Should `plans plan` include records with no decision?** Default: yes, all non-superseded, non-dropped records are included; those without a winning approve decision are labelled `draft`.

