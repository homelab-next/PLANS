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

## Rulings of the reconciliation

Made 2026-12-08 when the library (stages A and B), the independent checker (`planslib/lint.py`), the shipped examples and the design were set side by side. The design is amended where these say so; docs/design.md ends with one table of the points (the builder's 23 and the checker's 18) and says who was wrong in each. Each ruling has a test in tests/test_rulings.py.

- R1. The worked example prints 15 for PLN-0003 (3×5 + 2×2 − 1×4); the order is unchanged. The design was wrong.
- R2. One shape of a `reference_checks` row: `{ref, checked, catalogue, item_sha256, reason}`, with `catalogue` `{library, version, content_sha256}` (the family's key is `ref`). The design (a single `references_checked`) and the checker (`reference`, `sha256`, a bare catalogue hash) were wrong.
- R3. One list of defaults rows and gap wordings, in the design (2.4, 2.6, 4): `default_impact: <N> (default)` and its two kin, `<input> is not an integer, treated as missing`, `<N> unknown keys ignored: <names>`; no wording for a `waits_for` naming a stored superseded item. The checker was wrong to note the first three; the library was wrong to word the last.
- R4. Exactly five states and the flags `approved-stated` and `overdue`; a rejection changes no state and shows no flag. The library (a third flag `rejected-stated`) and the design were wrong.
- R5. A winning `blocked` outcome makes the item `blocked`, with the outcome's number shown (`blocked_reason`), like an unmet `waits_for`; an outcome word that is not done, dropped or blocked is kept and read as `blocked`. The outcome that counts is the non-stale one with the later date, then the higher number, whatever its word. The library (a note only) and the checker (unknown word: no effect) were wrong.
- R6. A decision on a plan binds to `plan_sha256`: the SHA-256 of every defined key of `plans-plan/1` the document holds except `plan_sha256` and `decisions`; the plan has no clock and no `generated` key. The checker's `content_hash` of a plan was wrong in name.
- R7. `criteria_id` is `default` for the shipped default (also when a criteria record is stored and `--criteria` is not given), the CRT ID otherwise, `private` for the overlay's. Both were right.
- R8. A plan's gap line is prefixed with its item (`PLN-0003: item has no owner`) except the overdue, objective and question lines; one order: what the fields lack, the stored notes, the defaulted inputs, a `waits_for` not stored, the overdue line. The library and the checker each had an order; the design gave none.
- R9. A done, dropped or superseded item is not ranked, mapped, planned or listed in the plan's gaps. The library (done items last, in the map) was wrong.
- R10. A lower ID is the lower number (PLN-9999 before PLN-10000). The design ("lexicographic") was wrong.
- R11. A done item is listed by `plans list --state done-stated` and `plans get`, never in the plan.
- R12. The same content added twice is one record (found by a digest, never stored); two files holding one ID are hard (N36). Both were right; the design said so twice, differently.
- R13. A row's `waits_for` is the entries not yet `done-stated` (empty for a ready item). The library (all entries, plus `waiting_on`) was wrong.
- R14. A plan row has exactly the keys of design 1.5; `rank`, `defaulted`, `notes`, `suggested_inputs`, `waiting_on` and the `flags` of a next step are gone. The library was wrong.
- R15. Only `goals:OBJ-NNNN` entries make an objective; an item that aligns only to an authority aligns to no objective. The library was wrong.
- R16. The alignment map holds only objectives that live items align to; an objective of a snapshot with no live item is a gap. The library was wrong.
- R17. An outcome naming an item that is not stored is stored, a gap and a note, never hard and never refused (family ruling 4: only a cycle and a decision naming a record not stored are hard). The checker was wrong to make it hard.
- R18. A snapshot is read by the family rule in both readers: a usable item has a plain ID and a 64-hex `sha256`, an ID two items share is not used, `content_sha256` is the hash of the other keys. The checker was too lenient.
- R19. Flags are sorted by name. The library was wrong.
- R20. A title that is not stated is shown as `(no title)`. The checker was wrong.
- R21. Every write is checked by the checker before it is kept (`planslib/checkhook.py`): a hard problem the write would ADD refuses it, exit 1, the reasons shown, nothing written; a problem the folder already had is not the write's. `plans check [--data DIR] [--catalogue FILE]... [--as-of D]` runs the checker (exit 0 clean, 3 only notes, 1 a problem, 2 unreadable). Every `--json` answer in the tests goes through `lint.check_answer`, every plan through `lint.check_plan` and equal to `lint.derive_plan`.
- R22. An outcome that another stored outcome replaces counts for nothing (the library's reading); the checker let it count and was wrong.

## Owner ruling, 2026-12-08: PATH is the one sibling PLANS may ask directly

No phase module calls another. The one exception: PLANS may ask PATH's route planner directly, because turning goals
into a course of action needs to know where data lives and how it is reached. The call is read-only and bounded: PATH's
command comes only from the hub's argument or the private overlay and never from a document handed in; only plain type
words are passed; no shell; a time limit and a size limit; what comes back is read as hostile data. An answer handed in
as a file is used in place of a call, which is what lets a stored case be replayed against the answer PATH gave at the
time. Any further exception needs the owner's ruling.
