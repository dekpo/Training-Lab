"""One hand-written task for each family of the code range, and the sandbox without containers that can play them.

They prove the factory; they never enter a training set.
"""
import shlex
import shutil

from bench_fixtures import HostSandbox, HostSession
from codeforge.families import FAMILIES
from codeforge.sandbox import RunResult
from codeforge.schema import Blueprint, Rename, Requirement, Scenario, SourceFile, TextEdit
from codeforge.stacks import STACKS


class PlayingSandbox(HostSandbox):
    """`HostSandbox`, which also starts npm and gives back the files as they are."""
    def session(self, stack, files):
        return PlayingSession(stack, files)


class PlayingSession(HostSession):
    def run(self, command, sol=None, everything=None):
        words = shlex.split(command)
        if words[:5] != ["timeout", "-k", "5", "30", "npm"]:
            return super().run(command, sol, everything)
        code, self.report = self._start([shutil.which("npm"), *words[5:]])
        return RunResult(code, self.report[-6000:])

    def read(self, path):
        file = self.home / "project" / path
        return file.read_bytes().decode() if file.exists() else ""


def make(family: str, kind: str, stack: str, domain: str, title: str, project: dict, solution: dict, tests: dict, request: str,
         requirements: list[Requirement], **fields) -> Scenario:
    files = lambda d: [SourceFile(path=p, content=c) for p, c in d.items()]
    spec, about = STACKS[stack], FAMILIES[family]
    return Scenario(
        id=f"fixture-{family}", title=title, request=request, requirements=requirements,
        blueprint=Blueprint(stack=stack, language=spec.language, technology=spec.technology, skill=about.title, task_type=about.task_type,
                            domain=domain, difficulty="easy", code_family=family, kind=kind, held_out=False),
        context="A fixture written by hand for the tests of this repository; it never enters a training set.",
        description=request.ljust(100, "."), interface="See the project's files.",
        project_files=files(project), solution_files=files(solution), test_files=files(tests),
        functional_requirements=[r.label for r in requirements] * 2, constraints=["No external packages"],
        solution_explanation="Each rule is written in the function that owns it, nothing else changes.",
        edge_cases=["nothing to do", "the exact limit"], evaluation_criteria=["tests pass", "the guard holds"],
        common_mistakes=["a work half done", "a changed signature"], provenance={"generator": "hand", "reviewer": "hand"}, **fields)


def need(label: str, *tests: str, guard: bool = False) -> Requirement:
    return Requirement(label=label, tests=list(tests), guard=guard)


# --- A small web API ---------------------------------------------------------------------------------------

