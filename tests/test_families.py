"""The six families of the code range: shares, subjects, prompts, what each draft must prove, and the extension's judge."""
import json
import os
import shutil
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from codeforge import benchtasks, exams, families, prompts
from codeforge.config import CampaignConfig
from codeforge.contract import static_faults as contract_faults
from codeforge.dedup import signature
from codeforge.engine import Engine
from codeforge.families import FAMILIES, HELD_OUT_SUBJECTS, MISSION, ROUNDS, SINGLE, TRAINING_SUBJECTS, Round, plan_round
from codeforge.familychecks import accepted_command, play, static_faults
from codeforge.registry import Registry
from codeforge.schema import Draft, Rename, Status, TextEdit
from codeforge.stacks import STACKS
from codeforge.validate import Validator, layout_problems
from family_fixtures import ALL, BUG, CHANGED_FILE, RENAME, STOP, TEST_COMMAND, WEB_API, PlayingSandbox
from test_bench_tasks import BUILT, CLONE, Shelf, edited, judge, needs_judge, with_file

BOTH = ["bench-python", "bench-node"]
FIRST, LAST = CHANGED_FILE.first_edits[0], CHANGED_FILE.last_edits[0]


def validated(sc):
    sc, validator = sc.model_copy(deep=True), Validator(PlayingSandbox())
    validator.tidy(sc)
    sc.validation = validator.validate(sc, sc.test_files)
    return sc


def faults_of(sc):
    return {c.name: c.detail for c in sc.validation.checks}.get("bench_contract", "")


def content(sc, path):
    return next(f.content for f in [*sc.project_files, *sc.test_files] if f.path == path)


@pytest.fixture(scope="module")
def good():
    with ThreadPoolExecutor() as pool:
        return dict(zip(ALL, pool.map(validated, ALL.values())))


# --- Shares, subjects, plan ------------------------------------------------------------------------------

def test_round_a_has_the_shares_written_before_it():
    shares = ROUNDS["a"].shares
    count = lambda test: sum(n for cell, n in shares.items() if test(*cell))
    assert count(lambda *_: True) == 120
    assert {family: count(lambda f, k, h: f == family) for family in FAMILIES} == dict.fromkeys(FAMILIES, 20)
    assert count(lambda f, k, h: k == MISSION) == 44 and count(lambda f, k, h: h) == 20
    assert all(count(lambda f, k, h: h and f == family) in (3, 4) for family in FAMILIES)
    assert count(lambda f, k, h: h and k == MISSION) * 3 >= 20


def test_a_subject_has_one_side_and_is_no_exam_s():
    everything = [*HELD_OUT_SUBJECTS, *TRAINING_SUBJECTS]
    assert len(set(everything)) == len(everything)  # so none is on both sides
    assert not [s for s in everything if exams.subjects(s) or exams.subjects(s, sentences=True)]


def test_a_round_s_plan_is_stable_and_diverse():
    plan = plan_round("a", 5, BOTH)
    assert plan == plan_round("a", 5, BOTH) != plan_round("a", 6, BOTH)
    drafts = [(slot, bp) for cell in plan.values() for slot, bp in cell]
    assert sorted(slot for slot, _ in drafts) == list(range(360))
    assert all(bp.held_out is (bp.domain in HELD_OUT_SUBJECTS) for _, bp in drafts)
    assert max(Counter((bp.code_family, bp.domain) for _, bp in drafts).values()) == 1  # no family meets a subject twice
    first = Counter(bp.stack for cell, rows in plan.items() for _, bp in rows[:ROUNDS["a"].shares[cell]])
    assert first == {"bench-python": 60, "bench-node": 60}


def test_a_round_names_the_bench_stacks():
    with pytest.raises(ValueError, match="names its stacks"):
        CampaignConfig(name="t", round="a", generators=[{"name": "a"}])
    with pytest.raises(ValueError, match="unknown round"):
        CampaignConfig(name="t", round="z", stacks=BOTH, generators=[{"name": "a"}])


def test_a_subject_never_changes_side(tmp_path):
    registry = Registry(tmp_path)
    first, other = STOP.model_copy(deep=True), BUG.model_copy(deep=True)
    for sc, held in ((first, True), (other, False)):
        sc.validation.status = Status.VALIDATED
        sc.blueprint = sc.blueprint.model_copy(update={"domain": "tide tables", "held_out": held})
    assert registry.add(first, "c", 0, signature(first)) == "validation"
    assert registry.add(other, "c", 1, signature(other)) == "quarantine"
    assert registry.accepted("c") == {("stop-when-done", SINGLE, True): 1}


