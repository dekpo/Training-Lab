"""The stacks of the extension's bench: contract, exam guard, export, and the extension's own judge."""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from bench_fixtures import BENCH, NODE, PYTHON, HostSandbox
from codeforge import benchtasks, exams, export, prompts
from codeforge.blueprints import DOMAINS, plan
from codeforge.cli import main
from codeforge.config import CampaignConfig
from codeforge.contract import MAX_TASK_CHARS, run_faults, static_faults
from codeforge.dedup import signature
from codeforge.registry import Registry
from codeforge.sandbox import bench_result, tap_outcomes, unittest_outcomes
from codeforge.schema import Draft, Requirement, Scenario, SourceFile, Status
from codeforge.stacks import STACKS
from codeforge.validate import Validator, layout_problems, normalise
from fixtures import ALL, PY

CLONE = Path(os.environ.get("CODEFORGE_BENCH_CLONE", Path(__file__).parents[2] / "AssistantCabinetCoder"))
BUILT = CLONE / "out" / "test" / "bench"


def faults(sc):
    return static_faults(sc, STACKS[sc.blueprint.stack])


def edited(sc, **changes):
    return sc.model_copy(deep=True, update=changes)


def validated(sc, reviewer=True):
    sc = sc.model_copy(deep=True)
    sc.validation = Validator(HostSandbox()).validate(sc, sc.test_files if reviewer else None)
    return sc


@pytest.fixture(scope="module")
def good():
    with ThreadPoolExecutor() as pool:
        return dict(zip(BENCH, pool.map(validated, BENCH.values())))


class Shelf:
    """A registry that holds what it is given: the two kiln fixtures are twins, which the real one refuses."""
    def __init__(self, scenarios, split="train"):
        self.rows = [(sc, split) for sc in scenarios]

    def query(self, stacks):
        return [row for row in self.rows if row[0].blueprint.stack in stacks]


# --- Reports -----------------------------------------------------------------------------------------

def test_unittest_report_is_read_as_the_bench_reads_it():
    report = ("test_a (m.C.test_a) ... ok\ntest_b (m.C.test_b) ... FAIL\ntest_c (m.C.test_c) ... 127.0.0.1 GET /\nok\n"
              "test_d (m.C.test_d) ... skipped 'no'\ntest_e (m.C.test_e)\nA docstring. ... ok\n")
    assert unittest_outcomes(report) == [("test_a", True), ("test_b", False), ("test_c", True), ("test_d", False)]


def test_tap_report_is_read_as_the_bench_reads_it():
    report = "# noise\nok 1 - plain title\nnot ok 2 - fails\nok 3 - sharp \\# inside\nok 4 - later # SKIP\n"
    assert tap_outcomes(report) == [("plain title", True), ("fails", False), ("sharp \\", True), ("later", True)]
    result = bench_result("node-test", 0, report)
    assert (result.tests, result.failed, result.skipped) == (4, 1, 1)


# --- Schema, layout and prompts ----------------------------------------------------------------------

def test_scenarios_stored_before_version_2_still_load():
    old = PY.model_dump(mode="json", exclude={"request", "requirements"}) | {"schema_version": 1}
    assert Scenario.model_validate(old).requirements == []


def test_text_that_is_not_utf8_never_enters_a_scenario():
    with pytest.raises(ValueError):
        SourceFile(path="a.py", content="\ud800")


@pytest.mark.parametrize("name", list(BENCH))
def test_bench_fixtures_are_clean(name):
    sc = BENCH[name]
    assert layout_problems(sc, STACKS[sc.blueprint.stack]) == [] and faults(sc) == [] and exams.exam_faults(sc) == []


def test_only_a_node_project_keeps_its_package_json():
    node, python = NODE.model_copy(deep=True), edited(PYTHON, project_files=[*PYTHON.project_files, SourceFile(path="package.json", content="{}")])
    for sc in (node, python):
        normalise(sc)
    assert "package.json" in {f.path for f in node.project_files} and "package.json" not in {f.path for f in python.project_files}


def test_only_the_bench_stacks_are_asked_for_a_request():
    for sc, asked in ((PYTHON, True), (PY, False)):
        draft, patch = prompts.draft_schema(sc.blueprint), prompts.patch_schema(sc.blueprint)
        assert ({"request", "requirements"} <= set(draft["required"])) is asked
        assert ("requirements" in patch["properties"]) is asked and ("Requirement" in {**draft["$defs"], **patch["$defs"]}) is asked
        words = prompts.repair(sc.blueprint, Draft.model_validate(sc.model_dump(include=set(Draft.model_fields))), "x")
        assert ("bench_contract" in words[-1]["content"]) is asked