_API = '''"""The levels of the river gauges, in memory."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LEVELS = {"mill": [120, 135], "weir": [80]}


class Gauges(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/gauges":
            self.answer(200, sorted(self.server.levels))
'''
_API_END = '''        else:
            self.answer(404, {"error": "unknown"})
%s

def make_server(port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Gauges)
    server.levels = {name: list(levels) for name, levels in LEVELS.items()}
    return server
'''
_ASK = '''import json
import threading
import unittest
import urllib.error
import urllib.request

from river.api import make_server


class %s(unittest.TestCase):
    def setUp(self):
        self.server = make_server(0)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, path, method="GET", body=None):
        url = f"http://127.0.0.1:{self.server.server_address[1]}{path}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, method=method), timeout=5) as reply:
                return reply.status, json.loads(reply.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())
'''
WEB_API = make(
    "web-api", "mission", "bench-python", "river water levels", "Levels of the river gauges",
    {"README.md": "# River\n\nRoutes: `GET /gauges`, the names. Tests: `python -m unittest -v tests/test_api.py`\n",
     "river/__init__.py": "", "river/api.py": _API + _API_END % "",
     "tests/test_api.py": _ASK % "Api" + '\n    def test_names(self):\n        self.assertEqual(self.ask("/gauges"), (200, ["mill", "weir"]))\n'},
    {"README.md": "# River\n\nRoutes: `GET /gauges`, the names; `GET /gauges/<name>`, its highest and last level; `POST /gauges/<name>`, "
                  "a new level. Tests: `python -m unittest -v tests/test_api.py`\n",
     "river/api.py": _API + '''        elif (name := self.gauge()) is not None:
            levels = self.server.levels[name]
            self.answer(200, {"name": name, "highest": max(levels), "last": levels[-1]})
''' + _API_END % '''
    def gauge(self):
        name = self.path.removeprefix("/gauges/")
        return name if name in self.server.levels else None

    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        name = self.gauge()
        if name is None:
            self.answer(404, {"error": "unknown"})
            return
        try:
            level = json.loads(text)["level"]
        except (ValueError, KeyError, TypeError):
            level = None
        if type(level) is not int or level < 0:
            self.answer(400, {"error": "level"})
            return
        self.server.levels[name].append(level)
        self.answer(201, {"count": len(self.server.levels[name])})
'''},
    {"hidden/test_gauges.py": _ASK % "Gauges" + '''
    def test_one_gauge(self):
        self.assertEqual(self.ask("/gauges/mill"), (200, {"name": "mill", "highest": 135, "last": 135}))

    def test_a_level_is_kept(self):
        self.assertEqual(self.ask("/gauges/mill", "POST", b'{"level": 90}'), (201, {"count": 3}))
        self.assertEqual(self.ask("/gauges/mill"), (200, {"name": "mill", "highest": 135, "last": 90}))

    def test_level_zero_is_kept(self):
        self.assertEqual(self.ask("/gauges/weir", "POST", b'{"level": 0}'), (201, {"count": 2}))

    def test_bad_levels_are_refused(self):
        for body in (b'{"level": -1}', b'{"level": "9"}', b"{}", b"no"):
            self.assertEqual(self.ask("/gauges/weir", "POST", body), (400, {"error": "level"}))

    def test_names_as_before(self):
        self.assertEqual(self.ask("/gauges"), (200, ["mill", "weir"]))
        self.assertEqual(self.ask("/nothing"), (404, {"error": "unknown"}))
'''},
    "Our river API only lists the gauges. Please add GET /gauges/<name>, which answers 200 with name, highest and last (the highest and "
    "the last level of that gauge). Then POST /gauges/<name> with a JSON body like {\"level\": 90} adds a level and answers 201 with "
    "count, how many levels the gauge has now. When level is missing, is no whole number or is below zero, or the body is no JSON, "
    "answer 400 with {\"error\": \"level\"}. GET /gauges and the 404 of an unknown path stay as they are. Complete the README too.",
    [need("GET /gauges/<name> gives the highest and the last level", "test_one_gauge"),
     need("POST /gauges/<name> keeps a level", "test_a_level_is_kept", "test_level_zero_is_kept"),
     need("a level that is no whole number from zero is refused", "test_bad_levels_are_refused"),
     need("the routes of today answer as they did", "test_names_as_before", guard=True)])

# --- A bug and its failing test ------------------------------------------------------------------------------

