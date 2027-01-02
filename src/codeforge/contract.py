"""What the extension's `real-check.js` refuses, checked while the drafter can still repair it.

`static_faults` reads the draft; `run_faults` compares the runs of the hidden tests; `own_tests` runs the project's own.
"""
from __future__ import annotations

import ast
import json
import re
import shlex
import sys
from pathlib import PurePosixPath

from .sandbox import RunResult, read_outcomes
from .schema import Scenario, SourceFile
from .stacks import Stack

MAX_REQUIREMENTS, MAX_LABEL, MAX_REQUEST = 30, 300, 20_000
MAX_TESTS, MAX_TEST_NAME = 20, 200
MAX_FILES, MAX_FILE_BYTES = 400, 512 * 1024
# Project and reference together: the agent reads, writes and runs inside 32 768 tokens. A first value, not a
# measured one: change it only from a measured run, and write that run's figures in docs/records/.
MAX_TASK_CHARS = 40_000

_SAFE_PATH = re.compile(r"(?!.*\.\.)(?![A-Za-z]:)(?!/)[\w./@+ -]+", re.ASCII)
_ARGV_WORD = re.compile(r"(?!.*\.\.)(?![A-Za-z]:)(?!/)[\w./=:@+*-]+", re.ASCII)
_IMPORT = re.compile(r"""\bfrom\s*["']([^"'\n]+)["']|\b(?:require|import)\s*\(\s*["']([^"'\n]+)["']|^\s*import\s*["']([^"'\n]+)["']""", re.M)
_NODE_MODULES = frozenset(
    "assert async_hooks buffer child_process cluster console constants crypto dgram diagnostics_channel dns domain events "
    "fs http http2 https inspector module net os path perf_hooks process punycode querystring readline repl stream "
    "string_decoder timers tls tty url util v8 vm wasi worker_threads zlib".split())


def length(text: str) -> int:
    """JavaScript's length, which the bench's limits count."""
    return len(text.encode("utf-16-le")) // 2


def hidden_name(path: str) -> str:
    """`hidden/test_x.py` in the draft is `test_x.py` in the task's hidden/ folder."""
    return path.removeprefix("hidden/")


def finished(sc: Scenario) -> dict[str, str]:
    """The project once the reference's work is done."""
    gone = set(sc.removed_files)
    return {**{f.path: f.content for f in sc.project_files if f.path not in gone}, **{f.path: f.content for f in sc.solution_files}}


def changed_files(sc: Scenario) -> list[SourceFile]:
    """The files the reference really changes: what goes in right/, and what `attempted` names."""
    given = {f.path: f.content for f in sc.project_files}
    return [f for f in sc.solution_files if given.get(f.path) != f.content]


def static_faults(sc: Scenario, stack: Stack) -> list[str]:
    faults = _requirement_faults(sc) + _file_faults(sc)
    return faults + (_python_faults(sc) if stack.bench == "unittest" else _node_faults(sc))


def _requirement_faults(sc: Scenario) -> list[str]:
    faults = []
    if not sc.request.strip():
        faults.append("`request` is empty: write what the user types, in sentences that ask for every requirement")
    elif length(sc.request) > MAX_REQUEST:
        faults.append(f"`request` has more than {MAX_REQUEST} characters")
    asked = sc.requirements
    if not 1 <= len(asked) <= MAX_REQUIREMENTS:
        faults.append(f"`requirements` must hold 1 to {MAX_REQUIREMENTS} requirements, not {len(asked)}")
    elif all(r.guard for r in asked):
        faults.append("every requirement is a guard: at least one must ask for work")
    labels = [r.label for r in asked]
    for i, r in enumerate(asked, 1):
        if not r.label.strip() or length(r.label) > MAX_LABEL:
            faults.append(f"R{i}: the label must have 1 to {MAX_LABEL} characters")
        elif labels.index(r.label) != i - 1:
            faults.append(f"R{i}: the label is already the one of R{labels.index(r.label) + 1}")
        if not 1 <= len(r.tests) <= MAX_TESTS:
            faults.append(f"R{i}: a requirement names 1 to {MAX_TESTS} tests, not {len(r.tests)}")
        faults += [f"R{i}: a test name must have 1 to {MAX_TEST_NAME} characters" for t in r.tests
                   if not t.strip() or length(t) > MAX_TEST_NAME]
    return faults


