# PLANS

PLANS (Prioritize, Link, Align, Next Steps) keeps records of planned work, ranks them with arithmetic over numbers a person gave, and prints a plan. Apache-2.0. Python 3.11 or later, standard library only. Package `planslib`, command `plans` (`python3 -m planslib` from a copy of this folder), token `plans`.

**PLANS runs no work and produces no tasking.** A rank is arithmetic over numbers a person gave, not a judgement. Stated outcomes (`done-stated`, `dropped-stated`) and approvals (`approved-stated`) are claims written in a file by someone who typed a name; they are not authenticated and nothing is done because of them. This library is expected to change: it is small on purpose, and the ranking, the collection plan, the alignment and the gaps are the parts most likely to be reshaped.

## Status

Version 0.2.3, **usable for exercises only. It has not been reviewed by a person.** Built: the four records, `add` from TOML or JSON files read as hostile input, `approve` and `reject` on one item or one printed plan, state derived on every read, the ranking, the plan (`plans-plan/1`), the gaps in their exact wording, reference checks against catalogue snapshots, the private overlay, the read-only MCP server (600 calls a minute at most), an independent checker (`plans check`), and the `phase` verb (third in the owner's loop: GOALS's document in, a course of action out). Not built: a `decide` command (`approve` and `reject` stand in), authenticated decisions (the host's work), consuming an outcome to move an item to `tested`, a model proposing rankings, dependency graphs beyond `waits_for`, multi-owner scheduling, a web interface. Real plans live in your own data folder, never in this repository.

## Try it

Without `--data` the invented examples in the package are read, and a writing command is a dry run.

```sh
plans list
plans gaps --as-of 2026-06-01
plans plan --as-of 2026-06-01
plans get PLN-9999   # exit 2: an unknown ID, with the nearest valid IDs
plans check --as-of 2026-06-01   # exit 3: the examples hold one deliberate gap (0 is clean, 1 a problem, 2 unreadable)
plans phase   # nothing handed in: exit 0, and the document says what it needs
```

`list` prints one line for each item (`PLN-0001  item  planned  drafted  ...`); `plan` prints the ranked plan with a `plan_sha256`. Exit codes: 0 done; 3 served but incomplete; 1 refused; 2 input not known or unreadable. A gap is never an error.

## Commands

| Command | What it does |
|---|---|
| `plans describe` | what a program reads first |
| `plans list`, `plans get` | read records, with `--as-of D` to check due dates |
| `plans gaps` | every gap, in the design's words |
| `plans plan` | the ranked plan, collection plan, alignment map and next steps |
| `plans phase` | the loop verb: goals in, one Markdown document out (also `plans outcome new`, `plans issue new`) |
| `plans catalogue` | the records as a `library-catalogue/1` |
| `plans template` | a blank record to fill in |
| `plans add` | store an item, criteria or outcome from a file (a dry run without `--data`) |
| `plans approve`, `plans reject` | a stated decision bound to one item or one printed plan |
| `plans check` | the independent checker over a data folder |
| `plans scenarios` | the worked scenarios |
| `python3 -m planslib.mcp` | a read-only MCP server |

Every command takes `--json`, `--data DIR` and `--context DIR`.

## What it does not do

No network contact, no credentials, no change to any system. It never edits a stored record: a change is a new record. The one exception to "runs nothing": only when the hub names the command (`--ask path=COMMAND`, or `plans/ask.toml` of the private overlay), `phase` runs PATH's read-only planner once for each question PATH is asked (`planslib/ask.py`; no other module starts a process, and the MCP tool never does).

## Where it sits in the family

It is the third phase of the loop that HUB runs, after Strat2Task and GOALS. It matches a goal's `concerns` to catalogue snapshots of the other libraries and says which module to hand each step to. See [HUB's family page](https://github.com/homelab-next/HUB/blob/main/docs/family.md).

## Read more

- `docs/usage.md`: every command, the phase verb in full, the records, the ranking, the plan, reading input
- `docs/design.md`, `docs/decisions.md`: the design and the owner's decisions, which win
- `docs/contract.md`, `docs/contract-17.md`: the family's contracts (copied unchanged)
- `docs/phase-spec.md`, `docs/phase-document.md`: what `phase` does and what a reader of a plan can rely on
- `docs/notes.md`: design points settled while building
- `docs/context.md`: the private overlay; `docs/testing.md`: the tests

Tests: `python3 -m unittest discover -t . -s tests`

Before a push: `tools/check` (leak scan, copies, the suite); `tools/install-prepush-hook.sh` runs it on every push.