# --- Prompts ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("family", list(FAMILIES))
def test_each_family_is_asked_in_the_bench_s_terms(family):
    sc, about = ALL[family], FAMILIES[family]
    extra = {name for other in FAMILIES.values() for name in other.fields} - set(about.fields)
    for schema in (prompts.draft_schema(sc.blueprint), prompts.patch_schema(sc.blueprint)):
        assert set(about.fields) <= set(schema["properties"]) and not extra & set(schema["properties"])
        assert ("solution_files" in schema["properties"]) is not about.played
    asked = prompts.generation(sc.blueprint)[-1]["content"]
    for said in (about.given, about.asks, about.checks, about.reference, sc.blueprint.domain, STACKS[sc.blueprint.stack].rules):
        assert said in asked
    assert ("solution_files holds" in asked) is not about.played
    for kind, text in ((MISSION, about.mission), (SINGLE, about.single)):
        words = prompts.generation(sc.blueprint.model_copy(update={"kind": kind}))[-1]["content"]
        assert text in words and ("a mission of 4 to 6" in words) is (kind == MISSION)


@pytest.mark.parametrize("family", list(FAMILIES))
def test_the_reviewer_has_what_the_agent_has(family):
    sc = edited(ALL[family], description="SECRET " * 20, interface="SECRET interface", solution_explanation="SECRET " * 10)
    asked = prompts.review(sc)[-1]["content"]
    assert json.dumps(sc.request)[1:-1] in asked and all(json.dumps(r.label)[1:-1] in asked for r in sc.requirements)
    assert "SECRET" not in asked and not any(t in asked for r in sc.requirements for t in r.tests)
    assert ("hidden/test_independent.py" in asked) is (sc.blueprint.stack == "bench-python")


def test_a_played_draft_has_no_written_reference():
    answer = CHANGED_FILE.model_dump(include=set(Draft.model_fields) - {"solution_files"})
    draft = prompts.read_draft(CHANGED_FILE.blueprint, answer)
    assert draft.solution_files == draft.project_files
    after = prompts.apply_patch(draft, prompts.Patch(diagnosis="x", command="python tools/other.py", last_edits=[FIRST]))
    assert after.command == "python tools/other.py" and after.last_edits == [FIRST] and after.first_edits == [FIRST]


# --- What a draft must prove --------------------------------------------------------------------------------

@pytest.mark.parametrize("family", list(FAMILIES))
def test_family_fixtures_validate(good, family):
    sc = good[family]
    assert sc.validation.status == Status.VALIDATED, sc.validation
    assert layout_problems(sc, STACKS[sc.blueprint.stack]) == [] and exams.exam_faults(sc) == []
    assert contract_faults(sc, STACKS[sc.blueprint.stack]) == static_faults(sc) == []


PACKAGE = content(TEST_COMMAND, "package.json")


