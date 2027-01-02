# Training-Lab: rules for every session

This repository is the factory that drafts the training tasks of our small code models and proves each one by running
it. The work is cut into lots, TL0 to TL4, in `docs/SESSION/SESSION-coder-tasks.md`: read it before any change. Its
section 2 holds the full rules; this is their short form. One chat tab runs one lot.

## Binding rules

1. **Language.** Every new file is in English: code, comments, tests, documents, commit subjects. `README.md` keeps its
   French. Talk to the owner in French, in plain words.
2. **Git is the owner's.** Never commit, stage, push, merge or tag. End a lot with the branch name (`feat/<lot>`, from
   `main`), one-line Conventional Commit subjects and the full commands to paste, written after reading `git status`
   and `git log`. No AI attribution anywhere.
3. **This repository is public.** Never a key, a licence, an address of the owner's machines, anything of a user, or
   the text of an exam task. `data/` and the exported tasks stay outside git.
4. **The exams are never used:** the 13 exam tasks of the extension's bench (38 to 45, 50 to 54) and its eleven panel
   questions. No copy, no paraphrase, no project of the same subject, no file or function name of theirs. Only
   `docs/formats/exams.json` enters this repository.
5. **No cloud model, no rented machine.** Drafts, independent tests and judgements come from local models and from
   executed tests. The chat's own model writes the factory's code and prompts, never the content of a task that
   enters the set.
6. **The Mac Studio does one heavy thing at a time.** Before loading a model, ask the owner and say how long the machine
   is held and why; end with "finished, the engine is empty". Stop only what this session started. Never touch the
   installed gateway of the Mac AI server.
7. **Another machine.** What the owner must do there goes in one file deposited on that machine; the thread gives only
   its path. Read by SSH what can be read by SSH.
8. **Tests.** Never edit an existing test to make it pass: stop and tell the owner. No new dependency without asking.
9. **Never claim what was not shown.** A figure comes from a run; a guess is called a guess.
10. **Clean up.** At the end of a lot, list what was put outside the repository, remove it and say so.

Lot 04 of the series "Learning" (in `AssistantCabinetDesktop`) owns the teacher runs, the filter, the training and the
exam. Where it and this repository differ, lot 04 wins: say so. No record of `export.messages()` enters a code-range
dataset, and `train-prepare` is not used for the code range.

## Identifiers

- **Package:** `codeforge`, in `src/codeforge/`; Python 3.12 or later, run with `uv`.
- **Commands:** `uv run codeforge generate <config> | stats | dataset <version> |
  bench-tasks <version> --out <folder> | bench <model> | train-prepare <version> <model> | doctor`. Campaign settings are in `configs/`.
- **Tests:** `uv run pytest -m "not docker"` on the PC; `uv run pytest` on the Mac, with the sandbox
  (`scripts/up.sh`, `scripts/build-images.sh`). The tests marked `judge` need the sibling clone of the extension, built
  (`CODEFORGE_BENCH_CLONE` names another place); they are skipped without it.
- **Code range:** stacks `bench-python` and `bench-node`, named in a campaign's `stacks` to be used. `contract.py` holds
  what the extension's `real-check.js` refuses, `exams.py` the exam guard, `benchtasks.py` the export.
- **The six families** of the code range: `families.py` holds their texts, the shares of each round and the subjects, each with
  its side of the held-out line (never move one); `familychecks.py` what a draft must prove. A campaign with `round: a` and
  the two stacks drafts until the shares are accepted.
- **The drafters** (`docs/LICENCES.md`): `configs/coder-pilot.yaml` and `configs/coder-round-a.yaml`. They name the engine of the Mac AI server
  (`127.0.0.1:11435`), the only one that lists both weights: each use needs the owner's leave.
- **State in the folder, outside git:** `data/`: `registry.db` (every attempt, and the permanent split of each family:
  never delete it), `logs/`, `datasets/`, `bench/`, `training/`.
- **State outside the folder:** `~/.codeforge`, or `CODEFORGE_HOME` (sandbox VM, images, models, logs of the engine).
  `scripts/down.sh` stops it, `scripts/uninstall.sh` removes it.
- **Formats:** `docs/formats/`, exact copies of three files of the extension. Never edit one: see its `SOURCE.md`.
- **Records:** `docs/records/`, one a lot: what ran, the figures, the time, what was left undone.
