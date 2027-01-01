"""Verification gates. A sample is VALIDATED only if every required gate ran and passed."""
from __future__ import annotations

import posixpath
import re

from . import contract
from .mutate import mutants
from .safety import screen
from .sandbox import DockerSandbox, SandboxUnavailable
from .schema import CheckResult, Scenario, SourceFile, Status, Validation
from .stacks import STACKS, Stack

VALIDATOR_VERSION = "2"  # 2: bench_contract
MIN_TESTS, MIN_MUTANTS, MIN_KILL_RATIO = 3, 3, 0.6

# Generated files must not reconfigure the runner or the checkers.
_FORBIDDEN_NAMES = re.compile(
    r"(^|/)(conftest\.py|sitecustomize\.py|usercustomize\.py|pytest\.ini|tox\.ini|setup\.cfg|pyproject\.toml|package\.json|"
    r"tsconfig[\w.]*\.json|(vite|vitest|eslint)[\w.-]*\.(js|mjs|cjs|ts|json)|phpunit[\w.]*\.xml(\.dist)?|"
    r"phpstan[\w.]*\.neon(\.dist)?|composer\.json|run_sql\.sh|bootstrap\.php|test-setup\.ts|\.[\w.-]+)$|(^|/)node_modules/|^vendor/")
# Suppression comments and early exits would let a solution talk its way past the gates.
_CHEATS = re.compile(
    r"#\s*(noqa|nosec|type:\s*ignore)|@ts-(ignore|nocheck|expect-error)|eslint-disable|@phpstan-ignore|"
    r"#\s*shellcheck\s+disable|\bos\._exit\b|\bprocess\.exit\b|\bpytest\.(skip|xfail)|mark\.(skip|xfail)|"
    r"\b(it|test|describe)\.(skip|todo|only)\b|markTest(Skipped|Incomplete)")


def name_refused(path: str, stack: Stack) -> bool:
    """A file that would reconfigure the runner, unless this stack's projects hold it by nature."""
    return bool(_FORBIDDEN_NAMES.search(path)) and posixpath.basename(path) not in stack.allowed_names


def files_dict(files: list[SourceFile]) -> dict[str, str]:
    return {f.path: f.content for f in files}


def layout_problems(sc: Scenario, stack: Stack) -> list[str]:
    project, solution, tests = map(files_dict, (sc.project_files, sc.solution_files, sc.test_files))
    problems = []
    for group in (sc.project_files, sc.solution_files, sc.test_files):
        if len({f.path for f in group}) != len(group):
            problems.append("duplicate file paths")
    for path in {*project, *solution, *tests}:
        if name_refused(path, stack) or path in stack.harness:
            problems.append(f"file name not allowed: {path}")
    if stack.image:
        pattern = re.compile(stack.test_pattern)
        if not tests:
            problems.append("no test files")
        problems += [f"test file does not match {stack.test_pattern}: {p}" for p in tests if not pattern.search(p)]
        problems += [f"solution file is a test file: {p}" for p in solution if pattern.search(p)]
        problems += [f"starter contains a test file: {p}" for p in project if pattern.search(p)]
        if not any(p.endswith(stack.solution_suffixes) for p in solution):
            problems.append(f"no solution file ending in {stack.solution_suffixes}")
        for path, content in {**solution, **tests}.items():
            if m := _CHEATS.search(content):
                problems.append(f"{path} uses forbidden construct {m.group()!r}")
    return problems


def _changed(solution: dict[str, str], project: dict[str, str]) -> dict[str, str]:
    squash = lambda s: re.sub(r"\s+", "", s)
    return {p: c for p, c in solution.items() if squash(c) != squash(project.get(p, ""))}


def normalise(sc) -> None:
    """Drop files the runner would ignore or refuse anyway, so a stray file does not sink a good sample."""
    stack = STACKS[sc.blueprint.stack]
    if not stack.image:
        return
    for name in ("project_files", "solution_files", "test_files"):  # a repeated path: the last one wins
        setattr(sc, name, list({f.path: f for f in getattr(sc, name)}.values()))
    pattern = re.compile(stack.test_pattern)
    allowed = lambda f: not name_refused(f.path, stack) and f.path not in stack.harness
    if stack.name == "sql":
        for f in sc.test_files:
            if f.path.startswith("tests/") and "." not in f.path.rsplit("/", 1)[-1]:
                f.path += ".sql"
    sc.project_files = [f for f in sc.project_files if allowed(f) and not pattern.search(f.path)]
    sc.solution_files = [f for f in sc.solution_files if allowed(f) and not pattern.search(f.path)] or sc.solution_files
    sc.test_files = [f for f in sc.test_files if allowed(f)]