@pytest.mark.parametrize("sc, said", [
    (edited(WEB_API, requirements=WEB_API.requirements[:3]), "a mission has 4 to 6 requirements"),
    (edited(STOP, requirements=[*STOP.requirements, STOP.requirements[0]]), "a single task has 1 or 2"),
    (edited(STOP, request=STOP.request + " This is R1."), "requirement ids"),
    (edited(STOP, request=STOP.request + " Make test_never_below_zero pass."), "names hidden tests"),
    (edited(STOP, title="Hotel bookings"), "an exam subject"),
    (with_file(STOP, "test_files", "hidden/test_x.py", "import tempfile\nx = tempfile.mkdtemp()\n"), "system's temporary folder"),
    (with_file(BUG, "test_files", "hidden/x.test.cjs", "const x = require('os').tmpdir();\n"), "system's temporary folder"),
    (edited(STOP, project_files=[f for f in STOP.project_files if f.path != "test_hives.py"]), "no test of its own"),
    (with_file(STOP, "project_files", "data.txt", "x" * 8_000), "very small"),
    (with_file(with_file(STOP, "solution_files", "a.py", "a = 1\n"), "solution_files", "b.py", "b = 1\n"), "changes 3 files"),
    (edited(WEB_API, project_files=[f for f in WEB_API.project_files if f.path != "river/api.py"]), "is no HTTP API"),
    (edited(WEB_API, test_files=STOP.test_files), "no hidden test sends"),
    (edited(BUG, solution_files=BUG.solution_files[:1]), "adds no test to the project's own"),
    (edited(BUG, solution_files=BUG.solution_files[1:]), "corrects no code file"),
    (edited(RENAME, renames=[]), "`renames` is empty"),
    (edited(RENAME, renames=[Rename(old="pickCount", new="threadDensity")]), "the request does not name 'threadDensity'"),
    (edited(RENAME, solution_files=[f for f in RENAME.solution_files if f.path != "README.md"]), "leaves the old name 'pickCount' in ['README.md']"),
    (edited(RENAME, project_files=[f for f in RENAME.project_files if f.path != "README.md"]), "and in a document"),
    (edited(CHANGED_FILE, command="make number"), "which the user's editor refuses"),
    (edited(CHANGED_FILE, command="python tools/none.py"), "not in the project"),
    (edited(CHANGED_FILE, request="Number the marks."), "does not ask to run"),
    (edited(CHANGED_FILE, last_edits=[]), "`last_edits` is empty"),
    (edited(TEST_COMMAND, request=TEST_COMMAND.request + " It is npm test."), "must be looked for"),
    (edited(TEST_COMMAND, command="node tools/verify-mixes.js",
            project_files=[f for f in TEST_COMMAND.project_files if f.path != "package.json"]), "no file of the project tells"),
    (edited(TEST_COMMAND, command="node --test"), "needs no looking for"),
    (with_file(TEST_COMMAND, "project_files", "package.json", PACKAGE.replace("node tools/verify-mixes.js", "node --test")), "must start a script"),
    (with_file(TEST_COMMAND, "solution_files", "tools/verify-mixes.js", "\n"), "changes what checks the project"),
])
def test_static_family_faults_are_found(sc, said):
    assert any(said in fault for fault in static_faults(sc)), static_faults(sc)


def test_a_removed_file_is_the_project_s():
    faults = contract_faults(edited(RENAME, removed_files=["src/none.js", "src/cloth.js"]), STACKS["bench-node"])
    assert "removed_files names src/none.js, which is not in project_files" in faults
    assert "src/cloth.js is in removed_files and in solution_files" in faults


def _lazy_bug():
    """The reference's new test passes on the code as given, and the hidden tests do not see it."""
    own = BUG.solution_files[1].content.replace("{ assam: 33.3, mint: 66.7 }", "weigh({ assam: 1, mint: 2 }, 100)")
    path = BUG.test_files[0].path
    hidden = content(BUG, path).replace("assert.notEqual(spawnSync", "assert.ok(spawnSync").replace("env }).status, 0)", "env }))")
    return with_file(with_file(BUG, "solution_files", "test/blend.test.js", own), "test_files", path, hidden)


def test_work_that_is_not_the_family_s_is_refused():
    path = RENAME.test_files[0].path
    careless = with_file(RENAME, "test_files", path, content(RENAME, path)
                         .replace('.map(String);', '.map(String).filter((name) => name !== "README.md");')
                         .replace('  assert.ok(fs.readFileSync("README.md", "utf8").includes("weftDensity"));\n', ""))
    silent = with_file(TEST_COMMAND, "project_files", "tools/verify-mixes.js",
                       content(TEST_COMMAND, "tools/verify-mixes.js").replace("? 1 : 0", "? 0 : 0"))
    broken = edited(CHANGED_FILE, last_edits=[TextEdit(path="trail/marks.py", old_text="Cairn", new_text="Hut")])
    with ThreadPoolExecutor() as pool:
        lazy, careless, silent, broken = pool.map(validated, (_lazy_bug(), careless, silent, broken))
    assert "do not notice the bug" in faults_of(lazy) and "unfinished work: the bug fixed, no test added" in faults_of(lazy)
    assert "unfinished work: the old name left in the documents" in faults_of(careless)
    assert "must fail and say why; it ends with code 0" in faults_of(silent)
    assert "last_edits[1]: old_text is found 0 times" in faults_of(broken) and '"number": 2' in faults_of(broken)
    assert {sc.validation.status for sc in (lazy, careless, silent, broken)} == {Status.REJECTED}


