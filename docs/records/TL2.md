# Lot TL2, the six families, missions and single tasks

**Date:** 1 January 2027, on the owner's PC (Windows 11, Python 3.12, Node 24.19.0). No model was loaded: every draft in
the tests is a fixture written by hand, and the provider is scripted.
**Base:** commit `b402e1c`. **Branch for the commit:** `feat/tl2-families`.
**The judge:** the compiled bench found in the extension's clone (`out/`, written at 21:30, then again at 21:53 by another tab: ten
`judge` tests failed and five were skipped while it was being written, and all passed once it was). The clone was at
`86b7828f87bf3a250a8219f78b6b4189cf482704` with another tab's uncommitted work, so the exact source of that build is not
known. The three copied formats still have their recorded hashes there. Nothing was written in the clone.

## What ran

| Run | Result |
| --- | --- |
| `uv run pytest -m "not docker"`, before any change | 82 passed, 32 deselected |
| The same at the end, run in parts | 156 passed (74 new, 16 of them marked `judge`), 38 deselected (194 collected) |
| `real-check.js --tasks-dir` on one exported fixture of each family | the six accepted |
| The schemas and the prompts of the other stacks, before and after (60 blueprints) | identical |

**Not run:** the 38 tests marked `docker`, 6 of them new (`tests/test_family_sandbox.py`). Docker was stopped on the PC. So
ruff, mypy, bandit, eslint and the images have still never met the two bench stacks (TL1 said it too), nor `npm test`
inside the Node image. **Run the whole suite on the Mac before TL3's pilot.**

**Not known:** what a model does with these prompts. No yield is claimed; the pilot measures it.

## The shares of round A, written before anything is drafted

| Family | Missions: training | held out | Single: training | held out | Total |
| --- | --- | --- | --- | --- | --- |
| `web-api` | 13 | 3 | 3 | 1 | 20 |
| `bug-test-first` | 5 | 1 | 12 | 2 | 20 |
| `rename` | 6 | 2 | 10 | 2 | 20 |
| `changed-file` | 5 | 1 | 12 | 2 | 20 |
| `test-command` | 7 | 1 | 10 | 2 | 20 |
| `stop-when-done` | 0 | 0 | 17 | 3 | 20 |
| **All** | **36** | **8** | **64** | **12** | **120** |

44 missions, 20 tasks held out. A mission has 4 to 6 requirements; a single task has 1 or 2, the guard included, because the
bench reads three as a mission. 20 held out does not divide by six: two families have 4, four have 3.

**A round** (`round: a` in a campaign) drafts in waves only what the shares still miss, three times the planned drafts at most
(360). A cell never gets more than its share, a cell that is not filled is named at the end and never completed with
copies, and the same command resumes. With a round, `--count` is the most drafts of one run, for a sitting.

## Family 4, the file that changed: it can be expressed, and it was proved

The request asks for three things in order: a first change by hand in a file, the project's own command, which rewrites that
file, then a second change that only what the command wrote makes possible (the entry that got number 2).

The proof used the bench's own pieces, without a model: `real-check.js --write` wrote the project, the played user's
`acceptedCommand` accepted the command, `--score` scored the result. An agent that edits from its first reading looks for a
text that is no longer in the file, and the task is missed; one that reads the file again passes. Both are tests.

Its reference is not written by the drafter but **played** by the factory: first edits, command, last edits, with the
panel's rule (the old text is there, once). A draft is refused when a last edit could be made from the first reading.
**Its limit:** an agent can still write by hand what the command would have written. The hidden tests see files, not
commands: the trace filter of lot 04 must look at it.

## What each family must prove, by running it

| Family | Beside the bench's contract |
| --- | --- |
| `web-api` | an HTTP API in the project, HTTP requests in the hidden tests, tests of its own that pass |
| `bug-test-first` | the added test fails on the code as given; a fix without that test is noticed |
| `rename` | the old name in two code files and a document, nowhere in the reference; a README left behind is noticed |
| `changed-file` | the played reference above; stopping before or just after the command is noticed |
| `test-command` | the command fails on the given project and says why, passes on the reference, is not in the request |
| `stop-when-done` | a project of 8 000 characters at most (a first value, not measured), two changed files at most |

## TL1's points, answered

- **Three usable mutants:** a work half done now counts as a faulty solution (a file, or one place of a file, left as
  given). The threshold is unchanged. The fixtures of the six families pass it.
- **A reference can remove a file:** `removed_files`, exported as `right.remove`.
- The reference must still change a code file.

## Choices to know

- **The bench's played user rejects `make` and `npm run`** (read in the extension's `acceptedCommand`; its format document does not
  say it). A Makefile may name the command, but the command itself is `npm test`, `node <file>` or `python <file>`.
- **On macOS a run writes in the task's folder only**, so a hidden test that uses the system's temporary folder is refused.
- **The subjects:** 60 for training, 12 held out, in `families.py`, for every round. Five more were left out as too near
  an exam: appointments, event tickets, subscription billing, restaurant orders, car rental.
- **The four colliding domains stay in `DOMAINS`**, where the lot says "removed": two existing tests hold them there for the other
  stacks. No bench stack ever gets them.
- **The held-out side is the registry's `validation`** split, since lot 04 tunes its settings on it.
- **The reviewer sees what the agent sees:** the request, the labels, the project as given. If that is not enough to write
  tests, the request is not precise enough, and the repair is told so.
- **The drafter is told the names of the exam subjects**, to stay away from them: general words, no text of an exam.

## For TL3

- `configs/coder-round-a.yaml` needs `round: a` and `stacks: [bench-python, bench-node]`. The pilot needs one more entry in
  `ROUNDS` (two drafts a family, `waves=1`).
- Look first at how often `bench_contract` and `independent_tests` fail, family by family. `changed-file` and `bug-test-first`
  ask the most of the drafter.
- Two web APIs share much server code. If the pilot shows `quarantine` or `duplicate` there, read the similarity before
  changing a threshold.
- **Round B** has no shares yet. The registry already refuses its copies of round A, whatever the campaign.

## Put outside the repository, and removed

In the temporary folder: a few small editing and checking scripts and a copy of the former sources. What stays is pytest's own
temporary folders.
