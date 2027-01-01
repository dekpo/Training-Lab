"""The six families in the real sandbox: the same verdicts as on the host."""
import pytest

from codeforge.schema import Status
from codeforge.validate import Validator
from family_fixtures import ALL

pytestmark = pytest.mark.docker
validator = Validator()


@pytest.fixture(autouse=True)
def require_sandbox():
    if not validator.sandbox.available("codeforge/python:1") or not validator.sandbox.available("codeforge/node:1"):
        pytest.skip("sandbox not running (scripts/up.sh, scripts/build-images.sh)")


@pytest.mark.parametrize("family", list(ALL))
def test_family_fixture_validates_in_the_sandbox(family):
    sc = ALL[family].model_copy(deep=True)
    validator.tidy(sc)
    report = validator.validate(sc, sc.test_files)
    assert report.status == Status.VALIDATED, report
