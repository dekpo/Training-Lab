"""Hand-written known-good scenarios, one per executable stack."""
from codeforge.schema import Blueprint, Scenario, SourceFile
from codeforge.stacks import STACKS


def make(stack: str, project: dict, solution: dict, tests: dict, task_type: str = "implement", **extra) -> Scenario:
    files = lambda d: [SourceFile(path=p, content=c) for p, c in d.items()]
    spec = STACKS[stack]
    return Scenario(
        id=f"fixture-{stack}", title="Fixture scenario",
        blueprint=Blueprint(stack=stack, language=spec.language, technology=spec.technology,
                            skill="business rules implementation", task_type=task_type,
                            domain="library lending", difficulty="easy"),
        context="A small library needs to compute late fees for returned books, at the front desk." ,
        description="Implement the late fee rule. The first three days are free, then each further day costs "
                    "two units, capped at twenty units in total for a single loan.",
        interface="See the starter files for names and signatures.",
        project_files=files(project), solution_files=files(solution), test_files=files(tests),
        functional_requirements=["Three free days", "Two units per further day, capped at 20"],
        constraints=["No external packages"], solution_explanation="Subtract the grace period, multiply, then cap the value.",
        edge_cases=["zero days", "cap reached"], evaluation_criteria=["tests pass", "handles cap"],
        common_mistakes=["off by one on grace days", "missing cap"], **extra)


PY = make(
    "python",
    {"fees.py": "def late_fee(days: int) -> int:\n    raise NotImplementedError\n"},
    {"fees.py": "def late_fee(days: int) -> int:\n    return min(max(days - 3, 0) * 2, 20)\n"},
    {"test_fees.py": "from fees import late_fee\n\ndef test_grace():\n    assert late_fee(3) == 0\n\n"
                     "def test_first_day():\n    assert late_fee(4) == 2\n\n"
                     "def test_cap():\n    assert late_fee(13) == 20\n    assert late_fee(40) == 20\n\n"
                     "def test_zero():\n    assert late_fee(0) == 0\n"},
)

_JS_TESTS = ("describe('lateFee', () => {\n  it('grace', () => expect(lateFee(3)).toBe(0));\n"
             "  it('first', () => expect(lateFee(4)).toBe(2));\n  it('cap', () => expect(lateFee(40)).toBe(20));\n"
             "  it('just below cap', () => expect(lateFee(12)).toBe(18));\n});\n")
JS = make(
    "javascript",
    {"fees.js": "export function lateFee(days) {\n  return days;\n}\n"},
    {"fees.js": "export function lateFee(days) {\n  return Math.min(Math.max(days - 3, 0) * 2, 20);\n}\n"},
    {"fees.test.js": "import { lateFee } from './fees.js';\n" + _JS_TESTS},
)
TS = make(
    "typescript",
    {"fees.ts": "export function lateFee(days: number): number {\n  return days;\n}\n"},
    {"fees.ts": "export function lateFee(days: number): number {\n  return Math.min(Math.max(days - 3, 0) * 2, 20);\n}\n"},
    {"fees.test.ts": "import { lateFee } from './fees';\n" + _JS_TESTS},
)
REACT = make(
    "react",
    {"Fee.tsx": "export function Fee({ days }: { days: number }) {\n  return <p>{days}</p>;\n}\n"},
    {"Fee.tsx": "export function Fee({ days }: { days: number }) {\n"
                "  const fee = Math.min(Math.max(days - 3, 0) * 2, 20);\n  return <p>Fee: {fee}</p>;\n}\n"},
    {"Fee.test.tsx": "import { render, screen, cleanup } from '@testing-library/react';\nimport { Fee } from './Fee';\n"
                     "afterEach(cleanup);\n" + "".join(
                         f"it('case {d}', () => {{ render(<Fee days={{{d}}} />); expect(screen.getByText('Fee: {f}')).toBeTruthy(); }});\n"
                         for d, f in [(3, 0), (4, 2), (40, 20)])},
)
_NG = ("import { Component, Input } from '@angular/core';\n\n"
       "@Component({ selector: 'app-fee', standalone: true, template: '<p>Fee: {{ fee }}</p>' })\n"
       "export class FeeComponent {\n  @Input() days = 0;\n  get fee(): number {\n    return BODY;\n  }\n}\n")