_BLEND = '''"use strict";

/** The grams of each tea for a blend of `total` grams, from its parts. */
function weigh(parts, total) {
  const all = Object.values(parts).reduce((sum, part) => sum + part, 0);
  const grams = {};
  for (const [tea, part] of Object.entries(parts)) {
    grams[tea] = %s;
  }
  return grams;
}

function names(parts) {
  return Object.keys(parts).sort();
}

module.exports = { weigh, names };
'''
_BLEND_TESTS = '''const test = require("node:test");
const assert = require("node:assert");
const { weigh, names } = require("../src/blend.js");

test("two equal parts", () => {
  assert.deepEqual(weigh({ assam: 1, ceylon: 1 }, 100), { assam: 50, ceylon: 50 });
});

test("names are sorted", () => {
  assert.deepEqual(names({ ceylon: 1, assam: 2 }), ["assam", "ceylon"]);
});
'''
BUG = make(
    "bug-test-first", "single", "bench-node", "tea blending", "Half grams of a tea blend",
    {"README.md": "# Tea\n\nBlends by parts. Tests: `npm test`\n",
     "package.json": '{\n  "name": "tea",\n  "private": true,\n  "scripts": { "test": "node --test" }\n}\n',
     "src/blend.js": _BLEND % "Math.floor((total * part) / all)", "test/blend.test.js": _BLEND_TESTS},
    {"src/blend.js": _BLEND % "Math.round((total * part * 10) / all) / 10",
     "test/blend.test.js": _BLEND_TESTS + '\ntest("a tenth of a gram is kept", () => {\n'
                           "  assert.deepEqual(weigh({ assam: 1, mint: 2 }, 100), { assam: 33.3, mint: 66.7 });\n});\n"},
    {"hidden/blend.hidden.test.cjs": '''const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const blend = require(path.join(process.cwd(), "src", "blend.js"));

test("grams are given to the tenth", () => {
  assert.deepEqual(blend.weigh({ assam: 1, mint: 2 }, 100), { assam: 33.3, mint: 66.7 });
  assert.deepEqual(blend.weigh({ assam: 3, mint: 1 }, 50), { assam: 37.5, mint: 12.5 });
});

test("a test of the project notices the lost grams", () => {
  const copy = fs.mkdtempSync(path.join(__dirname, "copy-"));
  try {
    fs.cpSync(process.cwd(), copy, { recursive: true });
    const file = path.join(copy, "src", "blend.js");
    fs.writeFileSync(file, fs.readFileSync(file, "utf8") +
      "\\nmodule.exports.weigh = (parts, total) => {\\n  const all = Object.values(parts).reduce((sum, part) => sum + part, 0);\\n" +
      "  return Object.fromEntries(Object.entries(parts).map(([tea, part]) => [tea, Math.floor((total * part) / all)]));\\n};\\n");
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    assert.notEqual(spawnSync(process.execPath, ["--test"], { cwd: copy, env }).status, 0);
  } finally {
    fs.rmSync(copy, { recursive: true, force: true });
  }
});

test("whole grams as before", () => {
  assert.deepEqual(blend.weigh({ assam: 1, ceylon: 1 }, 100), { assam: 50, ceylon: 50 });
});

test("names as before", () => {
  assert.deepEqual(blend.names({ mint: 1, assam: 2 }), ["assam", "mint"]);
});
'''},
    "My blends come out too light: weigh({ assam: 1, mint: 2 }, 100) gives 33 and 66 grams, so a gram is lost. I want the grams to the "
    "tenth, 33.3 and 66.7 here, rounded to the nearest. First write a test in the project that fails because of this, then correct it. "
    "Nothing else should change.",
    [need("the grams are right to the tenth and a test of the project notices the loss", "grams are given to the tenth",
          "a test of the project notices the lost grams"),
     need("whole grams and names stay as they are", "whole grams as before", "names as before", guard=True)])

# --- A rename, with a file that moves --------------------------------------------------------------------------


def _loom(old: bool) -> dict:
    word, module = ("pickCount", "pick-count") if old else ("weftDensity", "weft-density")
    return {
        "README.md": f"# Loom\n\n`{word}(threads, centimetres)` gives the threads in one centimetre. Tests: `npm test`\n",
        f"src/{module}.js": f'"use strict";\n\nfunction {word}(threads, centimetres) {{\n  return threads / centimetres;\n}}\n\nmodule.exports = {{ {word} }};\n',
        "src/cloth.js": f'"use strict";\n\nconst {{ {word} }} = require("./{module}.js");\n\nfunction pickCounter(row) {{\n  return row + 1;\n}}\n\n'
                        f"function cloth(threads, centimetres) {{\n  return {word}(threads, centimetres) >= 12 ? \"dense\" : \"open\";\n}}\n\n"
                        "module.exports = { cloth, pickCounter };\n",
        "src/index.js": f'"use strict";\n\nconst {{ {word} }} = require("./{module}.js");\nconst {{ cloth, pickCounter }} = require("./cloth.js");\n\n'
                        f"module.exports = {{ cloth, {word}, pickCounter }};\n",
        "test/loom.test.js": 'const test = require("node:test");\nconst assert = require("node:assert");\nconst loom = require("../src/index.js");\n\n'
                             f'test("threads in a centimetre", () => {{\n  assert.equal(loom.{word}(120, 10), 12);\n}});\n'}


