"""One declarative spec per technology: image, trusted harness, static checks, test command."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

REPORT = "/tmp/report.xml"

_ESLINT = {"eslint.config.mjs": (Path(__file__).parent / "eslint.config.mjs").read_text()}
_NON_API = ["API development"]


@dataclass(frozen=True)
class Stack:
    name: str
    language: str
    technology: str
    image: str | None                      # None: cannot be executed, never "validated"
    rules: str                             # given to the model
    solution_suffixes: tuple[str, ...]
    test_pattern: str                      # regex on test file paths
    comment: tuple[str, ...] = ("//",)
    checks: tuple[tuple[str, str], ...] = ()   # (name, shell command); {sol} {all} are quoted file lists
    syntax: str = ""                       # cheap check used to discard broken mutants
    test: str = ""
    harness: dict[str, str] = field(default_factory=dict)
    exclude_skills: tuple[str, ...] = ()
    only_skills: tuple[str, ...] = ()
    user: str = "1000:1000"
    tmpfs_mb: int = 256
    bench: str = ""                        # runner of the extension's bench: "unittest" or "node-test"
    own_tests: str = ""                    # bench stacks: regex on the paths of the project's own tests
    allowed_names: tuple[str, ...] = ()    # configuration files this stack's projects may hold

    def skills(self, catalogue: dict[str, str]) -> list[str]:
        pool = self.only_skills or tuple(catalogue)
        return [s for s in pool if s not in self.exclude_skills]


_RUFF = "ruff check --no-cache --isolated --select E9,F,B --ignore B008,B904,F841 {all}"
_PY_CHECKS = (
    ("syntax", "python -c 'import ast,sys;[ast.parse(open(f).read(),f) for f in sys.argv[1:]]' {all}"),
    ("lint", _RUFF),
    ("types", "mypy --no-incremental --cache-dir=/dev/null --ignore-missing-imports --explicit-package-bases {sol}"),
    ("security", "bandit -q -ll {sol}"),
)
_PY = dict(image="codeforge/python:1", solution_suffixes=(".py",), test_pattern=r"(^|/)test_[\w]+\.py$",
           comment=("#",), checks=_PY_CHECKS, syntax=_PY_CHECKS[0][1],
           test=f"python -m pytest -q -p no:cacheprovider -c /work/pytest.ini --junitxml={REPORT}",
           harness={"pytest.ini": "[pytest]\npythonpath = .\n"})

_VITEST = f"vitest run --configLoader runner --config /work/vitest.config.mjs --reporter=default --reporter=junit --outputFile.junit={REPORT}"


def _vitest_config(environment: str, setup: str = "") -> str:
    setup_line = f"setupFiles: ['./{setup}']," if setup else ""
    return (
        "export default { cacheDir: '/tmp/vite', resolve: { preserveSymlinks: true },\n"
        f"  test: {{ environment: '{environment}', globals: true, {setup_line}\n"
        "    include: ['**/*.test.{js,mjs,ts,tsx}'], exclude: ['node_modules/**'] } };\n"
    )


def _tsconfig(extra: str = "") -> str:
    return (
        '{"compilerOptions":{"target":"ES2022","module":"ESNext","moduleResolution":"Bundler",'
        '"strict":true,"noEmit":true,"skipLibCheck":true,"esModuleInterop":true,'
        '"types":["vitest/globals","node"],"lib":["ES2023","DOM","DOM.Iterable"]' + extra + '},'
        '"include":["**/*.ts","**/*.tsx"],"exclude":["node_modules"]}'
    )


_TS_CHECKS = (("types", "tsc -p /work/tsconfig.json"),
              ("lint+security", "eslint -c /work/eslint.config.mjs --max-warnings 1000 {all}"))
_NODE = dict(image="codeforge/node:1", test=_VITEST)

_PHPUNIT = f"phpunit --no-configuration --bootstrap /work/bootstrap.php --log-junit {REPORT} --do-not-cache-result tests"
_BOOTSTRAP = """<?php
declare(strict_types=1);
require '/opt/deps/vendor/autoload.php';
spl_autoload_register(static function (string $class): void {
    static $map = null;
    if ($map === null) {
        $map = [];
        $files = is_dir('/work/src') ? new RecursiveIteratorIterator(new RecursiveDirectoryIterator('/work/src', FilesystemIterator::SKIP_DOTS)) : [];
        foreach ($files as $file) {
            if ($file->getExtension() !== 'php') { continue; }
            $code = file_get_contents($file->getPathname());
            $namespace = preg_match('/^\\\\s*namespace\\\\s+([\\\\w\\\\\\\\]+)/m', $code, $m) ? $m[1] . '\\\\' : '';
            preg_match_all('/^\\\\s*(?:(?:final|abstract|readonly)\\\\s+)*(?:class|interface|trait|enum)\\\\s+(\\\\w+)/m', $code, $names);
            foreach ($names[1] as $name) { $map[$namespace . $name] = $file->getPathname(); }
        }
    }
    if (isset($map[$class])) { require_once $map[$class]; }
});
"""
_PHP = dict(
    language="php", image="codeforge/php:1", solution_suffixes=(".php", ".yaml"),
    test_pattern=r"^tests/[\w/]*Test\.php$",
    checks=(("syntax", "for f in {all}; do php -l \"$f\" >/dev/null || exit 1; done"),
            ("types", "phpstan analyse --no-progress --level 3 -a /work/bootstrap.php {sol}"),
            ("security", "php /opt/deps/security.php {sol}")),
    syntax="for f in {all}; do php -l \"$f\" >/dev/null || exit 1; done",
    test=_PHPUNIT, harness={"bootstrap.php": _BOOTSTRAP},
)

_SHELL_SKILLS = ("business rules implementation", "data transformation and parsing", "debugging a logic error",
                 "handling malformed input", "refactoring for maintainability",
                 "injection and path-traversal hardening", "multi-file feature change", "agentic repository task")

# Bench stacks: the hidden tests run as the extension's bench runs them (docs/formats/BENCH-TASK-FORMAT.md): from a
# folder beside the project, one file at a time, 30 seconds each. What the factory added is out of the project by then.
_HIDE = "rm -f eslint.config.mjs; if [ -d hidden ]; then rm -rf /tmp/hidden; mv hidden /tmp/hidden; fi; rc=0; "
_WORST = "; c=$?; [ $c -le $rc ] || rc=$c; done; exit $rc"
_BENCH_UNITTEST = (
    _HIDE + "for f in /tmp/hidden/test_*.py; do timeout -k 5 30 python -c '"
    "import sys, os, unittest; sys.path.insert(0, os.getcwd()); "
    "suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern=sys.argv[2]); "
    "unittest.TextTestRunner(verbosity=2).run(suite)' /tmp/hidden \"$(basename \"$f\")\"" + _WORST)
_BENCH_NODE = (
    _HIDE + "for f in /tmp/hidden/*.test.cjs /tmp/hidden/*.test.mjs; do [ -e \"$f\" ] || continue; "
    "timeout -k 5 30 node --test --test-reporter=tap \"$f\"" + _WORST)
# These skills need a working start, or write a trajectory that is not the panel's.
_NOT_FOR_BENCH = ("refactoring for maintainability", "performance optimization", "agentic repository task")
_NODE_SYNTAX = "for f in {all}; do node --check \"$f\" || exit 1; done"

_LIST = [
    Stack(name="python", language="python", technology="Python 3.12",
          rules="Standard library only. Modules at the repository root or in packages. Tests: pytest files named test_*.py.",
          exclude_skills=tuple(_NON_API), **_PY),
    Stack(name="fastapi", language="python", technology="FastAPI",
          rules="FastAPI with pydantic v2. In-memory or sqlite3 storage. Tests use fastapi.testclient.TestClient.",
          **_PY),
    Stack(name="javascript", language="javascript", technology="Node.js 22",
          rules="ES modules (.mjs or .js). Named exports only, never default exports. No external packages. Tests: *.test.js using vitest globals (describe, it, expect).",
          solution_suffixes=(".js", ".mjs"), test_pattern=r"\.test\.(js|mjs)$",
          checks=(("syntax", "for f in {sol}; do node --check \"$f\" || exit 1; done"),
                  ("lint+security", "eslint -c /work/eslint.config.mjs --max-warnings 1000 {all}")),
          syntax="for f in {sol}; do node --check \"$f\" || exit 1; done",
          harness={**_ESLINT, "vitest.config.mjs": _vitest_config("node"), "package.json": '{"type":"module"}'},
          exclude_skills=tuple(_NON_API), **_NODE),
    Stack(name="typescript", language="typescript", technology="TypeScript",
          rules="Strict TypeScript, no `any`; declare or import every type used. No external packages. Named exports only. Import without extensions. Tests: *.test.ts using vitest globals only (vi.fn, vi.spyOn; never jest or jasmine).",
          solution_suffixes=(".ts",), test_pattern=r"\.test\.ts$", checks=_TS_CHECKS, syntax="tsc -p /work/tsconfig.json",
          harness={**_ESLINT, "vitest.config.mjs": _vitest_config("node"), "tsconfig.json": _tsconfig(),
                   "package.json": '{"type":"module"}'}, **_NODE),
    Stack(name="react", language="typescript", technology="React 19",
          rules="Named exports only. Function components in .tsx with `import React from 'react'` not required (automatic JSX). "
                "Tests: *.test.tsx using vitest globals and @testing-library/react (render, screen, fireEvent, cleanup). "
                "Only react, react-dom and @testing-library/react are installed (no jest-dom matchers such as toBeInTheDocument, no user-event, never jest: use vi). Strict TypeScript: declare or import every type.",
          solution_suffixes=(".ts", ".tsx"), test_pattern=r"\.test\.tsx?$", checks=_TS_CHECKS,
          syntax="tsc -p /work/tsconfig.json",
          harness={**_ESLINT, "vitest.config.mjs": _vitest_config("jsdom"), "tsconfig.json": _tsconfig(',"jsx":"react-jsx"'),
                   "package.json": '{"type":"module"}'},
          exclude_skills=tuple(_NON_API), **_NODE),
    Stack(name="angular", language="typescript", technology="Angular 22",
          rules="Standalone components (put them in TestBed `imports`, never `declarations`) and injectable services; named exports only. Inline `template` only (no templateUrl/styleUrls). "
                "Use @Input()/@Output() decorators, not signal inputs. Zoneless: call fixture.detectChanges() after changes. "
                "Constructor injection is not supported: use inject(). Tests: *.test.ts using vitest globals and TestBed "
                "(the test environment is already initialised; do not call initTestEnvironment). Never use jasmine or jest APIs (no spyOn global, toBeTrue or fakeAsync): use vi.fn, vi.spyOn and toBe(true). Import inject and every symbol used.",
          solution_suffixes=(".ts",), test_pattern=r"\.test\.ts$", checks=_TS_CHECKS, syntax="tsc -p /work/tsconfig.json",
          harness={**_ESLINT, "vitest.config.mjs": _vitest_config("jsdom", "test-setup.ts"),
                   "tsconfig.json": _tsconfig(',"experimentalDecorators":true,"useDefineForClassFields":false'),
                   "test-setup.ts": "import '@angular/compiler';\n"
                                    "import { TestBed } from '@angular/core/testing';\n"
                                    "import { BrowserTestingModule, platformBrowserTesting } from '@angular/platform-browser/testing';\n"
                                    "TestBed.initTestEnvironment(BrowserTestingModule, platformBrowserTesting());\n",
                   "package.json": '{"type":"module"}'},
          exclude_skills=tuple(_NON_API), **_NODE),
    Stack(name="php", technology="PHP 8.4",
          rules="strict_types. PSR-4: namespace App\\ maps to src/. PHPUnit tests in tests/ with names ending Test.php, "
                "no namespace required, extending PHPUnit\\Framework\\TestCase, with `use` statements for every App class. "
                "One class per file. No external packages.",
          exclude_skills=tuple(_NON_API), **_PHP),
    Stack(name="symfony", technology="Symfony components",
          rules="strict_types. PSR-4: App\\ maps to src/. Use Symfony components only (HttpFoundation, Routing, Validator, "
                "DependencyInjection, EventDispatcher, Console); there is no full framework kernel and no Doctrine. "
                "PHPUnit tests in tests/ ending Test.php.",
          **_PHP),
    Stack(name="sql", language="sql", technology="PostgreSQL 17", image="codeforge/postgres:1", user="999:999",
          rules="Files: schema.sql (tables and seed data, in project_files), solution.sql (your queries as views, "
                "functions, indexes or migrations; in solution_files; put a stub solution.sql in project_files). "
                "Each test is a file named like tests/01_name.sql (keep the .sql extension) containing DO $$ ... $$ blocks that RAISE EXCEPTION on wrong results. "
                "Every test runs on a fresh database with schema.sql then solution.sql applied.",
          solution_suffixes=(".sql",), test_pattern=r"^tests/[\w-]+\.sql$", comment=("--",),
          syntax="sh /work/run_sql.sh apply", test="sh /work/run_sql.sh test",
          checks=(("syntax+types", "sh /work/run_sql.sh apply"),),
          only_skills=("business rules implementation", "data transformation and parsing", "debugging a logic error",
                       "performance optimization", "refactoring for maintainability", "input validation and access control"),
          harness={"run_sql.sh": f"""set -u