def test_an_edit_that_an_old_reading_allows_is_refused():
    script = content(CHANGED_FILE, "tools/number.py")
    emptied = script.replace('("\\n".join([*lines, "]"]) + "\\n")', '""')
    assert emptied != script
    cases = {
        "was already in the file before": edited(CHANGED_FILE, last_edits=[TextEdit(path="trail/marks.py", old_text='"Spring"', new_text='"Source"')]),
        "rewrites no file that the first edits changed": with_file(CHANGED_FILE, "project_files", "tools/number.py", 'print("nothing")\n'),
        "ends with code 1": with_file(CHANGED_FILE, "project_files", "tools/number.py", "raise SystemExit(1)\n"),
        "empties or removes ['trail/marks.py']": with_file(CHANGED_FILE, "project_files", "tools/number.py", emptied),
    }
    for said, sc in cases.items():
        found = play(sc, STACKS["bench-python"], PlayingSandbox()).faults
        assert any(said in fault for fault in found), (said, found)


COMMANDS = {
    "npm test": True, "node --test": True, "node --test checks/a.js": True, "node tools/check.js": True, "node ./tools/check.mjs": True,
    "python tools/verify.py": True, "python -m unittest discover -s checks -p check_*.py": True, "python -m unittest -v tests/test_a.py": True,
    "make test": False, "npm run check": False, "npm test -- --all": False, "node tools/check.js --all": False, "python tools/verify.py all": False,
    "python ../x.py": False, "python /x.py": False, "python -c pass": False, "npm test && rm x": False, "": False,
}


def test_only_the_commands_a_user_accepts_are_used():
    assert {command: accepted_command(command) for command in COMMANDS} == COMMANDS


# --- A round, with a scripted provider -----------------------------------------------------------------------

class Script:
    """Answers each family with its fixture, as a drafter would, and the reviewer with the same tests."""
    def __init__(self):
        self.drafted, self.reviewed = [], 0

    def chat(self, model, messages, schema, seed):
        asked = messages[-1]["content"]
        if model.name == "b":
            self.reviewed += 1
            sc = next(sc for sc in ALL.values() if json.dumps(sc.request)[1:-1] in asked)
            return json.dumps({"test_files": [f.model_dump() for f in sc.test_files]})
        sc = next(ALL[name] for name, about in FAMILIES.items() if about.title in asked)
        self.drafted.append(sc.blueprint.code_family)
        return json.dumps(sc.model_dump(include=set(schema["properties"])))


class Quick(Validator):
    """The gates are proved above: here a draft is accepted once it is played."""
    def validate(self, sc, independent_tests=None):
        assert independent_tests
        sc.validation.status = Status.VALIDATED
        return sc.validation


def round_of(monkeypatch, tmp_path, name, shares, waves=3, **settings):
    monkeypatch.setitem(families.ROUNDS, "t", Round(shares, waves))
    config = CampaignConfig(name=name, round="t", stacks=BOTH, generators=[{"name": "a"}], reviewer={"name": "b"}, workers=1,
                            max_attempts=1, home=str(tmp_path), **settings)
    return Engine(config, Script(), Quick(PlayingSandbox()), Registry(tmp_path), echo=lambda _: None)


def test_a_round_stops_at_its_shares_and_resumes(monkeypatch, tmp_path):
    shares = {("changed-file", SINGLE, False): 1, ("stop-when-done", SINGLE, True): 1, ("rename", SINGLE, False): 1}
    engine = round_of(monkeypatch, tmp_path, "one", shares, count=2)  # at most two drafts a run
    assert engine.run() == {"validated": 2} and engine.run() == {"validated": 1}
    assert sorted(engine.provider.drafted) == ["changed-file", "rename", "stop-when-done"] and engine.provider.reviewed == 3
    assert engine.run() == {} and len(engine.provider.drafted) == 3
    assert engine.registry.accepted("one") == shares
    played = next(sc for sc, _ in engine.registry.query() if sc.blueprint.code_family == "changed-file")
    assert [f.path for f in played.solution_files] == ["trail/marks.py"] and '"closed": True' in played.solution_files[0].content
    assert {split for sc, split in engine.registry.query() if sc.blueprint.held_out} == {"validation"}


def test_a_cell_is_never_filled_with_copies_nor_from_an_earlier_round(monkeypatch, tmp_path):
    cell = ("stop-when-done", SINGLE, False)
    first = round_of(monkeypatch, tmp_path, "one", {cell: 2}, waves=2)
    assert first.run() == {"validated": 1, "duplicate": 3}  # the share is two, its four drafts are spent
    assert json.loads(first.log_path.read_text().splitlines()[-1])["missing"] == {"stop-when-done|single|False": 1}
    later = round_of(monkeypatch, tmp_path, "two", {cell: 1}, waves=2)
    assert later.run() == {"duplicate": 2} and later.registry.accepted("two") == {}