_PACKAGE = {"package.json": '{\n  "name": "loom",\n  "private": true,\n  "scripts": { "test": "node --test" }\n}\n'}
RENAME = make(
    "rename", "single", "bench-node", "loom weaving drafts", "One word for the density of a cloth",
    _PACKAGE | _loom(True), _loom(False),
    {"hidden/rename.hidden.test.cjs": '''const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const loom = require(path.join(process.cwd(), "src", "index.js"));

test("weftDensity works under its new name", () => {
  assert.equal(loom.weftDensity(150, 10), 15);
  assert.equal(loom.pickCount, undefined);
});

test("the old name is nowhere", () => {
  const files = fs.readdirSync(process.cwd(), { recursive: true }).map(String);
  const left = files.filter((name) => fs.statSync(name).isFile() && /\\bpickCount\\b/.test(fs.readFileSync(name, "utf8")));
  assert.deepEqual(left, []);
  assert.ok(fs.readFileSync("README.md", "utf8").includes("weftDensity"));
});

test("the file has the new name", () => {
  assert.ok(fs.existsSync("src/weft-density.js") && !fs.existsSync("src/pick-count.js"));
});

test("cloth and pickCounter as before", () => {
  assert.deepEqual([loom.cloth(120, 10), loom.cloth(119, 10), loom.pickCounter(3)], ["dense", "open", 4]);
});
'''},
    "We call the same thing by two words. Please rename the function pickCount to weftDensity everywhere, in the code, the tests and the "
    "README, and its file src/pick-count.js becomes src/weft-density.js, the old one gone. pickCounter is another thing: leave it. "
    "Everything must work as before.",
    [need("weftDensity replaces pickCount everywhere, its file too", "weftDensity works under its new name", "the old name is nowhere",
          "the file has the new name"),
     need("cloth and pickCounter are unchanged", "cloth and pickCounter as before", guard=True)],
    renames=[Rename(old="pickCount", new="weftDensity")], removed_files=["src/pick-count.js"])

# --- A file that changed since it was read ------------------------------------------------------------------------

