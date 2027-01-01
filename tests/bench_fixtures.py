"""Hand-written scenarios for the stacks the extension's bench runs, and a sandbox for them without containers.

`HostSandbox` runs on this computer: only the scenarios of this file go through it, never a model's code. It starts the
hidden tests with the bench's own command lines; the static checks (ruff, eslint...) need the images and always pass here.
"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from codeforge.sandbox import RunResult, bench_result
from codeforge.schema import Blueprint, Requirement, Scenario, SourceFile
from codeforge.stacks import STACKS

UNITTEST = ("import sys, os, unittest; sys.path.insert(0, os.getcwd()); "
            "suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern=sys.argv[2]); "
            "unittest.TextTestRunner(verbosity=2).run(suite)")


def make(stack: str, domain: str, title: str, project: dict, solution: dict, tests: dict, request: str,
         requirements: list[Requirement], ident: str) -> Scenario:
    files = lambda d: [SourceFile(path=p, content=c) for p, c in d.items()]
    spec = STACKS[stack]
    return Scenario(
        id=ident, title=title, request=request, requirements=requirements,
        blueprint=Blueprint(stack=stack, language=spec.language, technology=spec.technology,
                            skill="business rules implementation", task_type="implement", domain=domain, difficulty="easy"),
        context="A fixture written by hand for the tests of this repository; it never enters a training set.",
        description=request.ljust(100, "."), interface="See the project's files.",
        project_files=files(project), solution_files=files(solution), test_files=files(tests),
        functional_requirements=[r.label for r in requirements], constraints=["No external packages"],
        solution_explanation="Each rule is written in the function that owns it, nothing else changes.",
        edge_cases=["nothing to do", "the exact limit"], evaluation_criteria=["tests pass", "the guard holds"],
        common_mistakes=["an empty last turn", "a changed signature"], provenance={"generator": "hand", "reviewer": "hand"})


_PLAN = '"""Watering plans of the orchard."""\n\n\ndef minutes(litres, flow):\n    """How long the pump runs, flow in litres a minute."""\n'
PYTHON = make(
    "bench-python", "crop irrigation", "Water turns of the orchard",
    {"README.md": "# Orchard\n\nWater for each plot. Tests: `python -m unittest -v tests/test_plots.py`\n",
     "orchard/__init__.py": "",
     "orchard/plots.py": "def area(width, depth):\n    return width * depth\n",
     "orchard/plan.py": _PLAN + "    return litres / flow\n",
     "tests/test_plots.py": "import unittest\n\nfrom orchard.plots import area\n\n\nclass Plots(unittest.TestCase):\n"
                            "    def test_area(self):\n        self.assertEqual(area(4, 5), 20)\n\n"
                            "    def test_empty_plot(self):\n        self.assertEqual(area(0, 5), 0)\n"},
    {"orchard/plan.py": _PLAN + "    if flow <= 0:\n        raise ValueError(\"the flow must be more than zero\")\n    return litres / flow\n\n\n"
                        "def litres(area, need, rain):\n    \"\"\"One millimetre on one square metre is one litre.\"\"\"\n"
                        "    missing = need - rain\n    return area * missing if missing > 0 else 0\n\n\n"
                        "def turns(total, longest):\n    \"\"\"Cut a run of the pump into turns.\"\"\"\n"
                        "    full, rest = divmod(total, longest)\n    return [longest] * full + ([rest] if rest > 0 else [])\n"},
    {"hidden/test_water.py": "import unittest\n\nfrom orchard import plan\n\n\nclass Water(unittest.TestCase):\n"
                             "    def test_rain_is_taken_off(self):\n        self.assertEqual(plan.litres(20, 6, 2), 80)\n\n"
                             "    def test_no_water_after_enough_rain(self):\n        self.assertEqual(plan.litres(20, 6, 6), 0)\n"
                             "        self.assertEqual(plan.litres(20, 6, 9), 0)\n\n"
                             "    def test_little_water(self):\n        self.assertEqual(plan.litres(20, 6, 5), 20)\n",
     "hidden/test_pump.py": "import unittest\n\nfrom orchard import plan\n\n\nclass Pump(unittest.TestCase):\n"
                            "    def test_flow_of_zero_is_refused(self):\n        for flow in (0, -3):\n"
                            "            with self.assertRaises(ValueError):\n                plan.minutes(10, flow)\n\n"
                            "    def test_long_run_is_cut(self):\n        self.assertEqual(plan.turns(50, 20), [20, 20, 10])\n"
                            "        self.assertEqual(plan.turns(41, 20), [20, 20, 1])\n\n"
                            "    def test_no_empty_turn(self):\n        self.assertEqual(plan.turns(40, 20), [20, 20])\n\n"
                            "    def test_minutes_as_before(self):\n        self.assertEqual(plan.minutes(90, 30), 3)\n"
                            "        self.assertEqual(plan.minutes(3, 1), 3)\n"},
    "In orchard/plan.py, please add litres(area, need, rain): the litres a plot still needs once the rain is taken off, one "
    "litre for a millimetre on a square metre, and never less than zero. Add turns(total, longest) too, which cuts a run of "
    "the pump into turns of at most longest minutes, the short one last. And minutes() must raise a ValueError when the "
    "flow is zero or less; for every other flow it keeps giving what it gives today.",
    [Requirement(label="litres takes the rain off and never goes below zero",
                 tests=["test_rain_is_taken_off", "test_no_water_after_enough_rain", "test_little_water"]),
     Requirement(label="turns cuts a long run, the short turn last", tests=["test_long_run_is_cut", "test_no_empty_turn"]),
     Requirement(label="minutes refuses a flow of zero or less", tests=["test_flow_of_zero_is_refused"]),
     Requirement(label="minutes is unchanged for an ordinary flow", tests=["test_minutes_as_before"], guard=True)],
    "fixture-bench-python")


def _kiln(module: bool) -> Scenario:
    """The same small project as a CommonJS and as an ES-module one."""
    give = lambda names: f"export {{ {names} }};\n" if module else f"module.exports = {{ {names} }};\n"
    take = lambda names, path: f'import {{ {names} }} from "{path}";\n' if module else f'const {{ {names} }} = require("{path}");\n'
    test, ext = take("test", "node:test") + (
        'import assert from "node:assert";\n' if module else 'const assert = require("node:assert");\n'), "mjs" if module else "cjs"
    load = ('import path from "node:path";\nimport { pathToFileURL } from "node:url";\n'
            'const ramp = await import(pathToFileURL(path.join(process.cwd(), "src", "ramp.js")).href);\n' if module else
            'const path = require("node:path");\nconst ramp = require(path.join(process.cwd(), "src", "ramp.js"));\n')
    hours = "function hours(from, to, rate) {\n  return Math.abs(to - from) / rate;\n}\n\n"
    package = '{\n  "name": "kiln",\n  "private": true,\n' + ('  "type": "module",\n' if module else "") + '  "scripts": { "test": "node --test" }\n}\n'
    return make(
        "bench-node", "pottery firing", f"Kiln firing ramps {ext}",
        {"README.md": "# Kiln\n\nFiring ramps, in degrees and hours. Tests: `npm test`\n", "package.json": package,
         "src/ramp.js": hours + give("hours"),
         "test/ramp.test.js": test + take("hours", "../src/ramp.js") + '\ntest("hours of a climb", () => {\n  assert.equal(hours(20, 620, 100), 6);\n});\n'},
        {"src/ramp.js": hours + "function firing(steps) {\n  let total = 0;\n  let heat = 20;\n  for (const step of steps) {\n"
                        "    total += hours(heat, step.to, step.rate) + (step.hold ?? 0);\n    heat = step.to;\n  }\n  return total;\n}\n\n"
                        "function cone(heat) {\n  return heat >= 1200 ? \"stoneware\" : heat >= 1000 ? \"earthenware\" : \"raw\";\n}\n\n"
                        + give("hours, firing, cone")},
        {f"hidden/ramp.hidden.test.{ext}": test + load + "\n"
         'test("firing adds the climbs from 20 degrees", () => {\n'
         '  assert.equal(ramp.firing([{ to: 620, rate: 100 }, { to: 1020, rate: 200 }]), 8);\n  assert.equal(ramp.firing([]), 0);\n});\n'
         'test("firing adds the time held", () => {\n  assert.equal(ramp.firing([{ to: 120, rate: 50, hold: 3 }]), 5);\n});\n'
         'test("cone names the ware at its limits", () => {\n'
         '  assert.deepEqual([999, 1000, 1199, 1200].map(ramp.cone), ["raw", "earthenware", "earthenware", "stoneware"]);\n});\n'
         'test("hours still counts a fall", () => {\n  assert.equal(ramp.hours(620, 20, 100), 6);\n});\n'},
        "src/ramp.js knows the hours of one climb. I need firing(steps), exported as well: the hours of a whole firing that starts "
        "at 20 degrees, each step having to, rate and sometimes hold, the hours it stays at that heat. Add cone(heat), which answers "
        "\"stoneware\" from 1200 degrees, \"earthenware\" from 1000 and \"raw\" below. Leave hours() as it is.",
        [Requirement(label="firing adds the climbs and the time held", tests=["firing adds the climbs from 20 degrees", "firing adds the time held"]),
         Requirement(label="cone names the ware", tests=["cone names the ware at its limits"]),
         Requirement(label="hours is unchanged", tests=["hours still counts a fall"], guard=True)],
        f"fixture-bench-node-{ext}")


NODE, NODE_ESM = _kiln(False), _kiln(True)
BENCH = {"python": PYTHON, "node": NODE, "node-esm": NODE_ESM}


class HostSandbox:
    def available(self, image):
        return True

    def image_id(self, image):
        return "host"

    def session(self, stack, files):
        return HostSession(stack, files)


class HostSession:
    def __init__(self, stack, files):
        self.stack, self.files, self.report = stack, files, ""

    def __enter__(self):
        self.home = Path(tempfile.mkdtemp(prefix="codeforge-host-"))
        for path, content in self.files.items():
            target = self.home / (path if path.startswith("hidden/") else f"project/{path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content.encode())
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.home, ignore_errors=True)

    def _start(self, argv):
        argv = [sys.executable if argv[0] == "python" else argv[0], *argv[1:]]
        env = {k: v for k, v in os.environ.items() if k != "NODE_TEST_CONTEXT"} | {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        done = subprocess.run(argv, cwd=self.home / "project", env=env, capture_output=True, timeout=30)
        return done.returncode, (done.stdout + done.stderr).decode(errors="replace")

    def run(self, command, sol=None, everything=None):
        words = shlex.split(command)
        if words[:4] != ["timeout", "-k", "5", "30"] or words[4] not in ("python", "node"):
            return RunResult(0, "")  # a static check: its tool is in the image only
        code, self.report = self._start(words[4:])
        return RunResult(code, self.report[-6000:])

    def log(self):
        return self.report

    def read(self, path):
        return ""

    def test(self):
        worst, self.report = 0, ""
        for entry in sorted((self.home / "hidden").iterdir()):
            code, text = self._start(["python", "-c", UNITTEST, str(entry.parent), entry.name] if self.stack.bench == "unittest"
                                     else ["node", "--test", "--test-reporter=tap", str(entry)])
            worst, self.report = max(worst, code), self.report + text
        return bench_result(self.stack.bench, worst, self.report)