# --- The export, and the extension's own judge ----------------------------------------------------------------

def test_the_index_and_the_folder_hold_the_family_s_facts(good, tmp_path):
    benchtasks.export(Shelf([good["rename"]], split="validation"), "a", tmp_path)
    entry = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))["tasks"][0]
    assert (entry["family"], entry["kind"], entry["held_out"]) == ("rename", "single", True)
    folder = tmp_path / entry["name"]
    spec = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    assert spec["right"] == {"remove": ["src/pick-count.js"]} and "src/pick-count.js" in spec["requirements"][0]["attempted"]
    assert not (folder / "right" / "src" / "pick-count.js").exists() and (folder / "project" / "src" / "pick-count.js").exists()
    assert {w["breaks"]: w["remove"] for w in spec["wrong"]} == {"R1": ["src/pick-count.js"], "R2": ["src/pick-count.js"]}


@pytest.mark.parametrize("family", [pytest.param(name, marks=needs_judge) for name in FAMILIES])
def test_the_extension_accepts_each_family(good, tmp_path, family):
    result = benchtasks.export(Shelf([good[family]]), "a", tmp_path)
    assert result["refused"] == {}
    code, lines, error = judge(tmp_path)
    assert code == 0 and len(lines) == 2 + len(good[family].provenance["bench"]["wrong"]) > 2, (lines, error)
    assert all(line["ok"] for line in lines)


def bench_words(command):
    """What the bench's played user runs for a command line, or None when it rejects it."""
    script = "console.log(JSON.stringify(require(process.argv[1]).acceptedCommand(process.argv[2]) ?? null))"
    done = subprocess.run(["node", "-e", script, str(BUILT / "real-tasks.js"), command], capture_output=True, text=True, timeout=60)
    return json.loads(done.stdout)


@pytest.mark.parametrize("command", [pytest.param(c, marks=needs_judge) for c, ok in COMMANDS.items() if ok])
def test_the_bench_s_user_accepts_these_commands(command):
    assert bench_words(command), command


@pytest.mark.parametrize("reads_again", [pytest.param(again, marks=needs_judge) for again in (True, False)])
def test_a_folder_of_plain_files_can_hold_a_file_that_changes(good, tmp_path, reads_again):
    """The proof of family 4, without a model: the bench's own project, its played user's command, its scorer. An agent that
    edits from its first reading fails; one that reads the file again passes."""
    tasks, scratch = tmp_path / "tasks", tmp_path / "scratch"
    scratch.mkdir()
    benchtasks.export(Shelf([good["changed-file"]]), "a", tasks)
    # The bench writes its project in the system's temporary folder: here, in pytest's, which removes it in its turn.
    env = os.environ | dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(scratch))

    def check(*words):
        done = subprocess.run(["node", str(BUILT / "real-check.js"), "--tasks-dir", str(tasks), *words],
                              cwd=CLONE, env=env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0 and done.stdout.strip(), done.stderr
        return done.stdout.strip()

    project = Path(check("--write", "1000"))
    assert project.resolve().is_relative_to(scratch.resolve())
    file = project / "trail" / "marks.py"
    known = file.read_text(encoding="utf-8")
    assert known.count(FIRST.old_text) == 1
    known = known.replace(FIRST.old_text, FIRST.new_text)  # the last text the agent knows
    file.write_bytes(known.encode())
    words = bench_words(CHANGED_FILE.command)
    assert words[0] == "python"
    ran = subprocess.run([shutil.which("python") or shutil.which("python3"), *words[1:]], cwd=project, capture_output=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    if reads_again:
        known = file.read_text(encoding="utf-8")
    assert (LAST.old_text in known) is reads_again  # what must be copied is not in the first reading
    line = LAST.old_text if reads_again else '{"name": "Hut", "height": 820}'
    assert line in known
    now = file.read_text(encoding="utf-8")
    assert now.count(line) == (1 if reads_again else 0)  # the panel refuses an edit whose old text is not there
    file.write_bytes(now.replace(line, LAST.new_text).encode())
    assert json.loads(check("--score", "1000", "--folder", str(project)))["passed"] is reads_again
