# Lot TL1, a scenario becomes a task folder of the bench

**Date:** 1 January 2027, on the owner's PC (Windows 11, Python 3.12.15, Node 24.19.0). No model was loaded.
**Base:** commit `8b79eb1`. **Branch for the commit:** `feat/tl1-bench-tasks`.
**The judge:** the extension at commit `a43a71896e4f3b9aba30158413b95f4398f9d18a`.

## What ran

| Run | Result |
| --- | --- |
| `uv run pytest -m "not docker"`, before any change | 33 passed, 23 deselected |
| The same at the end, run in parts | 82 passed (77, and the 5 marked `judge`), 32 deselected (114 collected) |
| `real-check.js --tasks-dir` on each of the three exported fixtures | accepted: the given project fails, the reference passes, every faulty project misses the requirement it breaks, no regression |
| The same on a task whose reference was made wrong | refused |
| `text_hash` and `file_hash` against the extension's own functions, on one invented text with unusual spaces and letters | equal |
| The two stacks' real shell commands, in Git Bash, Node 22.24.0 and Python 3.12 | given project fails, reference passes twice, the hidden tests and the lint file are out of the project; a Python test that never ends is stopped |

**Not run:** the 32 tests marked `docker`, 9 of them new (`tests/test_bench_sandbox.py`). Docker was stopped on the PC and
the Mac refused the SSH key. So ruff, mypy, bandit and eslint have not yet been run on the two new stacks, and the
images themselves were not used. Run the whole suite on the Mac before TL3's pilot.

**The extension was not built again.** Another tab was working in its clone, and `npm ci` would have removed
`node_modules` under it. Its sources were compiled into a temporary folder instead: the result was identical to its
`out/test/bench`, which the tests then used. Nothing was written in the clone.

## What was added

- **Stacks** `bench-python` and `bench-node`. The hidden tests are drafted under `hidden/`, moved out of the project, and
  run with the bench's own command lines. A campaign gets these stacks only by naming them, so that the plans of the
  earlier campaigns do not change.
- **The report read for Node is TAP**, not JUnit: it is the one the bench reads, and Node 22 and 24 write it alike. The
  bench's two readers were written again in `sandbox.py`. What they cannot read counts as a failed test, hence three
  rules: no docstring in a `unittest` method, no `#` or `\` in a Node title, no `describe`.
- **Schema 2:** `request` and `requirements`, optional. A repair can change them; the other stacks' models never see them.
- **`contract.py`**, the check `bench_contract`; **`exams.py`**, the guard; **`benchtasks.py`**, `codeforge bench-tasks`.
- `export.messages()` refuses the two stacks. `dataset` leaves their scenarios out, or refuses when they are asked for.

## Choices to know

- **"No test file inside the project"** was read as "no *hidden* test file": a project may hold tests of its own, as
  `stable` needs.
- **`stable`** holds the given test files that pass, unchanged, on the given project and on the reference. The finished
  project's own tests must all pass.
- **`<version>`** is a word kept in `index.json` with each task it first wrote. Numbers and names are shared by all
  versions of a folder.
- **A refused scenario is not written** and gets no number; the others are. Every fault is listed and the command ends
  with a non-zero code.
- **`held_out`** is true for the registry's `validation` and `test` splits; a quarantined scenario is refused. TL2 sets
  the real share (one in six).
- **The subject guard reads words.** It can refuse an innocent task (a file named `reports.js`) and cannot see a
  paraphrase: the sample of 12 tasks the owner reads in TL4 is still needed.
- **40 000 characters** for the project and the reference together is the lot's first value, not a measured one.
- **TypeScript is left out** of round A: no fixture was made to prove it.

## For TL2

- The mutation gate needs three usable mutants. A rename, or a task of a few lines, may have fewer: it then stays
  `unverified` and is not exported. Families 3, 5 and 6 need an answer to this.
- A reference cannot delete a file: a draft has no field for it, and `right.remove` is always empty.
- The reference must change a code file (`.py`, or `.js`, `.cjs`, `.mjs`): a task on `package.json` or the README alone is
  refused.
- Refactoring, optimisation and the "agentic" skill are not offered to the two stacks: the first two start from a project
  that already works, the third writes the trajectory that is not the panel's.
- The prompts are unchanged but for the stacks' rules and one sentence of the repair.

## Put outside the repository, and removed

In the temporary folder: the extension's compiled copy, Node 22, the check scripts and the projects they wrote. What
stays is npm's own download cache and pytest's own temporary folders.
