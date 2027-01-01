# Training-Lab for the code range: the factory of the training tasks

**Written on 1 January 2027** by the extension's tab (`AssistantCabinetCoder`), on the owner's request of the same day:
make this repository serve the training of our small code models, first `coder-compact` (8 GB).

**Five lots, TL0 to TL4.** Each is launched by the owner in a **new chat tab** opened on this repository, with the
sentence "Run lot TL<n> from `docs/SESSION/SESSION-coder-tasks.md`". One tab never runs two lots. TL0, TL1 and TL2
are code on the PC and load no model. TL3 and TL4 use the Mac Studio, with the owner's leave each time.

## 1. Where this repository stands in the series

The training of our models already has its plan and its accepted lot. Read them first, read-only:

- `AssistantCabinetDesktop/docs/SESSION-LEARNING/00-PLAN.md` (sections 0, 5, 9, 12, 18): the series "Learning".
- `AssistantCabinetDesktop/docs/SESSION-LEARNING/04-TRAINING-trial-code-8gb.md`: **lot 04, the 8 GB trial of
  `coder-compact`**, accepted whole by the owner on 30 December 2026 (C-2155). It holds the goal, the rule written
  before the first run, the teachers, the filter, the training, the conversion and the exam.
- `AssistantCabinetCoder/docs/BENCH-TASK-FORMAT.md` and `docs/BENCH-TRACE-FORMAT.md` (format version 1), and
  `AssistantCabinetCoder/docs/handoffs/DESKTOP.md` section 23 (what the extension measured since lot 04 was written).

The chain is: **tasks → teacher runs through the extension's bench, traced → filter by the hidden tests → dataset →
LoRA → conversion → trial alias → exam.** Everything from "teacher runs" on belongs to the workshop
(`AssistantCabinetTraining`) and to lot 04. **This repository's place is the first link: it drafts the training tasks
and proves each one**, which is lot 04's step 1, point 5 ("a strong model may draft a task; nothing enters the set
before `real-check` accepts it"). Round A needs 120 accepted tasks, round B up to 300: written by hand they would
take weeks; a factory that executes what it writes is the right tool.

**Nothing in this file changes lot 04's rule, teachers or steps.** Where this file and lot 04 differ, lot 04 wins and
the tab says so.

## 2. Rules for every lot (binding)

1. **Language.** Every new file is English (code, comments, tests, documents, commit subjects). The existing
   `README.md` keeps its language. The tab talks to the owner in French, in plain words.
2. **Git is the owner's.** Never commit, stage, push, merge or tag. At the end of a lot: the branch name
   (`feat/<lot>`, created from `main`), one-line Conventional Commit subjects and the full copy-paste commands, written
   after reading `git status` and `git log`. No AI attribution anywhere git-facing.
3. **This repository is public.** Never a key, a licence, an address of the owner's machines, anything of a user, or
   the text of an exam task. `data/` stays out of git; the exported tasks are written outside git too (they live in
   the private workshop).
4. **The exams are never used.** The 13 exam tasks of the extension's bench (38 to 45, 50 to 54) and its eleven panel
   questions: no copy, no paraphrase, no project of the same subject, no file or function name of theirs. Only their
   hashes (`exams.json`) enter this repository.
5. **No cloud model, no rented machine.** The drafts, the independent tests and every judgement come from local models
   and from executed tests. The chat's own model writes the factory's code and prompts; it never writes the content of
   a task that enters the set. Why: the series' principles (local, packageable as the Box), and the terms of the
   cloud vendors on training other models from their output.
6. **The Mac Studio does one heavy thing at a time (C-2130).** Before anything that loads a model: ask the owner, say
   how long the machine is held and what it serves; end with "finished, the engine is empty". Stop only what the tab
   started. Never touch the installed gateway of the Mac AI server.
7. **Another machine.** Whatever the owner must do on the Mac goes in one file the tab deposits there; the thread gives
   its path only. What the tab can read by SSH, it reads.