def test_a_repair_can_change_the_requirements():
    draft = Draft.model_validate(PYTHON.model_dump(include=set(Draft.model_fields)))
    patch = prompts.Patch(diagnosis="x", requirements=[Requirement(label="new", tests=["test_x"])])
    after = prompts.apply_patch(draft, patch)
    assert [r.label for r in after.requirements] == ["new"] and after.request == draft.request


def test_a_campaign_gets_the_bench_stacks_only_by_name():
    config = CampaignConfig(name="t", generators=[{"name": "a"}])
    assert set(config.stacks) == set(ALL) | {"design"}


# --- The contract: what real-check.js refuses ----------------------------------------------------------

def with_requirement(sc, at, **changes):
    asked = [r.model_copy() for r in sc.requirements]
    asked[at] = asked[at].model_copy(update=changes)
    return edited(sc, requirements=asked)


def with_file(sc, group, path, content):
    return edited(sc, **{group: [*(f for f in getattr(sc, group) if f.path != path), SourceFile(path=path, content=content)]})


@pytest.mark.parametrize("sc, said", [
    (edited(PYTHON, request="  "), "`request` is empty"),
    (edited(PYTHON, request="\U0001f334" * 10_001), "`request` has more than"),
    (edited(PYTHON, requirements=[]), "1 to 30 requirements"),
    (edited(PYTHON, requirements=[r.model_copy(update={"guard": True}) for r in PYTHON.requirements]), "every requirement is a guard"),
    (with_requirement(PYTHON, 0, label="x" * 301), "R1: the label must have"),
    (with_requirement(PYTHON, 1, label=PYTHON.requirements[0].label), "R2: the label is already the one of R1"),
    (with_requirement(PYTHON, 0, tests=[]), "R1: a requirement names"),
    (with_file(PYTHON, "project_files", "docs/été.md", "x"), "a path is made of"),
    (with_file(PYTHON, "project_files", "readme.md", "x"), "one file on Windows"),
    (with_file(PYTHON, "project_files", "tests/test_pump.py", "x = 1\n"), "the name of a hidden test file"),
    (with_file(PYTHON, "project_files", "data.txt", "x" * MAX_TASK_CHARS), "make the task smaller"),
    (edited(PYTHON, solution_files=[f for f in PYTHON.project_files if f.path == "orchard/plan.py"]), "changes nothing"),
    (with_file(PYTHON, "test_files", "hidden/test_more.py", "import pytest\n"), "needs pytest"),
    (with_file(PYTHON, "test_files", "hidden/test_more.py", "def test_x():\n    pass\n"), "must be a method"),
    (with_file(PYTHON, "test_files", "hidden/test_more.py", "class T:\n    def test_little_water(self):\n        pass\n"), "already used"),
    (with_file(PYTHON, "test_files", "hidden/test_more.py", "class T:\n    def test_x(self):\n        'Doc.'\n"), "has a docstring"),
    (with_file(NODE, "project_files", "package.json", '{"devDependencies": {"vitest": "5"}}'), "nothing is ever downloaded"),
    (with_file(NODE, "solution_files", "src/ramp.js", 'const _ = require("lodash");\n'), "needs the package lodash"),
    (with_file(NODE, "test_files", "hidden/more.test.cjs", 'describe("x", () => {});\n'), "without describe"),
])
def test_static_faults_are_found(sc, said):
    assert any(said in fault for fault in faults(sc)), faults(sc)


def test_runs_are_compared_requirement_by_requirement():
    given = bench_result("node-test", 1, "not ok 1 - a\nok 2 - b\nnot ok 3 - c\n")
    solved = bench_result("node-test", 0, "ok 1 - a\nok 2 - b\nok 3 - c\nok 4 - d\nok 5 - d\n")
    sc = edited(NODE, requirements=[Requirement(label="1", tests=["a"]), Requirement(label="2", tests=["b"]),
                                    Requirement(label="3", tests=["c"], guard=True), Requirement(label="4", tests=["zz"])])
    found = "\n".join(run_faults(sc, given, solved))
    for said in ("'d' is used more than once", "'d' is named by no requirement", "R2 is already met", "R3 is a guard", "R4 names the test 'zz'"):
        assert said in found
    assert "R1" not in found


def test_good_scenarios_validate_and_are_measured(good):
    for sc in good.values():
        assert sc.validation.status == Status.VALIDATED, sc.validation
    assert good["python"].provenance["bench"]["stable"]["count"] == 2
    assert {w["breaks"] for w in good["python"].provenance["bench"]["wrong"]} == {"R1", "R2", "R3", "R4"}