class Validator:
    def __init__(self, sandbox: DockerSandbox | None = None):
        self.sandbox = sandbox or DockerSandbox()

    def tidy(self, sc: Scenario) -> None:
        """Mechanical cleanup applied before any gate: stray files, unused Python imports."""
        normalise(sc)
        stack = STACKS[sc.blueprint.stack]
        everything = [*sc.project_files, *sc.solution_files, *sc.test_files]
        if stack.language != "python" or not self.sandbox.available(stack.image):
            return
        for group in (sc.solution_files, sc.test_files):
            python = [f for f in group if f.path.endswith(".py") and not f.path.endswith("__init__.py")]
            if not python:
                continue
            with self.sandbox.session(stack, {f.path: f.content for f in everything}) as box:
                box.run("ruff check --no-cache --isolated --select F401 --fix-only {all}", everything=[f.path for f in python])
                for f in python:
                    f.content = box.read(f.path) or f.content

    def validate(self, sc: Scenario, independent_tests: list[SourceFile] | None = None) -> Validation:
        stack = STACKS[sc.blueprint.stack]
        report = Validation(validator_version=VALIDATOR_VERSION)

        def add(name: str, ok: bool | None, detail: str = "") -> bool:
            outcome = "not_run" if ok is None else "pass" if ok else "fail"
            report.checks.append(CheckResult(name=name, outcome=outcome, detail="" if ok else detail[-3000:]))
            return bool(ok)

        def finish() -> Validation:
            failed = {c.name for c in report.checks if c.outcome == "fail"}
            if failed - {"independent_tests"}:
                report.status = Status.REJECTED
            elif failed or any(c.outcome == "not_run" for c in report.checks):
                report.status = Status.UNVERIFIED
            else:
                report.status = Status.VALIDATED
            return report

        hits = screen(sc)
        if not add("safety_screen", not hits, ", ".join(hits)):
            return finish()
        problems = layout_problems(sc, stack)
        if not add("layout", not problems, "; ".join(problems)):
            return finish()
        faults = contract.static_faults(sc, stack) if stack.bench else []
        if stack.image is None:
            add("execution", None, "this kind of answer cannot be executed")
            return finish()
        if not self.sandbox.available(stack.image):
            if faults:
                add("bench_contract", False, "\n".join(faults))
            add("execution", None, f"sandbox image {stack.image} unavailable; nothing was executed")
            return finish()
        try:
            report.runner_image = self.sandbox.image_id(stack.image)
            self._execute(sc, stack, independent_tests, add, faults)
        except SandboxUnavailable as exc:
            add("execution", None, str(exc))
        if stack.bench:  # every fault at once, whatever stopped the run: one repair can answer them all
            measured = "bench" in sc.provenance
            add("bench_contract", False if faults else True if measured else None,
                "\n".join(faults) or "the hidden tests were not compared with the requirements")
        return finish()

    def _execute(self, sc, stack, independent_tests, add, faults) -> None:
        project, solution, tests = map(files_dict, (sc.project_files, sc.solution_files, sc.test_files))
        solved = {**project, **solution}
        code = {p: c for p, c in solution.items() if p.endswith(stack.solution_suffixes)}
        source = [p for p in code if p.endswith((".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".php", ".sql", ".sh"))]
        checkable = source + [p for p in tests if p.endswith((".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".php"))]

        with self.sandbox.session(stack, {**solved, **tests}) as box:
            ok = True
            for name, command in stack.checks:
                result = box.run(command, sol=source, everything=checkable)
                ok &= add(name, result.exit_code == 0, result.output)
            if not ok:
                return
            runs = [box.test(), box.test()]
        good = all(r.green and r.tests >= MIN_TESTS and not r.skipped for r in runs)
        if runs[0].green != runs[1].green:
            add("solution_tests", False, "flaky: results differ between runs")
            return
        if not add("solution_tests", good,
                   f"tests={runs[0].tests} failed={runs[0].failed} skipped={runs[0].skipped} "
                   f"(need >= {MIN_TESTS})\n{runs[0].output}"):
            return

        # The tests must tell the starting point apart from the solution.
        preserving = sc.blueprint.task_type in ("refactor", "optimize")
        with self.sandbox.session(stack, {**project, **tests}) as box:
            before = box.test()
        if preserving:
            add("baseline", bool(project) and before.green and bool(_changed(solution, project)),
                "refactoring tasks need working starter code, passing the same tests, that the solution changes\n" + before.output)
        else:
            add("baseline", not before.green, "tests already pass without the solution")

        wrong: dict[str, dict] = {}  # requirement -> one faulty solution that breaks it alone
        if stack.bench:
            faults += contract.run_faults(sc, before, runs[0])
            own_faults, stable = contract.own_tests(sc, stack, self.sandbox)
            faults += own_faults
            sc.provenance["bench"] = {"stable": stable, "wrong": []}
            # No hidden test can notice a bug put in the project's own tests.
            code = {p: c for p, c in code.items() if not re.search(stack.own_tests, p)}

        killed, survived = 0, []
        changed = _changed(code, project)
        for label, mutated in mutants(changed, stack.comment, limit=16):
            with self.sandbox.session(stack, {**solved, **mutated, **tests}) as box:
                if box.run(stack.syntax, sol=source, everything=checkable).exit_code != 0:
                    continue  # broken mutant, says nothing about the tests
                result = box.test()
            if result.green:
                survived.append(label)
            else:
                killed += 1
                if stack.bench and (broken := contract.broken_by(sc, result)):
                    wrong.setdefault(broken, {"label": label, "breaks": broken, "files": mutated})
            if killed + len(survived) >= 8:
                break
        if stack.bench:
            sc.provenance["bench"]["wrong"] = [wrong[k] for k in sorted(wrong, key=lambda k: int(k[1:]))][:10]
        total = killed + len(survived)
        if total < MIN_MUTANTS:
            add("mutation", None, f"only {total} usable mutants")
        else:
            add("mutation", killed / total >= MIN_KILL_RATIO, f"killed {killed}/{total}; survived: {survived}")

        if sc.blueprint.task_type == "agentic":
            self._replay(sc, stack, add)

        if not independent_tests:
            add("independent_tests", None, "no independent test writer available")
            return
        other = files_dict(independent_tests)
        pattern = re.compile(stack.test_pattern)
        if any(not pattern.search(p) or name_refused(p, stack) or _CHEATS.search(c) for p, c in other.items()):
            add("independent_tests", None, "reviewer returned unusable test files")
            return
        with self.sandbox.session(stack, {**solved, **other}) as box:
            result = box.test()
        passed = result.green and result.tests >= MIN_TESTS
        detail = f"reviewer tests: {result.tests} run, {result.failed} failed\n{result.output}"
        if passed and not preserving:  # they too must be able to fail
            with self.sandbox.session(stack, {**project, **other}) as box:
                if box.test().green:
                    passed, detail = False, "reviewer tests also pass without the solution"
        add("independent_tests", passed, detail)

    def _replay(self, sc: Scenario, stack: Stack, add) -> None:
        """Execute the agent trajectory for real, so every recorded observation is genuine."""
        project, solution, tests = map(files_dict, (sc.project_files, sc.solution_files, sc.test_files))
        observations: list[str] = []
        current = {**project, **tests}
        problem = "" if sc.agent_steps else "no agent steps"
        with self.sandbox.session(stack, current) as box:
            for step in sc.agent_steps:
                path = posixpath.normpath(step.path) if step.path else ""
                if step.tool == "list_files":
                    observations.append("\n".join(sorted(current)))
                elif step.tool == "read_file":
                    observations.append(current.get(path, f"error: {path} does not exist"))
                elif step.tool == "write_file":
                    if path not in solution:
                        problem = f"agent wrote {path!r}, which is not a solution file"
                        break
                    current[path] = step.content
                    box.write({path: step.content})
                    observations.append(f"wrote {path}")
                else:
                    result = box.test()
                    observations.append(f"{result.tests - result.failed}/{result.tests} tests passed\n{result.output[-1500:]}")
            if not problem and not box.test().green:
                problem = "tests do not pass after replaying the agent steps"
        if add("agent_replay", not problem, problem):
            sc.provenance["observations"] = observations