8. **Tests.** `uv run pytest -m "not docker"` on the PC, the whole suite with the sandbox on the Mac. An existing test
   is never edited to make it pass: stop and tell the owner. No new dependency without asking her.
9. **Never claim what was not shown.** A figure is a run's; a guess is called a guess.
10. **Clean up.** At the end of a lot, list what was put outside the repository, remove it and say so.

## 3. What was read in this repository on 1 January 2027 (commit `9610591`)

What it does well: a draft is executed in a sandbox, its tests must pass twice on the solution and fail on the
starter code, 60 % of injected bugs must be caught, another model writes tests from the specification alone, twins
never sit on both sides of a split. That is the right spirit: no model judges a model.

What keeps it from feeding lot 04 today:

1. **Its tests cannot be run by the bench.** The bench runs hidden tests with Python's `unittest` or with
   `node --test`, and downloads nothing. The factory writes pytest and vitest tests.
2. **A requirement is a sentence, not a set of tests.** The bench scores each requirement by the hidden tests it names
   (`requirements[].tests`), with guards and `attempted` files. `Draft.functional_requirements` is a list of strings.
3. **There is no request in the user's voice.** The bench sends `request` word for word as the panel's first message;
   a request of three requirements or more becomes a mission. `export.instruction()` builds a specification sheet.
4. **Four of its 28 domains are exam subjects:** "warehouse inventory", "invoice reconciliation", "library lending",
   "hotel booking" (exam projects: warehouse, invoicing, library, bookings; the others are tip-page, textkit, reports,
   notes, sales-report, notes-api, team-api, durations, newsletter-form).
5. **Its agent trajectories are not the panel's.** `engine.trajectory()` writes fixed thoughts and the tools
   `list_files`, `read_file`, `write_file`, `run_tests`. The panel has no `write_file` (it has `propose_edit` with the
   old and the new text) and `coder-compact` already invents tools that do not exist (19 calls in its control). **No
   record of `export.messages()` ever enters a code-range dataset:** the examples are the bench's traces of a teacher.
6. **The generator is not our strongest model, and there is one provider.** `configs/pilot.yaml` names
   `qwen3-coder-next` and `gpt-oss:20b`.
7. **PHP, SQL, shell and Angular** cannot be run by the bench. They stay as they are, for another use; the code range
   uses two new stacks.
