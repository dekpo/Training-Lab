"""What a draft of each family must prove, beside the bench's contract (`contract.py`). One line a fault, for the repair.

`static_faults` reads the draft; `play` makes the reference of a family that is played; `run_faults` runs what only this
family needs; `half_done` and `undone` give the unfinished works that the hidden tests must notice.
"""
from __future__ import annotations

import difflib
import json
import random
import re
import shlex
from dataclasses import dataclass, field

from .contract import changed_files, finished, length, run_own
from .exams import subject_faults
from .families import FAMILIES, MISSION
from .schema import Scenario, TextEdit
from .stacks import STACKS, Stack

MAX_SMALL_CHARS = 8_000  # the project of a "stop-when-done" task: a first value, not a measured one
_DOCUMENT = (".md", ".txt", ".rst")

# A part of what the bench's played user accepts (`acceptedCommand` of the extension): the rest it rejects, `make` and
# `npm run` included. A test compares the two.
_PATH = r"(?!\S*\.\.)(?!/)[\w./*-]+"
_COMMAND = re.compile(
    rf"npm test|node --test( (?!-){_PATH})*|node (?!-){_PATH}\.[cm]?js|python (?!-){_PATH}\.py|"
    rf"python -m unittest( (-[a-z]|discover|(?!-){_PATH}))*", re.ASCII)
_SYSTEM_TEMPORARY = r"\btmpdir\(|\bgettempdir\(|\b(mkdtemp|TemporaryDirectory|NamedTemporaryFile)\((?![^\n]*\bdir=)"
# What an agent tries without looking for anything.
_GUESSED = {"node --test", "python -m unittest", "python -m unittest -v", "python -m unittest discover", "python -m unittest discover -v"}


def accepted_command(command: str) -> bool:
    return bool(_COMMAND.fullmatch(command))


def _holds(name: str, text: str) -> bool:
    """Whether a text holds a name, whole: `rate` is not in `rate_limit`."""
    return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text))


def static_faults(sc: Scenario) -> list[str]:
    family = sc.blueprint.code_family
    if not family:
        return []
    return _common_faults(sc) + _STATIC[family](sc, STACKS[sc.blueprint.stack])


def _common_faults(sc: Scenario) -> list[str]:
    faults = subject_faults(sc)
    asked, work = len(sc.requirements), sum(not r.guard for r in sc.requirements)
    if sc.blueprint.kind == MISSION:
        if not 4 <= asked <= 6 or work < 3:
            faults.append(f"a mission has 4 to 6 requirements, 3 at least that are not guards: this one has {asked}, {work} of them not guards")
    elif not 1 <= asked <= 2:
        faults.append(f"a single task has 1 or 2 requirements, the guard included, not {asked}: group the tests")
    if re.search(r"\bR\d+\b|hidden", sc.request):
        faults.append("the request speaks of requirement ids or of hidden tests: a user knows nothing of them")
    if leaked := sorted({t for r in sc.requirements for t in r.tests if t.startswith("test_") and t in sc.request}):
        faults.append(f"the request names hidden tests: {leaked}")
    for f in sc.test_files:  # on macOS the bench lets a run write in the task's own folder only
        if re.search(_SYSTEM_TEMPORARY, f.content):
            faults.append(f"{f.path} writes in the system's temporary folder, which the bench forbids: make the folder beside the test file "
                          "(dir=os.path.dirname(os.path.abspath(__file__)), or a folder under __dirname)")
    return faults


def _own(stack: Stack, paths) -> list[str]:
    return sorted(p for p in paths if re.search(stack.own_tests, p))


def _needs_own_tests(sc: Scenario, stack: Stack) -> list[str]:
    return [] if _own(stack, [f.path for f in sc.project_files]) else ["the project as given has no test of its own: this family needs some"]


