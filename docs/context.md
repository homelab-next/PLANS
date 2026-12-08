# PLANS: the private overlay

PLANS reads one private folder besides the data folder: `--context DIR`, else the folder the environment variable
`FAMILY_PRIVATE_DIR` names (the argument wins). Only its `plans/` subfolder is read, and only three things in it:

| File | What it holds | Effect |
|---|---|---|
| `plans/catalogues/<token>.json` | one library's `catalogue --json` output (`library-catalogue/1`), named by the library's token (`goals.json`, `asq.json`) | a snapshot to check references and staleness against, and to find the objectives and questions with no item, for a library the command line gave none for. A snapshot given with `--catalogue` for the same library wins, usable or not. |
| `plans/roles.toml` | `[roles]` and then `"Role" = ["Name", ...]`: which PERSON holds which role | when the file is there, `--by` of `approve` and `reject` must be a holder of a role the file lists; any other name is refused (exit 1) and nothing is written |
| `plans/criteria.toml` | the keys of a criteria record: `w_impact`, `w_urgency`, `w_effort`, `default_impact`, `default_urgency`, `default_effort` | used only when `plan --criteria private` asks for it; a plan printed with it says `criteria_id` `private` and is a private answer |

Who holds a role is private and never in public data: an item names the role only (`owner`, `collector`).

## What the overlay cannot do

- It adds caution only. A list of holders only refuses names; a name on it is still `approved-stated`, a claim written in a file,
  never an authenticated decision. Nothing in it sets a state, a trust word or a gate.
- It never changes a ranking unless a person asks for `--criteria private`; the default criteria stay the shipped ones.
- It cannot make anything approved or done: an overlay file that holds `state = "approved"` or any other key changes nothing (those
  keys are never read).
- It cannot make a stale reference fresh: a snapshot is more to compare with, and the command line's snapshot wins.
- It is never in a public output: an answer that read it says `private: true`. `describe` reads no folder at all and is the same
  wherever it is asked. No holder's name is ever printed in an answer.

## Hostile files

The overlay is read as hostile data, like every input:

- the `plans/` folder, the `catalogues/` folder and every file in them are read only when they are real (a link is never followed);
- `<token>.json` names must be a plain token (`[a-z][a-z0-9]{1,15}`); anything else is left out with a note, and a snapshot of another
  library than its name says is not used; at most 100 files are read (a cut is counted);
- a snapshot is read as `--catalogue` snapshots are (schema first, its hash must recompute, a size cap, at most 20,000 item IDs);
- `roles.toml` is read to 64 KiB, as TOML; at most 200 roles and 200 names to a role are read (a cut is counted); each name is one
  printable line of at most 200 characters; a file that is not TOML, or holds no `[roles]` table of lists of texts, names no one
  until it is fixed or removed (the cautious reading of a file that is there but unreadable);
- `criteria.toml` is read as TOML; a value that is not a whole number in its range is a note and the shipped default is used for it;
- every note names a file by its place inside `plans/` (screened if the name is odd) and never a path of the machine; a private
  folder that cannot be read, or that has no `plans/` folder, is a note and exit 3, and its path is not shown.

The MCP server reads the overlay from its own environment (`FAMILY_PRIVATE_DIR`) for snapshots only; no tool takes a folder, a path
or a person's name.