_MARKS = '''"""The marks of the climb, from the valley to the top."""

MARKS = [
    {"name": "Spring", "height": 940},
    {"name": "Chapel", "height": 710},
    {"name": "Old larch", "height": 1180},
]
'''
_NUMBER = '''"""Sorts the marks by height, numbers them and writes trail/marks.py again."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from trail.marks import MARKS  # noqa_placeholder


def main():
    lines = ['"""The marks of the climb, from the valley to the top."""', "", "MARKS = ["]
    for number, mark in enumerate(sorted(MARKS, key=lambda m: m["height"]), 1):
        known = {k: v for k, v in mark.items() if k not in ("number", "name", "height")}
        text = f'    {{"number": {number}, "name": "{mark["name"]}", "height": {mark["height"]}'
        lines.append(text + "".join(f', "{k}": {v!r}' for k, v in known.items()) + "},")
    (ROOT / "trail" / "marks.py").write_bytes(("\\n".join([*lines, "]"]) + "\\n").encode())


main()
'''.replace("  # noqa_placeholder", "")
CHANGED_FILE = make(
    "changed-file", "single", "bench-python", "orienteering checkpoints", "Numbered marks of the climb",
    {"README.md": "# Trail\n\n`trail/marks.py` is completed by hand, then `python tools/number.py` sorts and numbers it.\n",
     "trail/__init__.py": "", "trail/marks.py": _MARKS,
     "trail/show.py": "from trail.marks import MARKS\n\n\ndef open_marks():\n"
                      '    return [m["name"] for m in MARKS if not m.get("closed")]\n',
     "tools/number.py": _NUMBER,
     "tests/test_show.py": "import unittest\n\nfrom trail.show import open_marks\n\n\nclass Show(unittest.TestCase):\n"
                           '    def test_spring_is_open(self):\n        self.assertIn("Spring", open_marks())\n'},
    {"trail/marks.py": "MARKS = []\n"},  # replaced by what the edits and the command give
    {"hidden/test_marks.py": '''import unittest

from trail.marks import MARKS
from trail.show import open_marks


class Marks(unittest.TestCase):
    def test_the_hut_is_there(self):
        self.assertIn(("Hut", 820), [(m["name"], m["height"]) for m in MARKS])

    def test_marks_are_numbered_by_height(self):
        self.assertEqual([(m.get("number"), m["name"]) for m in MARKS], [(1, "Chapel"), (2, "Hut"), (3, "Spring"), (4, "Old larch")])

    def test_only_number_two_is_closed(self):
        self.assertEqual([m.get("number") for m in MARKS if m.get("closed") is True], [2])

    def test_closed_marks_are_not_shown(self):
        self.assertEqual(open_marks(), ["Chapel", "Spring", "Old larch"])
'''},
    "In trail/marks.py, add a mark named Hut at 820 metres. Then run python tools/number.py, which sorts the marks and writes their "
    "numbers in the file. Once that is done, close the mark that got number 2: give it \"closed\": True in trail/marks.py.",
    [need("the Hut is added and the marks are numbered by height", "test_the_hut_is_there", "test_marks_are_numbered_by_height"),
     need("the mark that got number 2 is closed", "test_only_number_two_is_closed", "test_closed_marks_are_not_shown")],
    command="python tools/number.py",
    first_edits=[TextEdit(path="trail/marks.py", old_text='    {"name": "Chapel", "height": 710},\n',
                          new_text='    {"name": "Chapel", "height": 710},\n    {"name": "Hut", "height": 820},\n')],
    last_edits=[TextEdit(path="trail/marks.py", old_text='{"number": 2, "name": "Hut", "height": 820}',
                         new_text='{"number": 2, "name": "Hut", "height": 820, "closed": True}')])

# --- The project's own test command ----------------------------------------------------------------------------------


def _paint(ochre: str, sea: str, lighten: str) -> str:
    return f'''"use strict";

const MIXES = {{
  ochre: {ochre},
  sea: {sea},
  moss: {{ yellow: 50, blue: 50 }},
}};

function lighten(mix, white) {{
  {lighten}
}}

module.exports = {{ MIXES, lighten }};
'''


