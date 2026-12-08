# PLANS: the tests

Run them all (about a minute):

    python3 -m unittest discover -t . -s tests

One file: `python3 -m unittest tests.test_fuzz`. Nothing is left in a temporary folder (`tests/test_tmp_hygiene.py` holds that, and
every test makes its folders through the one helper, `tests.support.tmp`, which removes each by its exact path; `test_tmp_hygiene` reads every test file as code and refuses any other temporary-folder maker).

## How the suite is organised

| Files | What they hold |
|---|---|
| `test_rank` | the ranking arithmetic, written before the code: the sum, its printed form, the defaults, suggested inputs, the order, ties, blocking |
| `test_text`, `test_canon`, `test_danger` | the one-line reading, the hash, the danger screen and the pinned vocabulary |
| `test_state` | the store and the derived states, flags, standing of outcomes and decisions, cycles read without a crash |
| `test_intake`, `test_decide` | each write command: every row of the design's tables, hostile input, the reference check, refusals, a decision on an item and on a plan hash |
| `test_plan`, `test_cli_read`, `test_contract`, `test_mcp` | the plan, the read commands, the family's shared contract test (copied unchanged but for its two path lines), the MCP server |
| `test_context` | the private overlay |
| `test_rulings` | one test for each family ruling that holds here and for the invariants that can be held from outside (no clock, no network or process import, write once, the hook called once per write), and one for each ruling of the reconciliation (R1 to R22) |
| `test_lint`, `test_lint_plan`, `test_lint_leaf_mutation`, `test_lint_independent`, `lintdata.py` | the checker, written by another author from the design alone and then changed by the rulings: it imports the standard library only |
| `test_checker_breaks` | every deliberate break of `planslib/breaks.py` refused on the examples, a blind checker caught, a write that would add a hard problem refused |
| `test_examples`, `make_examples.py` | the shipped example folder is made by running the library; a test makes it again and compares the bytes; every state, flag and gap is in it |
| `test_scenarios` | the nine scenarios of `planslib/data/scenarios/`, each judged by the checker and broken at least ten ways |
| `test_fuzz`, `randomplans.py` | the seeded fuzz |
| `test_bounds` | the caps (100 files, 50 links, 1000 characters, 20 gap notes, 20,000 snapshot items, the MCP text) in time and size, with 3 times slack |
| `test_spine`, `test_ask`, `test_phase_spec`, `test_phase_path`, `test_phase_cli`, `test_phase_hub`, `test_phase_fuzz`, `phasekit.py`, `make_phase_examples.py` | the phase verb: the vendored spine held equal to HUB's, the one module that starts a process (PATH's planner: plain type tokens, no shell, limits, an AST test that nothing else imports `subprocess`), the spec section by section, PATH answered and asked, the command and the read-only MCP tool, the shipped examples made again and compared byte for byte, HUB's independent checker (alone, with the inputs, with the registry) and conformance kit where HUB is beside, and a seeded fuzz (`PLANS_FUZZ`, `PLANS_FUZZ_START`) |
| `test_docs` | every README command runs and says the exit it says; the README's first screen says what the library is and is not; no private data anywhere in the repository |

## The fuzz

`tests/test_fuzz.py` makes hostile and merely odd input from a seed (TOML and JSON files of items, criteria and outcomes with missing
and mistyped fields, unknown words, planted instructions, hidden characters, over-cap texts, cycles, snapshots, and the arguments of
the commands) and drives it through `add`, `approve` and `reject` and reads it back with `plan`, `get`, `list` and `gaps`. For every
seed: no traceback and no internal fault; every exit is 0, 2 or 3, and 1 only for a cycle, with its reasons; the same seed stored in
another folder stores the same bytes and prints the same answers; the same items added in the opposite order give the same ranked
list of scores and due dates; and every answer goes through `lint.check_answer` and every plan through `lint.check_plan` and equals `lint.derive_plan` (the
checker is the oracle); every printed score and arithmetic also equals a recomputation made in the test from the stored records and
the weights the plan prints.

    PLANS_FUZZ=N        how many seeds (default 75, about 15 seconds)
    PLANS_FUZZ_START=K  the first seed

A run of more than 100 seconds goes in chunks (`PLANS_FUZZ=300 PLANS_FUZZ_START=0`, then `300`, and so on) or in one harness
background command; each chunk prints the shares of its exit codes on standard error. Exit 2 is bad input on purpose (the
generator makes unreadable files, bad dates, unknown IDs and criteria and unreadable arguments); none is honest input turned away
(see the report of the last run in the commit that records it).

## The checker

The independent checker is `planslib/lint.py`, written by another author from the design alone, then changed by the rulings of the
reconciliation (docs/decisions.md). It is run by `plans check`, by the hook `planslib/checkhook.py` before every real write (the
folder as it would be after the write is given to `lint.check_folder(view=...)`; a hard problem the write would ADD refuses it, exit 1,
nothing written) and by every test. `python3 -m planslib.lint --data planslib/data/examples` reports 0 problems and one note, on
purpose: a `waits_for` to an item that is not stored.
