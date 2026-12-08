# PLANS: the tests

Run them all (about a minute):

    python3 -m unittest discover -t . -s tests

One file: `python3 -m unittest tests.test_fuzz`. Nothing is left in a temporary folder (`tests/test_tmp_hygiene.py` holds that, and
every test makes its folders through `tests/support.py`, which removes each by its exact path).

## How the suite is organised

| Files | What they hold |
|---|---|
| `test_rank` | the ranking arithmetic, written before the code: the sum, its printed form, the defaults, suggested inputs, the order, ties, blocking |
| `test_text`, `test_canon`, `test_danger` | the one-line reading, the hash, the danger screen and the pinned vocabulary |
| `test_state` | the store and the derived states, flags, standing of outcomes and decisions, cycles read without a crash |
| `test_intake`, `test_decide` | each write command: every row of the design's tables, hostile input, the reference check, refusals, a decision on an item and on a plan hash |
| `test_plan`, `test_cli_read`, `test_contract`, `test_mcp` | the plan, the read commands, the family's shared contract test (copied unchanged but for its two path lines), the MCP server |
| `test_context` | the private overlay |
| `test_rulings` | one test for each family ruling that holds here and for the invariants that can be held from outside (no clock, no network or process import, write once, the hook called once per write) |
| `test_examples`, `make_examples.py` | the shipped example folder is made by running the library; a test makes it again and compares the bytes; every state, flag and gap is in it |
| `test_scenarios` | the nine scenarios of `planslib/data/scenarios/` |
| `test_fuzz`, `randomplans.py` | the seeded fuzz |
| `test_bounds` | the caps (100 files, 50 links, 1000 characters, 20 gap notes, 20,000 snapshot items, the MCP text) in time and size, with 3 times slack |
| `test_docs` | every README command runs and says the exit it says; the README's first screen says what the library is and is not; no private data anywhere in the repository |

## The fuzz

`tests/test_fuzz.py` makes hostile and merely odd input from a seed (TOML and JSON files of items, criteria and outcomes with missing
and mistyped fields, unknown words, planted instructions, hidden characters, over-cap texts, cycles, snapshots, and the arguments of
the commands) and drives it through `add`, `approve` and `reject` and reads it back with `plan`, `get`, `list` and `gaps`. For every
seed: no traceback and no internal fault; every exit is 0, 2 or 3, and 1 only for a cycle, with its reasons; the same seed stored in
another folder stores the same bytes and prints the same answers; the same items added in the opposite order give the same ranked
list of scores and due dates; and every printed score and arithmetic equals a recomputation made in the test from the stored
records and the weights the plan prints, with no help of the library.

    PLANS_FUZZ=N        how many seeds (default 75, about 15 seconds)
    PLANS_FUZZ_START=K  the first seed

A run of more than 100 seconds goes in chunks (`PLANS_FUZZ=250 PLANS_FUZZ_START=0`, then `250`, and so on); each chunk prints the
shares of its exit codes on standard error. The build ran 1,500 seeds in six chunks of 250: about 34% exit 0, 1.5% exit 1 (only
cycles refused at add), 20% exit 2 (bad arguments and unreadable files, which the generator makes on purpose) and 44% exit 3
(served with a note: a damaged folder, a left-out file, a cycle read, a cut).

## The checker

The independent checker is written by another author, from the design alone, in another working copy. This repository holds only
the hook `planslib/checkhook.py: check_before_write(folder_view) -> list[str]`, which returns nothing for now, and a test that holds
how it is called: once per real write, with the folder as it would be after the write (a dict from each file's place inside the
data folder to its text); a non-empty answer refuses the write (exit 1, the reasons shown, nothing written); a dry run does not call
it. The scenarios are therefore judged by their own expectations; the deliberate breaks wait for the checker.
