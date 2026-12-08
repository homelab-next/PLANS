# PLANS: decisions

Date: 2026-12-08. These override the outline where they differ. The design (docs/design.md) is built on them.

- The owner says this library is "especially fungible": keep the first slices SMALL and the records plain, and say in the design which parts are
  expected to change. Package `planslib`, command `plans`, token `plans`. Python standard library only. Apache-2.0. It takes no action and runs no work.
- Records, each written once (a change is a NEW record naming the old one in `replaces`):
  `plans-item/1` (ID `PLN-NNNN`, highest plus one): `kind` `work` or `collection`; title; `links` (`<token>:<id>` references to the library items
  the work uses); `aligns` (references `goals:OBJ-NNNN`; optional `goals:AUT-NNNN` for the authority it runs under); `owner` (a ROLE); `due` (date or
  null); `waits_for` (PLN IDs); ranking inputs `impact`, `urgency`, `effort` (each an integer 1 to 5 or null, each with an optional one-line reason);
  for a collection item also `question` (`asq:ASQ-NNNN`), `source` (`path:<id>` or text), `collector` (a ROLE) and `collect_by` (date).
  `plans-criteria/1` (ID `CRT-NNNN`): integer weights `w_impact`, `w_urgency`, `w_effort` (0 to 10) and the default used for a missing input; one
  shipped default (3, 2, 1; missing input read as 3, stated). `plans-outcome/1` (ID `OUT-NNNN`): the item and its hash, `outcome` (`done`, `dropped`,
  `blocked`), by which ROLE or name, date, evidence as hashes and locators only. `plans-decision/1` (`DEC-NNNN`): a person approves or rejects ONE
  item or ONE printed plan (by the plan's hash), bound to its hash.
- Ranking is DETERMINISTIC, no model: score = w_impact x impact + w_urgency x urgency - w_effort x effort, integers only; order by score descending,
  then earlier `due` (null last), then lower ID. An item that waits for an item that is not `done-stated` is `blocked` and is listed after the ready
  ones with what it waits for. A cycle in `waits_for` is a hard problem; a `waits_for` naming an item that is not stored is a gap.
- Derived on every read, never stored: state `planned`, `blocked`, `done-stated`, `dropped-stated`, `superseded`; beside it the flags `overdue`
  (due before `--as-of`), `approved-stated`. A typed name proves nothing.
- Gaps are stated, never errors: an item that aligns to no objective; an objective of a supplied GOALS snapshot with no item; a question of a supplied
  ASQ snapshot with no collection item; a collection item with no source, no collector or no date; an item with no owner, no due date, no ranking
  input (the default is used and stated). Snapshots are `--catalogue FILE` documents (`library-catalogue/1`) checked by the family snapshot rule.
- The output: `plans plan [--as-of D] [--criteria CRT-NNNN] [--catalogue FILE]...` prints `plans-plan/1`: the ranked work list with each score and
  its arithmetic shown, the collection plan (question, source, collector, by when), the alignment map (objective to items), the next steps (per ready
  item: owner, due, what it waits for), and every gap. A model may propose ranking inputs: stored with `by_model: true`, shown as `suggested`, and an
  item whose inputs are suggested is ranked with the DEFAULTS until a person writes a new item taking them.
- Intake: `plans template item|criteria|outcome` prints a TOML form; `plans add FILE...` reads TOML or JSON as hostile input; only an unreadable
  file is turned away. Strat2Task taskings may be given as links (`strat2task:<id>`); PLANS never produces a tasking and never checks a chain.
- The private overlay (the family's one private repository; only its `plans/` subfolder): who holds a role, organisation criteria, snapshots: added
  caution only. Real plans live in the owner's data folder. Shipped examples are invented.

## Ruling made while reviewing the design draft

- A missing ranking input is read as 3 for impact, urgency and effort alike, so a missing effort never favours an item.