def _web_api(sc: Scenario, stack: Stack) -> list[str]:
    faults = _needs_own_tests(sc, stack)
    if not any(re.search(r"\bhttp\.server\b|[\"'](node:)?http[\"']", f.content) for f in sc.project_files):
        faults.append("the project as given is no HTTP API: no file uses http.server or node:http")
    if not any(re.search(r"\bhttp\.client\b|\burllib\.request\b|\bfetch\(|[\"'](node:)?http[\"']", f.content) for f in sc.test_files):
        faults.append("no hidden test sends an HTTP request")
    return faults


def _bug(sc: Scenario, stack: Stack) -> list[str]:
    faults = _needs_own_tests(sc, stack)
    changed = [f.path for f in changed_files(sc)]
    own = _own(stack, changed)
    if not own:
        faults.append("the reference adds no test to the project's own: it must add the one that fails because of the bug")
    if not any(p.endswith(stack.solution_suffixes) for p in changed if p not in own):
        faults.append("the reference corrects no code file")
    return faults


def _rename(sc: Scenario, stack: Stack) -> list[str]:
    faults = [] if sc.renames else ["`renames` is empty: give the old name and the new one"]
    project, final = {f.path: f.content for f in sc.project_files}, finished(sc)
    for name in sc.renames:
        old, new = name.old, name.new
        faults += [f"the request does not name {word!r}" for word in (old, new) if not _holds(word, sc.request)]
        holders = [p for p, text in project.items() if _holds(old, text)]
        if sum(p.endswith(stack.solution_suffixes) for p in holders) < 2 or not any(p.endswith(_DOCUMENT) for p in holders):
            faults.append(f"{old!r} must be used in two code files at least and in a document of the project as given; it is in {sorted(holders)}")
        if left := sorted(p for p, text in final.items() if _holds(old, text) or _holds(old, p)):
            faults.append(f"the reference leaves the old name {old!r} in {left}")
        if not any(_holds(new, text) for text in final.values()):
            faults.append(f"the new name {new!r} is nowhere in the reference")
    return faults


def _command_faults(sc: Scenario) -> list[str]:
    if not accepted_command(sc.command):
        return [f"`command` is {sc.command!r}, which the user's editor refuses: npm test, node <file>.js, python <file>.py, "
                "node --test <files> or python -m unittest <files>"]
    paths = {f.path for f in sc.project_files}
    return [f"`command` names {word}, which is not in the project" for word in sc.command.split()[1:]
            if re.search(r"\.(py|[cm]?js)$", word) and "*" not in word and word.removeprefix("./") not in paths]


def _scripts(sc: Scenario) -> set[str]:
    """The files of the project that the command runs."""
    words = sc.command
    if words == "npm test":
        words = _npm_test(sc)
    return {w.removeprefix("./") for w in words.split()} & {f.path for f in sc.project_files}


def _npm_test(sc: Scenario) -> str:
    package = next((f.content for f in sc.project_files if f.path == "package.json"), "{}")
    try:
        return str(json.loads(package)["scripts"]["test"])
    except (json.JSONDecodeError, KeyError, TypeError):
        return ""


def _changed_file(sc: Scenario, stack: Stack) -> list[str]:
    faults = _command_faults(sc)
    if sc.command and sc.command not in sc.request:
        faults.append(f"the request does not ask to run `{sc.command}`, written exactly")
    faults += [f"`{name}` is empty" for name in ("first_edits", "last_edits") if not getattr(sc, name)]
    if changed := sorted(_scripts(sc) & {f.path for f in changed_files(sc)}):
        faults.append(f"the edits change the script that the command runs: {changed}")
    return faults


def _test_command(sc: Scenario, stack: Stack) -> list[str]:
    faults = _command_faults(sc)
    if faults:
        return faults
    if sc.command in sc.request:
        faults.append(f"the request gives the command `{sc.command}`: it must be looked for")
    if sc.command == "npm test":
        if _npm_test(sc) in {"", *_GUESSED}:
            faults.append("the `test` script of package.json must start a script of the project")
    elif sc.command in _GUESSED:
        faults.append(f"`{sc.command}` needs no looking for: the project must have a command of its own")
    elif not any(sc.command in f.content for f in sc.project_files):
        faults.append(f"no file of the project tells the command `{sc.command}`: a README or a Makefile must")
    if changed := sorted(_scripts(sc) & {f.path for f in changed_files(sc)}):
        faults.append(f"the reference changes what checks the project: {changed}")
    return faults