8. **`train.py`** prepares a LoRA with settings never tried on tool traces. Lot 04's step 4 owns the training, with
   what trial 1 learnt (the engine's template, the conversion tensor by tensor): `train-prepare` is not used for the
   code range.

## Lot TL0: the ground (PC, no model, about half a day)

Branch `feat/tl0-ground`.

1. `uv sync`, then `uv run pytest -m "not docker"`: record the count before any change.
2. `AGENTS.md` at the root: section 2 above, in short form, and the identifiers of this repository (package
   `codeforge`, the commands, where the state lives).
3. `docs/formats/`: the extension's `BENCH-TASK-FORMAT.md`, `BENCH-TRACE-FORMAT.md` and `test/bench/exams.json`, copied
   whole from the sibling clone `../AssistantCabinetCoder`, with `docs/formats/SOURCE.md` (the commit they come from,
   the SHA-256 of each). A test fails when a copy no longer has its recorded hash. These three files are the only
   things of the extension this repository reads.
4. `docs/records/`: one record a lot (what ran, the figures, the time, what was left undone).
5. Nothing else changes. End of lot as rule 2 says.

## Lot TL1: a scenario becomes a task folder of the bench (PC, no model, two to three days)

Branch `feat/tl1-bench-tasks`. Read `validate.py`, `sandbox.py`, `stacks.py`, `schema.py`, `export.py`, `mutate.py`
and the tests before writing. The design is the tab's; the constraints are these.

1. **Two stacks the bench can run.**
   - `bench-python`: standard library only; tests are `unittest.TestCase` classes, no import of pytest, method names
     unique across the files. The sandbox may keep pytest as its runner (pytest collects `unittest` classes); a check
     refuses a test file that needs pytest.
   - `bench-node`: no package; tests use `node:test` and `node:assert`, and load the project's code from the working
     folder as the format's document shows (a `.cjs` file for a CommonJS project, `.mjs` for an ES-module one). Check
     in the image which report `node --test` can write for the validator before choosing.
   - TypeScript is left out of round A unless one fixture proves the bench runs it as exported.
2. **What a draft must now hold**, as optional fields so that stored scenarios still load (`SCHEMA_VERSION` 2):
   `request` (the user's words: sentences, each requirement asked by it, never a list of ids) and `requirements`
   (`label`, the names of the tests that check it, `guard`).
3. **A new check, `bench_contract`**, for the two stacks. It holds what `real-check.js` will refuse, so that a fault
   is repaired by the drafter and not found at the end:
   - 1 to 30 requirements, a label of at most 300 characters, a request of at most 20 000; not every requirement a
     guard;
   - every test named by a requirement exists and passed on the solution; every test is named by a requirement;
   - on the project as given, each requirement that is not a guard has a failing test, and each guard passes;
   - no test file inside the project; every file UTF-8 text, 512 KiB at most, 400 files at most, paths of the format's
     alphabet;
   - **small:** the project and the reference together at most 40 000 characters to start with (the agent must read,
     write and run inside a window of 32 768 tokens); record the value and change it only from a measured run.
4. **The export:** `codeforge bench-tasks <version> --out <folder>`. One folder a task (`task.json`, `project/`,
   `hidden/`, `right/`, `wrong/<label>/` when a mutant breaks exactly one requirement), `attempted` from the files the
   reference changes, `stable` when the project has tests of its own. Numbers from 1000, names of at most 40
   characters, both given once and kept in `index.json` (scenario, number, name, family, kind, held out or not,
   drafter, reviewer) so that a second export never renumbers. `<folder>` is outside git.
5. **The exam guard** (`exams.py`): the two hashes exactly as the format's document defines them; a request or a label
   with an exam's hash, a project file of 400 characters or more with an exam file's hash, or a subject of the
   deny-list (rule 4, finding 4) is refused, at the blueprint and again at the export, every fault listed. Its tests
   use invented texts.
6. **The proof, without a model:** one fixture scenario for each stack, written by hand in `tests/` on a subject far
   from the exams, exported, then checked by the extension's own judge from the sibling clone:

   ```sh
   cd ../AssistantCabinetCoder && npm ci && npm run build
   node out/test/bench/real-check.js --tasks-dir <folder>
   ```

   (it writes only the extension's ignored `out/` and `node_modules/`; nothing tracked there changes). The test that
   does this is marked and skipped when the clone is absent. Record the extension's commit.
7. `export.messages()` refuses the two new stacks, with a sentence that says where the examples come from (finding 5).

## Lot TL2: the six families, missions and single tasks (PC, no model, two days)

Branch `feat/tl2-families`.

1. **The six families** (the extension's D-145 point 2; lot 04, step 1), each with what the project holds as given,
   what the request asks, what the hidden tests check and what the reference does:
   1. a small web API with several requirements and its tests (standard library, storage in memory);
   2. a bug fixed with its failing test written first (the project has tests of its own: `stable`);
   3. a rename across files and documents (the new name everywhere, the old one gone from the code and the README,
      the behaviour kept as a guard);
   4. editing a file that changed since it was read. **Design one task and prove it first** (for example a project
      whose own command, which the request asks to run, rewrites a file already read). If a folder of plain files
      cannot express it, the record says so and its share goes to the others: it is never faked;
   5. finding and running the project's own test command (a command that must be looked for: a script of
      `package.json`, a `Makefile`, the README);
   6. stopping when done and saying plainly what was checked (small tasks; their worth is in the trace).
2. **Two kinds, as the exam:** missions of four to six requirements, and single tasks. Missions are at least a third.
3. **The shares are written before anything is drafted:** round A is 120 accepted tasks, 20 a family, 40 missions or
   more, one task in six of each family held out (20). Lot 04's warning stands: a family must not be over-taught, so
   no family is ever completed with near copies.
4. **Subjects:** the four colliding domains are removed, the deny-list of TL1 applies, new subjects far from the
   exams are added; the same subject never sits on both sides of the held-out line.
5. **The prompts** (drafting, repair, independent tests) are written per family in the bench's terms: the request in
   a user's voice, the names of the tests of each requirement, the runner's rules. The reviewer writes its tests for
   the same runner, from the request and the requirements alone.
6. Tests with a scripted provider, as the existing ones; round B's drafts never repeat round A's (the registry's
   duplicates across campaigns).

## Lot TL3: the drafters (code on the PC, the pilot on the Mac Studio)

Branch `feat/tl3-drafters`. The pilot needs the owner's leave (rule 6).

1. **Step 0 on the Mac, nothing loaded:** which engine answers on `127.0.0.1:11434` (`scripts/up.sh` starts one with
   its own store under `~/.codeforge` only when nothing answers), which weights it lists and their digests, how much
   memory is free. Never pull a weight of tens of gigabytes without asking.
2. **Licences**, in `docs/LICENCES.md`, read on the card of the exact weight: the drafter and the reviewer, with the
   right to use their output in a training set. Lot 04's step 0 reads the same for its teachers: one reading serves
   both, and a weight that fails stops the lot.
3. **The drafter is `coder-xl` (`qwen4:35b-a3b`)**: the strongest and steadiest model we measured that is also fast
   (95 % of the bench's requirements, 63 s a run). **The reviewer is the weight behind `coder-large`**: the factory
   needs another model for the independent tests, and it is the second strongest.
   `configs/coder-round-a.yaml` names them by the names the engine lists.
4. One draft first: does the engine return the schema's JSON from this weight, and how long does it take. Then, if
   both models do not stay loaded together, draft everything before reviewing, so that the weights swap once.
5. **The pilot: 12 drafts, two a family.** The rule, written before it runs: round A starts only if 6 of the 12 or
   more are validated **and** accepted by `real-check.js`. Otherwise the record names the checks that failed, the
   prompts get one iteration, and the pilot is played again once.
6. The record gives the yield, the time for one accepted task, and from them the hours round A will hold the Mac.

## Lot TL4: round A, and the hand-over to lot 04 (Mac Studio, sittings planned with the owner)

Branch `feat/tl4-round-a`.

1. The campaign, resumable, until the shares of TL2 point 3 are met or three times the planned drafts are spent; one
   sitting at a time, each asked for with its length.
2. The export, then `real-check.js --tasks-dir` on the whole folder with the extension at the commit lot 04 pins
   (its step 0, point 4). A refused task is removed and counted; none is mended by hand.
3. The exam guard's report, and **a sample of 12 tasks (two a family) in one file for the owner to read**.
4. **The hand-over:** the folder and `index.json` are copied into the workshop's `tasks/code/`; the record
   `docs/records/round-a.md` gives the yield by family and by kind, the hours of the Mac Studio, the kinds no draft
   got right, and what was still done by hand.
5. **This file ends here.** The teacher runs, the filter, the training and the exam are lot 04's, in the workshop, in
   its own tab, from its own file. Round B (up to 300 tasks) is drafted only if lot 04's held-out check moves.

## 4. The order, and the Mac Studio's calendar

| What | Where | Needs the Mac | When |
| --- | --- | --- | --- |
| The extension's lot R7 (`coder-compact` without its cut reasonings, about 45 minutes) | extension's tab | yes | first: its verdict gives the reasoning level the traces and the exam use |
| TL0, TL1, TL2 | PC, this repository | no | at once, beside R7 |
| TL3's pilot | Mac Studio | yes | after R7's sitting |
| TL4, round A | Mac Studio | yes | after the pilot's rule holds |
| Lot 04, steps 2 to 6 | the workshop | yes | after the hand-over, and once the owner has answered the points of `DESKTOP.md` section 23 |