def _file_faults(sc: Scenario) -> list[str]:
    faults = []
    for where, group in (("project_files", sc.project_files), ("solution_files", sc.solution_files), ("test_files", sc.test_files)):
        if len(group) > MAX_FILES:
            faults.append(f"{where} holds more than {MAX_FILES} files")
        for f in group:
            if not _SAFE_PATH.fullmatch(f.path):
                faults.append(f"{f.path!r}: a path is made of letters, digits, spaces and . _ / @ + -")
            if len(f.content.encode()) > MAX_FILE_BYTES:
                faults.append(f"{f.path} is larger than {MAX_FILE_BYTES} bytes")
    if not sc.project_files:
        faults.append("project_files is empty: the agent must find a project")
    given, written = {f.path for f in sc.project_files}, {f.path for f in sc.solution_files}
    faults += [f"removed_files names {p}, which is not in project_files" for p in sc.removed_files if p not in given]
    faults += [f"{p} is in removed_files and in solution_files" for p in sc.removed_files if p in written]
    if not changed_files(sc):
        faults.append("solution_files changes nothing of the project")
    visible = [*sc.project_files, *sc.solution_files]
    paths = sorted({f.path for f in visible})
    by_case = sorted(paths, key=str.lower)
    faults += [f"{a} and {b} are one file on Windows and macOS" for a, b in zip(by_case, by_case[1:]) if a.lower() == b.lower()]
    names = {PurePosixPath(f.path).name for f in sc.test_files}
    contents = {f.content for f in sc.test_files}
    faults += [f"{p} has the name of a hidden test file: hidden tests are never in the project" for p in paths
               if PurePosixPath(p).name in names]
    faults += [f"{f.path} is a copy of a hidden test file" for f in visible if f.content in contents]
    size = sum(length(f.content) for f in visible)
    if size > MAX_TASK_CHARS:
        faults.append(f"the project and the reference hold {size} characters together, more than {MAX_TASK_CHARS}: make the task smaller")
    return faults


def _python_faults(sc: Scenario) -> list[str]:
    faults, seen = [], {}
    visible = [*sc.project_files, *sc.solution_files]
    local = {part.removesuffix(".py") for f in [*visible, *sc.test_files] if f.path.endswith(".py") for part in f.path.split("/")}
    for f in [*visible, *sc.test_files]:
        if not f.path.endswith(".py"):
            continue
        try:
            tree = ast.parse(f.content)
        except (SyntaxError, ValueError):
            continue  # the syntax check reports it
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and not n.level}
        for top in sorted({name.split(".")[0] for name in imported} - sys.stdlib_module_names - local):
            faults.append(f"{f.path} needs {top}, which is not in the standard library"
                          + (": write unittest.TestCase classes" if top == "pytest" else ""))
        if f not in sc.test_files:
            continue
        functions = (ast.FunctionDef, ast.AsyncFunctionDef)
        faults += [f"{f.path}: {n.name} must be a method of a unittest.TestCase class" for n in tree.body
                   if isinstance(n, functions) and n.name.startswith("test")]
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            for n in cls.body:
                if not isinstance(n, functions) or not n.name.startswith("test"):
                    continue
                if not re.fullmatch(r"test_\w+", n.name, re.ASCII):
                    faults.append(f"{f.path}: the test {n.name} must be named test_...")
                if ast.get_docstring(n) is not None:
                    faults.append(f"{f.path}: {n.name} has a docstring, which hides its result from the bench: use a comment")
                if n.name in seen:
                    faults.append(f"{f.path}: the test name {n.name} is already used in {seen[n.name]}")
                seen.setdefault(n.name, f.path)
    return faults


