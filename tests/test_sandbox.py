"""Real execution in the sandbox: each stack accepts a good scenario and rejects bad ones."""
import pytest

from codeforge.schema import SourceFile, Status
from codeforge.stacks import STACKS
from codeforge.validate import Validator
from fixtures import ALL, PY

pytestmark = pytest.mark.docker
validator = Validator()


@pytest.fixture(autouse=True)
def require_sandbox():
    if not validator.sandbox.available("codeforge/python:1"):
        pytest.skip("sandbox not running (scripts/up.sh, scripts/build-images.sh)")


def check(sc, tests=None):
    report = validator.validate(sc.model_copy(deep=True), sc.test_files if tests is None else tests)
    return report.status, {c.name: c.outcome for c in report.checks}


@pytest.mark.parametrize("name", list(ALL))
def test_good_scenario_validates(name):
    status, checks = check(ALL[name])
    assert status == Status.VALIDATED, checks


@pytest.mark.parametrize("name", list(ALL))
def test_starter_code_as_solution_is_rejected(name):
    sc = ALL[name].model_copy(deep=True)
    starter = {f.path: f for f in sc.project_files}
    sc.solution_files = [starter.get(f.path, f) for f in sc.solution_files]
    assert check(sc)[0] == Status.REJECTED


def test_missing_independent_tests_means_unverified():
    assert check(PY, [])[0] == Status.UNVERIFIED


def test_weak_tests_are_rejected():
    sc = PY.model_copy(deep=True)
    sc.test_files = [SourceFile(path="test_fees.py", content="from fees import late_fee\n\n" + "".join(
        f"def test_{i}():\n    assert isinstance(late_fee({i}), int)\n\n" for i in range(3)))]
    status, checks = check(sc)
    assert status == Status.REJECTED and checks["mutation"] == "fail"


def test_sandbox_has_no_network_and_cannot_write_outside():
    with validator.sandbox.session(STACKS["python"], {}) as box:
        net = box.run("python -c \"import socket; socket.create_connection(('1.1.1.1', 80), 3)\"")
        assert net.exit_code != 0
        assert box.run("touch /etc/x").exit_code != 0
        assert box.run("id -u").output.strip() == "1000"
        assert box.run("ls /Users").exit_code != 0