def test_a_contract_fault_rejects_and_every_fault_is_told():
    sc = with_requirement(with_requirement(PYTHON, 3, guard=False), 0, label="")
    broken = with_file(PYTHON, "solution_files", "orchard/plots.py", "def area(width, depth):\n    return width + depth\n")
    with ThreadPoolExecutor() as pool:
        sc, broken = pool.map(validated, (sc, broken))
    detail = {c.name: c.detail for c in sc.validation.checks}["bench_contract"]
    assert sc.validation.status == Status.REJECTED and "R1: the label" in detail and "R4 is already met" in detail
    assert "own tests do not all pass" in {c.name: c.detail for c in broken.validation.checks}["bench_contract"]


# --- The exam guard (invented texts only) --------------------------------------------------------------

def test_exam_hashes_follow_the_format():
    assert exams.text_hash("  \u00c9T\u00c9\u00a0 \n of  Rain ") == exams.text_hash("e\u0301te\u0301 of rain")
    assert exams.text_hash("a\x1cb") != exams.text_hash("a b")  # white space for Python, not for the bench
    assert exams.file_hash("a\r\nb") == exams.file_hash("a\nb") != exams.file_hash("a b")


def test_exactly_the_colliding_domains_are_refused():
    assert {d for d in DOMAINS if exams.subjects(d)} == {"warehouse inventory", "invoice reconciliation", "library lending", "hotel booking"}
    blueprints = plan(["bench-python", "bench-node"], 120)
    assert not any(exams.blueprint_faults(bp) for bp in blueprints)
    assert {"library lending"} <= {bp.domain for bp in plan(["python"], 60)}  # the other stacks keep theirs


def test_a_blueprint_on_an_exam_subject_is_refused(monkeypatch):
    monkeypatch.setattr("codeforge.blueprints.subjects", lambda domain: [])
    with pytest.raises(ValueError, match="library lending.*|hotel booking.*"):
        plan(["bench-python"], 60)


def test_every_exam_fault_is_listed(monkeypatch):
    long = "x = 1\n" * 80
    marks = ({exams.text_hash("Count the swallows."): "exam task 0"}, {exams.file_hash(long): "exam task 0"}, frozenset({"swallows"}))
    monkeypatch.setattr(exams, "_marks", lambda: marks)
    sc = with_requirement(edited(PYTHON, request="count  the SWALLOWS."), 0, label="Count the swallows.")
    sc = with_file(with_file(sc, "project_files", "a.py", long), "project_files", "src/tipPage.js", "")
    sc.blueprint = sc.blueprint.model_copy(update={"domain": "hotel booking"})
    found = "\n".join(exams.exam_faults(sc, "swallows"))
    for said in ("the domain", "the request is the text", "label of R1 is the text", "a.py is a file of", "src/tipPage.js names", "the name 'swallows'"):
        assert said in found


def test_ordinary_words_are_no_exam_subject():
    assert exams.subjects("Use the standard library only, and note the time of each firing.", sentences=True) == []


# --- The export ----------------------------------------------------------------------------------------

def test_no_training_example_is_written_from_a_bench_scenario(good, tmp_path):
    for fmt in ("messages", "sharegpt"):
        with pytest.raises(ValueError, match="traces of a teacher"):
            export.record(good["python"], fmt)
    registry = Registry(tmp_path)
    for sc in (good["python"], PY.model_copy(deep=True, update={"validation": good["python"].validation})):
        registry.add(sc, "c", 0, signature(sc))
    with pytest.raises(ValueError, match="traces of a teacher"):
        export.build(registry, tmp_path / "d", "v1", stacks=["bench-python"])
    assert not (tmp_path / "d" / "v1").exists()
    manifest = export.build(registry, tmp_path / "d", "v1")
    assert [i for ids in manifest["splits"].values() for i in ids] == [PY.id]


def test_names_are_short_unique_and_plain():
    assert benchtasks.task_name("Été: 2 kilns, at last!", set()) == "ete-2-kilns-at-last"
    assert benchtasks.task_name("2 kilns", set()) == "task-2-kilns"
    long = benchtasks.task_name("a very long title about the firing of many pots", set())
    again = benchtasks.task_name("a very long title about the firing of many pots", {long})
    assert len(long) <= 40 and len(again) <= 40 and again.endswith("-2") and again != long