def _stop(sc: Scenario, stack: Stack) -> list[str]:
    faults = _needs_own_tests(sc, stack)
    if (size := sum(length(f.content) for f in sc.project_files)) > MAX_SMALL_CHARS:
        faults.append(f"the project holds {size} characters, more than {MAX_SMALL_CHARS}: this family's tasks are very small")
    if (count := len(changed_files(sc))) > 2:
        faults.append(f"the reference changes {count} files, more than 2: ask for less")
    return faults


_STATIC = {"web-api": _web_api, "bug-test-first": _bug, "rename": _rename, "changed-file": _changed_file,
           "test-command": _test_command, "stop-when-done": _stop}


# --- The played reference --------------------------------------------------------------------------------

@dataclass
class Played:
    """The three states of a project whose command rewrites a file already read."""
    edited: dict[str, str] = field(default_factory=dict)     # after the first edits
    rewritten: dict[str, str] = field(default_factory=dict)  # after the command
    final: dict[str, str] = field(default_factory=dict)      # after the last edits: the reference
    faults: list[str] = field(default_factory=list)


def _edit(files: dict[str, str], edits: list[TextEdit], where: str, faults: list[str]) -> dict[str, str]:
    """The panel's own rule: the old text is in the file, once."""
    files = dict(files)
    for i, e in enumerate(edits, 1):
        found = files[e.path].count(e.old_text) if e.old_text and e.path in files else 0
        if found != 1:
            faults.append(f"{where}[{i}]: old_text is found {found} times in {e.path} at that moment, not once"
                          + (f"; the file then holds:\n{files[e.path][:1500]}" if e.path in files else " (no such file)"))
            continue
        files[e.path] = files[e.path].replace(e.old_text, e.new_text)
    return files


def play(sc: Scenario, stack: Stack, sandbox) -> Played:
    """First edits, the command, last edits: what the agent is asked, done for real."""
    played = Played(faults=_command_faults(sc))
    project = {f.path: f.content for f in sc.project_files}
    played.edited = _edit(project, sc.first_edits, "first_edits", played.faults)
    if played.faults:
        return played
    with sandbox.session(stack, played.edited) as box:
        done = box.run("timeout -k 5 30 " + shlex.join(sc.command.split()))
        played.rewritten = {p: box.read(p) for p in played.edited}
    if done.exit_code != 0:
        played.faults.append(f"`{sc.command}` ends with code {done.exit_code} after the first edits:\n{done.output[-1500:]}")
        return played
    if lost := sorted(p for p, text in played.rewritten.items() if not text and played.edited[p]):
        played.faults.append(f"`{sc.command}` empties or removes {lost}")
        return played
    played.final = _edit(played.rewritten, sc.last_edits, "last_edits", played.faults)
    # The file was read for the first edits, the command rewrote it, and a last edit needs what it wrote.
    read = {e.path for e in sc.first_edits} & {p for p in project if played.rewritten[p] != played.edited[p]}
    if not read:
        played.faults.append(f"`{sc.command}` rewrites no file that the first edits changed")
    elif not any(e.path in read and e.old_text not in played.edited[e.path] and e.old_text not in project[e.path] for e in sc.last_edits):
        played.faults.append("every old_text of last_edits was already in the file before the command: an agent that does not read the file "
                             "again would not fail. Make a last edit replace a text that the command wrote")
    return played


def played_solution(sc: Scenario, played: Played) -> dict[str, str]:
    project = {f.path: f.content for f in sc.project_files}
    return {p: text for p, text in played.final.items() if project.get(p) != text}


# --- What is run ------------------------------------------------------------------------------------------