def _node_faults(sc: Scenario) -> list[str]:
    faults = []
    for f in [*sc.project_files, *sc.solution_files, *sc.test_files]:
        if PurePosixPath(f.path).name == "package.json":
            try:
                package = json.loads(f.content)
            except json.JSONDecodeError:
                package = None
            if not isinstance(package, dict):
                faults.append(f"{f.path} is not a JSON object")
                continue
            faults += [f"{f.path} has {key}: nothing is ever downloaded" for key in
                       ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies") if package.get(key)]
        if not f.path.endswith((".js", ".cjs", ".mjs")):
            continue
        for name in sorted({next(filter(None, m)) for m in _IMPORT.findall(f.content)}):
            if not name.startswith((".", "/", "node:")) and name.split("/")[0] not in _NODE_MODULES:
                faults.append(f"{f.path} needs the package {name}: only Node.js's own modules are there")
    for f in sc.test_files:
        if re.search(r"\b(describe|suite)\s*\(|\bt\.test\s*\(", f.content):
            faults.append(f"{f.path}: write flat test(\"title\", ...) calls, without describe, suite or subtest")
    return faults


def _passed(result: RunResult) -> dict[str, bool]:
    return dict(result.outcomes)


def run_faults(sc: Scenario, given: RunResult, solved: RunResult) -> list[str]:
    """The hidden tests on the project as given and on the reference, requirement by requirement."""
    faults = []
    before, after = _passed(given), _passed(solved)
    names = [name for name, _ in solved.outcomes]
    faults += [f"the test name {n!r} is used more than once" for n in sorted({n for n in names if names.count(n) > 1})]
    used = {t for r in sc.requirements for t in r.tests}
    faults += [f"the test {n!r} is named by no requirement" for n in after if n not in used]
    for i, r in enumerate(sc.requirements, 1):
        for t in r.tests:
            if t not in after:
                faults.append(f"R{i} names the test {t!r}, which did not run"
                              + ("" if any("the tests that ran" in f for f in faults) else f"; the tests that ran: {sorted(after)}"))
            elif not after[t]:
                faults.append(f"R{i}: the test {t!r} does not pass on the solution")
        failing = [t for t in r.tests if not before.get(t)]
        if r.guard and failing:
            faults.append(f"R{i} is a guard, but {failing} does not pass on the project as given (a name the work adds "
                          "must be imported inside the test that uses it)")
        if not r.guard and not failing:
            faults.append(f"R{i} is already met by the project as given: make one of its tests fail there, or make it a guard")
    return faults


def broken_by(sc: Scenario, result: RunResult) -> str | None:
    """The id of the requirement a faulty solution breaks, when it breaks exactly one and the run ended by itself."""
    passed = _passed(result)
    broken = [f"R{i}" for i, r in enumerate(sc.requirements, 1) if not all(passed.get(t) for t in r.tests)]
    return broken[0] if len(broken) == 1 and result.exit_code not in (124, 137) else None


def _own_argv(stack: Stack, files: list[str]) -> list[str]:
    head = ["python", "-m", "unittest", "-v"] if stack.bench == "unittest" else ["node", "--test", "--test-reporter=tap"]
    return [*head, *files]


def run_own(box, stack: Stack, files: list[str]) -> dict[str, bool]:
    """The outcomes of these tests of the project, in an open sandbox."""
    box.run("timeout -k 5 30 " + shlex.join(_own_argv(stack, files)))
    return dict(read_outcomes(stack.bench, box.log()))


def own_tests(sc: Scenario, stack: Stack, sandbox) -> tuple[list[str], dict | None]:
    """Run the project's own tests. Returns the faults and the `stable` of task.json: the given test files that pass,
    unchanged, on the project as given and on the reference."""
    own = re.compile(stack.own_tests)
    project = {f.path: f.content for f in sc.project_files}
    final = finished(sc)
    run = lambda box, files: run_own(box, stack, files)
    green = lambda outcomes: bool(outcomes) and all(outcomes.values())
    if last := sorted(p for p in final if own.search(p)):
        with sandbox.session(stack, final) as box:
            outcomes = run(box, last)
        if not green(outcomes):
            failed = [n for n, ok in outcomes.items() if not ok] or "none ran"
            return [f"the project's own tests do not all pass on the reference: {failed}"], None
    given = sorted(p for p in project if own.search(p) and _ARGV_WORD.fullmatch(p))
    if not given:
        return [], None
    with sandbox.session(stack, project) as before, sandbox.session(stack, {**final, **{p: project[p] for p in given}}) as after:
        stable = [p for p in given if green(run(before, [p])) and green(run(after, [p]))]
        if not stable:
            return [], None
        first, second = run(before, stable), run(after, stable)
    if not green(first) or first != second:
        return ["the project's own tests pass one file at a time, but not together"], None
    return [], {"files": stable, "argv": _own_argv(stack, stable),
                "runner": "unittest" if stack.bench == "unittest" else "tap", "count": len(first)}