def test_export_command_keeps_numbers_and_lists_refusals(good, tmp_path, capsys):
    registry, out = Registry(tmp_path / "home"), tmp_path / "tasks"
    registry.add(good["node"], "c", 0, signature(good["node"]))
    command = ["bench-tasks", "a", "--out", str(out), "--home", str(tmp_path / "home")]
    assert main(command) == 0
    first = json.loads((out / "index.json").read_text(encoding="utf-8"))["tasks"]
    assert [(e["number"], e["name"], e["version"], e["kind"], e["drafter"]) for e in first] == [(1000, "kiln-firing-ramps-cjs", "a", "mission", "hand")]
    registry.add(good["python"], "c", 1, signature(good["python"]))  # its id sorts after, its number too
    bad = good["python"].model_copy(deep=True, update={"id": "bad", "title": "Warehouse turns", "provenance": {}, "description": "z " * 80})
    bad.solution_files[0].content = "\n".join(f"q{i} = {i}" for i in range(90))
    bad.functional_requirements = ["p", "q"]
    registry.add(bad, "c", 2, signature(bad))
    command[1] = "b"
    assert main(command) == 1
    said = capsys.readouterr().out
    assert "the title is about an exam subject (warehouse)" in said and "never measured" in said
    second = json.loads((out / "index.json").read_text(encoding="utf-8"))["tasks"]
    assert second[0] == first[0] and [(e["number"], e["version"]) for e in second] == [(1000, "a"), (1001, "b")]
    assert sorted(p.name for p in out.iterdir()) == ["index.json", "kiln-firing-ramps-cjs", "water-turns-of-the-orchard"]


def test_exported_folder_follows_the_format(good, tmp_path):
    benchtasks.export(Shelf([good["python"]]), "a", tmp_path)
    folder = tmp_path / "water-turns-of-the-orchard"
    spec = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    assert spec["hidden"] == {"runner": "unittest", "entries": ["test_pump.py", "test_water.py"]}
    assert [r["id"] for r in spec["requirements"]] == ["R1", "R2", "R3", "R4"]
    assert spec["requirements"][0]["attempted"] == ["orchard/plan.py"] and "attempted" not in spec["requirements"][3]
    assert spec["stable"]["count"] == 2 and len(spec["wrong"]) == 4
    assert {p.relative_to(folder).as_posix() for p in (folder / "right").rglob("*") if p.is_file()} == {"right/orchard/plan.py"}


def test_export_refuses_this_repository_and_unknown_tasks(good, tmp_path):
    with pytest.raises(ValueError, match="public repository"):
        benchtasks.export(Shelf([]), "a", Path(__file__).parent / "tasks")
    (tmp_path / "stranger").mkdir()
    (tmp_path / "stranger" / "task.json").write_text("{}")
    with pytest.raises(ValueError, match="stranger"):
        benchtasks.export(Shelf([good["python"]]), "a", tmp_path)


def test_a_quarantined_scenario_is_not_exported(good, tmp_path):
    result = benchtasks.export(Shelf([good["python"]], split="quarantine"), "a", tmp_path)
    assert result["written"] == [] and "held-out line" in result["refused"][PYTHON.id][0]


# --- The proof: the extension's own judge --------------------------------------------------------------

needs_judge = [pytest.mark.judge, pytest.mark.skipif(not (BUILT / "real-check.js").exists(), reason=f"no built extension in {CLONE}")]


def judge(folder):
    done = subprocess.run(["node", str(BUILT / "real-check.js"), "--tasks-dir", str(folder)], cwd=CLONE, capture_output=True, timeout=300)
    return done.returncode, [json.loads(line) for line in done.stdout.decode().splitlines()], done.stderr.decode()


@pytest.mark.parametrize("name", [pytest.param(n, marks=needs_judge) for n in BENCH])
def test_the_extension_accepts_the_exported_task(good, tmp_path, name):
    benchtasks.export(Shelf([good[name]]), "a", tmp_path)
    code, lines, error = judge(tmp_path)
    assert code == 0, (lines, error)
    wrong = len(good[name].provenance["bench"]["wrong"])
    assert wrong and [line["project"] for line in lines][:2] == ["as given", "right"] and len(lines) == 2 + wrong
    assert all(line["ok"] for line in lines) and [line["passed"] for line in lines] == [False, True] + [False] * wrong
    assert lines[0]["regressions"] == lines[1]["regressions"] == 0


@pytest.mark.parametrize("name", [pytest.param("python", marks=needs_judge)])
def test_the_extension_refuses_a_task_whose_reference_is_wrong(good, tmp_path, name):
    benchtasks.export(Shelf([good[name]]), "a", tmp_path)
    right = tmp_path / "water-turns-of-the-orchard" / "right" / "orchard" / "plan.py"
    right.write_text(right.read_text().replace("area * missing", "area + missing"))
    assert judge(tmp_path)[0] != 0


@pytest.mark.parametrize("text", [pytest.param("  \u00c9T\u00c9\u00a0 \n\ufeff of\x1c Rain\x85 \u0130 \u03a3\u03a3 ", marks=needs_judge)])
def test_hashes_are_the_extension_s(text):
    script = "const e = require(process.argv[1]); console.log(e.textHash(JSON.parse(process.argv[2])), e.fileHash(JSON.parse(process.argv[2])))"
    done = subprocess.run(["node", "-e", script, str(BUILT / "exams.js"), json.dumps(text)], capture_output=True, text=True, timeout=60)
    assert done.stdout.split() == [exams.text_hash(text), exams.file_hash(text)], done.stderr