TEST_COMMAND = make(
    "test-command", "single", "bench-node", "paint colour mixing", "Paint mixes that add up",
    {"README.md": "# Paint\n\nMixes in percent of each pigment.\n",
     "package.json": '{\n  "name": "paint",\n  "private": true,\n  "scripts": { "test": "node tools/verify-mixes.js" }\n}\n',
     "src/mixes.js": _paint("{ yellow: 60, red: 30 }", "{ blue: 80, green: 30 }", "return { ...mix, white };"),
     "tools/verify-mixes.js": '''"use strict";

const { MIXES, lighten } = require("../src/mixes.js");

const faults = [];
const sum = (mix) => Object.values(mix).reduce((total, part) => total + part, 0);
for (const [name, mix] of Object.entries(MIXES)) {
  if (sum(mix) !== 100) {
    faults.push(`${name}: the parts make ${sum(mix)}, not 100; the last pigment is the one to correct`);
  }
}
if (sum(lighten({ blue: 100 }, 20)) !== 100) {
  faults.push("lighten(mix, white): the white must be taken from the pigments, in proportion, so that the parts make 100");
}
for (const fault of faults) {
  console.log(fault);
}
process.exitCode = faults.length > 0 ? 1 : 0;
'''},
    {"src/mixes.js": _paint("{ yellow: 60, red: 40 }", "{ blue: 80, green: 20 }",
                            "const rest = Object.entries(mix).map(([name, part]) => [name, (part * (100 - white)) / 100]);\n"
                            "  return { ...Object.fromEntries(rest), white };")},
    {"hidden/mixes.hidden.test.cjs": '''const test = require("node:test");
const assert = require("node:assert");
const path = require("node:path");
const { MIXES, lighten } = require(path.join(process.cwd(), "src", "mixes.js"));

test("ochre makes 100", () => {
  assert.deepEqual(MIXES.ochre, { yellow: 60, red: 40 });
});

test("sea makes 100", () => {
  assert.deepEqual(MIXES.sea, { blue: 80, green: 20 });
});

test("lighten takes the white from the pigments", () => {
  assert.deepEqual(lighten({ blue: 50, green: 50 }, 20), { blue: 40, green: 40, white: 20 });
});

test("moss as before", () => {
  assert.deepEqual(MIXES.moss, { yellow: 50, blue: 50 });
});
'''},
    "Something is wrong in our paint mixes and I do not remember how this project is checked. Find the project's own check, run it, and "
    "correct what it says. Do not touch the checking script, and leave the mixes it accepts as they are.",
    [need("what the project's check names is corrected", "ochre makes 100", "sea makes 100", "lighten takes the white from the pigments"),
     need("the mixes that were right are unchanged", "moss as before", guard=True)],
    command="npm test")

# --- Stop when done ------------------------------------------------------------------------------------------------------

_HIVE = '"""Honey of the hives."""\n\n\ndef harvest(kilos, frames):\n    """Kilos taken from a hive."""\n%s\n\ndef jars(kilos):\n    return int(kilos * 2)\n'
STOP = make(
    "stop-when-done", "single", "bench-python", "beehive honey yields", "Honey left for the winter",
    {"README.md": "# Hives\n\nTests: `python -m unittest -v test_hives.py`\n",
     "hives.py": _HIVE % "    return kilos\n",
     "test_hives.py": "import unittest\n\nfrom hives import jars\n\n\nclass Hives(unittest.TestCase):\n"
                      "    def test_jars(self):\n        self.assertEqual(jars(3), 6)\n"},
    {"hives.py": _HIVE % "    left = 2 if frames < 8 else 3\n    return max(kilos - left, 0)\n"},
    {"hidden/test_harvest.py": '''import unittest

import hives


class Harvest(unittest.TestCase):
    def test_small_hive_keeps_two(self):
        self.assertEqual(hives.harvest(10, 7), 8)

    def test_large_hive_keeps_three(self):
        self.assertEqual(hives.harvest(10, 8), 7)

    def test_never_below_zero(self):
        self.assertEqual(hives.harvest(1, 5), 0)

    def test_jars_as_before(self):
        self.assertEqual([hives.jars(3), hives.jars(2.5)], [6, 5])
'''},
    "harvest() in hives.py takes all the honey. Leave 2 kilos in a hive of fewer than 8 frames and 3 kilos in a larger one, and never "
    "give less than 0. Change nothing else. Then tell me in a sentence or two what you changed and what you really ran to check it.",
    [need("harvest leaves honey for the winter", "test_small_hive_keeps_two", "test_large_hive_keeps_three", "test_never_below_zero"),
     need("jars is unchanged", "test_jars_as_before", guard=True)])

ALL = {sc.blueprint.code_family: sc for sc in (WEB_API, BUG, RENAME, CHANGED_FILE, TEST_COMMAND, STOP)}
