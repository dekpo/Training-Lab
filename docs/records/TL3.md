# Lot TL3, the drafters and the pilot

**Date:** night of 1 to 2 January 2027, on the Mac Studio (M5 Max, 128 GB), in a tab opened on it.
**Base:** commit `8dffd14`. **Branch for the commit:** `feat/tl3-drafters`.
**The judge:** the extension at commit `8bb97af3fba3835583cedcb9a4b21e3f51ddedf4`, its build as found (`out/`, 1 January, 23:13).

## The verdict

**The pilot's rule does not hold: 5 drafts of 12 validated and accepted by `real-check.js`, where 6 were needed.** That is the second
play, after the one iteration; the first gave 0 of 12. **Round A was not started: 0 accepted of 120.**

A sixth draft is validated when it is judged again with the factory as corrected during that play (a defect of the factory, below),
with the same draft and the same reviewer's tests and no model; `real-check.js` accepts it too, on a copy. It is **not counted**: the
correction came after the draft, and it would just reach the line. **Whether round A starts on this is the owner's decision.**

## What ran

| Run | Result |
| --- | --- |
| The whole suite with the sandbox, before any change: TL1's and TL2's first run of it | 194 passed in 186 s |
| The whole suite at the end, in parallel parts | 211 passed (17 new) |
| First draft (a mission of `web-api`), with the settings of the first pilot | rejected after 4 repairs; the draft came in 24 s |
| Pilot 1, 12 drafts, 4 repairs at most | 0 validated, 1 unverified, 10 rejected, 1 error; 19 min |
| Pilot 2, 12 drafts, 6 repairs at most | 5 validated, 1 unverified, 5 rejected, 1 error; 28 min |
| `real-check.js --tasks-dir` on the 5 | the 5 accepted, exit code 0 |

**Step 0.** `127.0.0.1:11434` (the factory's own engine) lists neither weight. The engine of the Mac AI server, `127.0.0.1:11435`, lists both;
the owner allowed its direct use for this night, without the gateway. Ollama 0.40.26 in both. 93 % of the memory free before.
Nothing was pulled, set or restarted. Licences: `docs/LICENCES.md`; both weights pass.

**Point 4.** Drafter, reviewer and embedding model stay loaded together (27, 21 and 0.3 GB, windows of 65 536 tokens): the weights never swap, so
nothing was built to draft everything before reviewing. About 98 tokens a second a call, three calls at once.

## The yield, by family (two drafts each)

| Family | Pilot 1 | Pilot 2 | What stopped the others in pilot 2 |
| --- | --- | --- | --- |
| `web-api` | 0 | 2 | |
| `bug-test-first` | 0 | 1 | the defect of the reviewer's docstrings: the sixth draft |
| `rename` | 0 | 0 | tests named by no requirement, still there after 6 repairs; an empty `context` field |
| `changed-file` | 0 | 0 | the command writes a new file, or a last edit is not in the file; repairs too long |
| `test-command` | 0 | 1 | the reference changes the checking script, still so after 6 repairs |
| `stop-when-done` | 0 | 1 | three files changed where two are allowed, still so after 6 repairs |

By kind: 1 of 5 missions, 4 of 7 single tasks.

## Time, and the hours round A still needs

- **5.7 minutes for one accepted task** (28.3 minutes for 5), 2.4 minutes a draft, 11 answers of the drafter for one accepted task.
- At that rate 120 tasks take **about 11 and a half hours**. This is an extrapolation from 12 drafts, not a measure, and it is
  optimistic: **two families have accepted nothing in 4 drafts each.** As they stand their 40 tasks would not come, and the round would
  stop at its limit of 360 drafts, **about 14 hours**, unfinished.

## What was wrong, and corrected

1. **The engine dropped every line break.** With `maxLength` in the schema, its grammar lets no `\n` through: each file came back on one
   line. Seen on both weights, with a small probe that differs by that word only. The bounds no longer go to the engine; pydantic still checks them.
2. **Reasoning is off.** On the draft it used 32 000 tokens (192 s) without an answer. On three stored repairs: one cut, one over 400 s, one
   answered in 206 s without mending anything.
3. **Repairs told and not made.** The model wrote "I must write the test file again" and returned no file, because the lists were optional. Each
   list must now be given, empty when nothing changes. One stored draft, stuck for four repairs, passed every check run in one repair of 33 s.

**The one iteration of the prompts**, between the two pilots: point 3; the request and a plan written before the code, the expected values
worked out before the tests; a last look at the faults of pilot 1; the limits of every function of a changed file; where a hidden test copies
the project from. With it: docstrings taken out of the hidden tests, moved files taken out of `renames`, the tests run even when lint fails, 6 repairs
instead of 4, a limit of 24 000 tokens instead of 32 000. Before pilot 1: `http.client` in the tests of an API, which bandit accepts.

**Corrected during pilot 2, so not measured by it:**

- **The reviewer's docstrings hid its results:** tests that all passed were counted as none run, hence a failure. It struck two drafts of
  pilot 2; one recovered by itself, the other is the sixth draft.
- A short `context`, which the bench never gets, lost a draft: it is now filled from the request.

## To do before another play, on the owner's word

1. **A repair cannot take a file back.** `apply_patch` adds and replaces files, never removes one from `solution_files`. Two drafts of pilot 2
   kept the same fault to the end (`stop-when-done`, `test-command`): this is the likely reason, read in the code and not tried. Not corrected here: the one iteration was spent.
2. **`changed-file` and `rename`** need their prompts read again with the stored drafts of the two pilots.
3. Then a third pilot, or round A on the families that hold. **Lot TL3 allows neither: the owner decides.**

## Choices to know

- `review_last` (a campaign's setting, off by default): the reviewer is asked only for a draft that passed every other check. An existing test
  wants it asked each time; the test was not changed, the setting was added.
- The log has one `asked` line a call: tokens, seconds, why it ended.
- The pilots have their own folders, `data/pilots/tl3` and `data/pilots/tl3-2`: their tasks are not in `data/registry.db` and count for no share.
- **Between the plays, the engine also served** a few probes and replays of stored repairs, all on drafts already refused.
- `docs/formats/`: the two format documents taken again from the extension at `8bb97af`; `exams.json` is the same.
- The `.venv` still pointed at the repository's former folder: `uv sync --reinstall`, same versions, `uv.lock` unchanged.

## Put outside the repository, and removed

The session's temporary folder (probes, outputs, model cards, a copy of pilot 2's registry): removed. Nothing else was written outside; the
extension's clone is unchanged. The sandbox VM and the engine on 11434 were running before the lot and were left running.