ANGULAR = make(
    "angular",
    {"fee.component.ts": _NG.replace("BODY", "this.days")},
    {"fee.component.ts": _NG.replace("BODY", "Math.min(Math.max(this.days - 3, 0) * 2, 20)")},
    {"fee.component.test.ts": "import { TestBed } from '@angular/core/testing';\nimport { FeeComponent } from './fee.component';\n"
                              "function text(days: number): string {\n  const fixture = TestBed.createComponent(FeeComponent);\n"
                              "  fixture.componentInstance.days = days;\n  fixture.detectChanges();\n"
                              "  return fixture.nativeElement.textContent;\n}\n" + "".join(
                                  f"it('case {d}', () => expect(text({d})).toContain('Fee: {f}'));\n"
                                  for d, f in [(3, 0), (4, 2), (40, 20)])},
)


def _php(stack: str) -> Scenario:
    body = "<?php\ndeclare(strict_types=1);\nnamespace App;\n\nfinal class Fees\n{\n    public static function late(int $days): int\n    {\n        return BODY;\n    }\n}\n"
    test = ("<?php\ndeclare(strict_types=1);\nuse App\\Fees;\nuse PHPUnit\\Framework\\TestCase;\n\nfinal class FeesTest extends TestCase\n{\n"
            + "".join(f"    public function testCase{d}(): void\n    {{\n        self::assertSame({f}, Fees::late({d}));\n    }}\n"
                      for d, f in [(3, 0), (4, 2), (40, 20), (12, 18)]) + "}\n")
    return make(stack, {"src/Fees.php": body.replace("BODY", "$days")},
                {"src/Fees.php": body.replace("BODY", "min(max($days - 3, 0) * 2, 20)")}, {"tests/FeesTest.php": test})


PHP = _php("php")
SYMFONY = _php("symfony")

_CHECK = "DO $$ BEGIN IF (SELECT fee FROM fees WHERE id = {i}) <> {f} THEN RAISE EXCEPTION 'wrong'; END IF; END $$;\n"
SQL = make(
    "sql",
    {"schema.sql": "CREATE TABLE loans (id int PRIMARY KEY, days int NOT NULL);\nINSERT INTO loans VALUES (1,3),(2,4),(3,40);\n",
     "solution.sql": "CREATE VIEW fees AS SELECT id, days AS fee FROM loans;\n"},
    {"solution.sql": "CREATE VIEW fees AS SELECT id, LEAST(GREATEST(days - 3, 0) * 2, 20) AS fee FROM loans;\n"},
    {f"tests/{i}_case.sql": _CHECK.format(i=i, f=f) for i, f in [(1, 0), (2, 2), (3, 20)]},
)
SHELL = make(
    "shell",
    {"fee.sh": "#!/usr/bin/env bash\necho \"$1\"\n"},
    {"fee.sh": "#!/usr/bin/env bash\nset -euo pipefail\nif [ \"$1\" -le 3 ]; then echo 0\nelif [ \"$1\" -ge 13 ]; then echo 20\n"
               "else echo $(( ($1 - 3) * 2 )); fi\n"},
    {"tests/fee.bats": "".join(f"@test \"case {d}\" {{\n  run bash fee.sh {d}\n  [ \"$output\" = \"{f}\" ]\n}}\n"
                               for d, f in [(3, 0), (4, 2), (40, 20), (1, 0)])},
)

ALL = {s.blueprint.stack: s for s in [PY, JS, TS, REACT, ANGULAR, PHP, SYMFONY, SQL, SHELL]}
ALL["fastapi"] = make(
    "fastapi",
    {"app.py": "from fastapi import FastAPI\n\napp = FastAPI()\n"},
    {"app.py": "from fastapi import FastAPI, Query\n\napp = FastAPI()\n\n\n@app.get(\"/fee\")\n"
               "def fee(days: int = Query(ge=0)) -> dict[str, int]:\n    return {\"fee\": min(max(days - 3, 0) * 2, 20)}\n"},
    {"test_app.py": "from fastapi.testclient import TestClient\n\nfrom app import app\n\nclient = TestClient(app)\n\n" + "".join(
        f"\ndef test_{d}() -> None:\n    assert client.get(\"/fee?days={d}\").json() == {{\"fee\": {f}}}\n"
        for d, f in [(3, 0), (4, 2), (40, 20), (12, 18)])},
)