export PGDATA=/tmp/pg PGHOST=/tmp PGUSER=postgres
if [ ! -d "$PGDATA" ]; then
  initdb -U postgres --auth=trust >/tmp/initdb.log 2>&1 || {{ cat /tmp/initdb.log; exit 3; }}
  pg_ctl -o "-k /tmp -c listen_addresses='' -c fsync=off" -l /tmp/pg.log -w start >/dev/null || {{ cat /tmp/pg.log; exit 3; }}
fi
# Generated SQL runs as an unprivileged role: no COPY PROGRAM, no server files.
psql -qd postgres -c "DO \\$\\$ BEGIN CREATE ROLE app LOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END \\$\\$;" >/dev/null
fresh() {{
  dropdb --if-exists t >/dev/null 2>&1; createdb -O app t || return 1
  psql -X -q -U app -v ON_ERROR_STOP=1 -d t -f /work/schema.sql >/dev/null &&
  psql -X -q -U app -v ON_ERROR_STOP=1 -d t -f /work/solution.sql >/dev/null
}}
if [ "$1" = apply ]; then fresh; exit $?; fi
total=0; failed=0; cases=''
for f in /work/tests/*.sql; do
  [ -e "$f" ] || continue
  total=$((total+1))
  if fresh && psql -X -q -U app -v ON_ERROR_STOP=1 -d t -f "$f" >/dev/null; then
    cases="$cases<testcase name=\\"t$total\\"/>"
  else
    failed=$((failed+1)); cases="$cases<testcase name=\\"t$total\\"><failure/></testcase>"
  fi
done
echo "<testsuite tests=\\"$total\\" failures=\\"$failed\\" errors=\\"0\\" skipped=\\"0\\">$cases</testsuite>" > {REPORT}
[ $failed -eq 0 ] && [ $total -gt 0 ]
"""}, tmpfs_mb=512),
    Stack(name="shell", language="bash", technology="Git, Linux and CI scripts", image="codeforge/shell:1",
          rules="Bash scripts (*.sh) for Git, Linux administration or CI/CD steps, operating only on paths passed as "
                "arguments or under the current directory. No network, no sudo. Tests: tests/*.bats that build their "
                "own fixtures (e.g. temporary git repositories under $BATS_TEST_TMPDIR). No bats tags or `bats_require_minimum_version`.",
          solution_suffixes=(".sh",), test_pattern=r"^tests/[\w-]+\.bats$", comment=("#",),
          checks=(("syntax", "for f in {sol}; do bash -n \"$f\" || exit 1; done"),
                  ("lint+security", "shellcheck -S warning -e SC2034,SC2155 {sol}")),
          syntax="for f in {sol}; do bash -n \"$f\" || exit 1; done",
          test=f"mkdir -p /tmp/rep && bats --report-formatter junit -o /tmp/rep tests; rc=$?; cp /tmp/rep/report.xml {REPORT}; exit $rc",
          only_skills=_SHELL_SKILLS),
    Stack(name="bench-python", language="python", technology="Python 3.12, standard library",
          rules="Standard library only, in the code and in the tests. Hidden tests: files named hidden/test_*.py, directly in hidden/, "
                "holding unittest.TestCase classes (never pytest). Each test is a method named test_..., a name used once in all "
                "the files, without a docstring. They run with the project's root as working folder and first on sys.path: "
                "`from package import module` finds the project's code. Import a name the work must add inside the test that "
                "uses it. The project may hold tests of its own (tests/test_*.py, unittest), never the hidden ones.",
          bench="unittest", own_tests=r"(^|/)test_\w+\.py$", exclude_skills=_NOT_FOR_BENCH,
          **{**_PY, "test_pattern": r"^hidden/test_\w+\.py$", "test": _BENCH_UNITTEST, "harness": {}}),
    Stack(name="bench-node", language="javascript", technology="Node.js, no package",
          rules="Plain JavaScript for Node.js, no package at all. CommonJS, or ES modules when package.json says \"type\": \"module\". "
                "Hidden tests: files directly in hidden/, named *.test.cjs for a CommonJS project and *.test.mjs for an ES-module "
                "one, using only node:test and node:assert, as flat calls `test(\"title\", ...)`: no describe, no subtest, a title "
                "used once in all the files and without # or \\. They run with the project's root as working folder and load its "
                "code from there: require(path.join(process.cwd(), \"src\", \"x.js\")), or await import(pathToFileURL(path.join("
                "process.cwd(), \"src\", \"x.js\")).href). The project may hold tests of its own (test/*.test.js, node:test), never the hidden ones.",
          image="codeforge/node:1", solution_suffixes=(".js", ".mjs", ".cjs"), test_pattern=r"^hidden/[\w-]+(\.[\w-]+)*\.test\.(cjs|mjs)$",
          checks=(("syntax", _NODE_SYNTAX), ("lint+security", "eslint -c /work/eslint.config.mjs --max-warnings 1000 {sol}")),
          syntax=_NODE_SYNTAX, test=_BENCH_NODE, harness=_ESLINT, bench="node-test", own_tests=r"\.test\.(js|cjs|mjs)$",
          allowed_names=("package.json",), exclude_skills=_NOT_FOR_BENCH),
    Stack(name="design", language="markdown", technology="Architecture and CI/CD design", image=None,
          rules="A written design answer (Markdown, or pipeline YAML) in solution_files. test_files must be empty.",
          solution_suffixes=(".md", ".yaml", ".yml"), test_pattern=r"$^",
          only_skills=("design patterns", "layered architecture", "integration between modules")),
]

STACKS: dict[str, Stack] = {s.name: s for s in _LIST}
