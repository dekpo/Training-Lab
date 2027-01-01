"""The bench stacks in the real sandbox: the same verdicts as on the host, and a clean project folder."""
import pytest

from bench_fixtures import BENCH, NODE, PYTHON, HostSandbox
from codeforge.schema import SourceFile, Status
from codeforge.stacks import STACKS
from codeforge.validate import Validator, files_dict

pytestmark = pytest.mark.docker
validator = Validator()


@pytest.fixture(autouse=True)
def require_sandbox():
    if not validator.sandbox.available("codeforge/python:1") or not validator.sandbox.available("codeforge/node:1"):
        pytest.skip("sandbox not running (scripts/up.sh, scripts/build-images.sh)")


@pytest.mark.parametrize("name", list(BENCH))
def test_good_scenario_validates_as_on_the_host(name):
    inside, outside = BENCH[name].model_copy(deep=True), BENCH[name].model_copy(deep=True)
    report = validator.validate(inside, inside.test_files)
    assert report.status == Status.VALIDATED, report
    Validator(HostSandbox()).validate(outside, outside.test_files)
    assert inside.provenance["bench"] == outside.provenance["bench"]


@pytest.mark.parametrize("name", list(BENCH))
def test_starter_code_as_solution_is_rejected(name):
    sc = BENCH[name].model_copy(deep=True)
    starter = {f.path: f for f in sc.project_files}
    sc.solution_files = [starter[f.path] for f in sc.solution_files]
    assert validator.validate(sc, sc.test_files).status == Status.REJECTED


@pytest.mark.parametrize("sc", [PYTHON, NODE], ids=["python", "node"])
def test_hidden_tests_and_harness_are_out_of_the_project_when_it_runs(sc):
    files = {**files_dict(sc.project_files), **files_dict(sc.solution_files), **files_dict(sc.test_files)}
    with validator.sandbox.session(STACKS[sc.blueprint.stack], files) as box:
        assert box.test().green and box.test().green  # the second run finds the tests already moved
        assert set(box.run("ls /work").output.split()) == {f.path.split("/")[0] for f in sc.project_files}


def test_a_hidden_test_that_never_ends_is_stopped():
    sc = PYTHON.model_copy(deep=True)
    sc.test_files.append(SourceFile(path="hidden/test_z.py", content="while True:\n    pass\n"))
    with validator.sandbox.session(STACKS["bench-python"], {**files_dict(sc.project_files), **files_dict(sc.test_files)}) as box:
        assert box.test().exit_code == 124
