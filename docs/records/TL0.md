# Lot TL0, the ground

**Date:** 1 January 2027, on the owner's PC (Windows 11, Python 3.12.15, pytest 9.2.0, uv 0.13.5). No model was loaded.
**Base:** commit `9610591`. **Branch for the commit:** `feat/tl0-ground`.

## What ran

| Run | Result |
| --- | --- |
| `uv run pytest -m "not docker"`, before any change | 29 passed, 23 deselected (52 collected) |
| The same, at the end | 33 passed, 23 deselected (56 collected) |
| One byte added to each copy in turn, then put back | the test of that copy fails, the three others pass |
| The copies committed and checked out again in a throwaway repository with `core.autocrlf=true` | the three hashes unchanged |

**Time:** the work on files and tests ran from 20:40 to 20:43.

## What was added

- `AGENTS.md`: the binding rules in short form and the identifiers of the repository.
- `docs/formats/`: the three files of the extension at its commit `a43a718`, with `SOURCE.md`.
- `tests/test_formats.py`: four tests; a copy that no longer has its recorded hash fails.
- `docs/records/`: this record.

**One file the lot did not name:** `docs/formats/.gitattributes`. Git on the PC converts line ends at checkout
(`core.autocrlf=true`), which would change the bytes of the copies and make the test fail on a fresh clone. It applies
to that folder only.

## What was seen, and left as it is

- `exams.json` holds more than hashes: the exam tasks' names and their files' paths. It holds no text of an exam. The
  lot asks for the whole file, and the same file is already public in the extension's repository.
- The first line of `src/codeforge/cli.py` names a command `revalidate` that does not exist.

## Left undone

- The 23 tests that need the sandbox were not run: they run on the Mac.
- No existing file was changed. Nothing was left outside the repository, except uv's own package cache.