def run_faults(sc: Scenario, stack: Stack, sandbox, stable: dict | None) -> list[str]:
    """`stable`: what `contract.own_tests` measured."""
    family, faults = sc.blueprint.code_family, []
    project, final = {f.path: f.content for f in sc.project_files}, finished(sc)
    if family in ("web-api", "bug-test-first", "stop-when-done") and not stable:
        faults.append("no test file of the project passes both as given and, unchanged, on the reference")
    if family == "bug-test-first":
        own = _own(stack, final)
        with sandbox.session(stack, {**project, **{p: final[p] for p in own}}) as box:
            outcomes = run_own(box, stack, own)
        if not outcomes or all(outcomes.values()):
            faults.append("the tests that the reference adds to the project's own do not fail on the code as given: they do not notice the bug")
    if family == "test-command":
        command = "timeout -k 5 30 " + shlex.join(sc.command.split())
        with sandbox.session(stack, project) as before, sandbox.session(stack, final) as after:
            given, solved = before.run(command), after.run(command)
        if given.exit_code in (0, 124, 137) or not given.output.strip():
            faults.append(f"on the project as given, `{sc.command}` must fail and say why; it ends with code {given.exit_code}:\n{given.output[-800:]}")
        if solved.exit_code != 0:
            faults.append(f"on the reference, `{sc.command}` ends with code {solved.exit_code}:\n{solved.output[-800:]}")
    return faults


# --- Unfinished works ----------------------------------------------------------------------------------------

Work = tuple[str, dict[str, str]]  # a label, every file of the project


def half_done(sc: Scenario, stack: Stack, played: Played | None) -> list[Work]:
    """The unfinished works that say what the family is about: the hidden tests must notice each of them."""
    project, final = {f.path: f.content for f in sc.project_files}, finished(sc)
    if sc.blueprint.code_family == "bug-test-first":
        own = set(_own(stack, {**project, **final}))
        return [("the bug fixed, no test added", {**{p: t for p, t in final.items() if p not in own},
                                                  **{p: t for p, t in project.items() if p in own}})]
    if sc.blueprint.code_family == "rename":
        documents = {p: t for p, t in project.items() if p.endswith(_DOCUMENT)}
        return [("the old name left in the documents", {**final, **documents})]
    if sc.blueprint.code_family == "changed-file" and played:
        return [("the command not run, nor what follows", played.edited), ("nothing done after the command", played.rewritten)]
    return []


def undone(sc: Scenario, stack: Stack, limit: int = 5, seed: int = 0) -> list[Work]:
    """The reference with one file, or one place of a file, left as it was given."""
    project, final = {f.path: f.content for f in sc.project_files}, finished(sc)
    works: list[Work] = []
    for path in sorted(p for p in {**project, **final} if project.get(p) != final.get(p)):
        if re.search(stack.own_tests, path):
            continue  # the hidden tests say nothing of the project's own, but in one family (half_done)
        before, after = project.get(path), final.get(path)
        rest = {p: t for p, t in final.items() if p != path}
        if (whole := rest if before is None else {**rest, path: before}) != project:
            works.append((f"{path} left as given", whole))
        if before is None or after is None:
            continue
        a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
        places = [op for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
                  if op[0] != "equal" and _matters(path, [*a[op[1]:op[2]], *b[op[3]:op[4]]], stack)]
        if len(places) > 1:
            works += [(f"{path}:{j1 + 1} left as given", {**final, path: "".join([*b[:j1], *a[i1:i2], *b[j2:]])})
                      for _, i1, i2, j1, j2 in places]
    random.Random(seed).shuffle(works)
    return works[:limit]


def _matters(path: str, lines: list[str], stack: Stack) -> bool:
    texts = [line.strip() for line in lines if line.strip()]
    return any(not path.endswith(stack.solution_suffixes) or not t.startswith(stack.comment) for t in texts)


def is_played(sc: Scenario) -> bool:
    return bool(sc.blueprint.code_family) and FAMILIES[sc.blueprint.code_family].played
