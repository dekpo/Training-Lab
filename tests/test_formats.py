"""The copies of the extension's files in docs/formats/ stay exactly as they were copied."""
import hashlib
import re
from pathlib import Path

import pytest

FORMATS = Path(__file__).parents[1] / "docs" / "formats"
COPIES = ("BENCH-TASK-FORMAT.md", "BENCH-TRACE-FORMAT.md", "exams.json")


def recorded() -> dict[str, str]:
    text = (FORMATS / "SOURCE.md").read_text(encoding="utf-8")
    return dict(re.findall(r"^\| `([^`]+)` \|.*\| `([0-9a-f]{64})` \|$", text, re.MULTILINE))


def test_source_records_every_copy_and_its_commit():
    assert set(recorded()) == set(COPIES)
    assert {p.name for p in FORMATS.iterdir()} == {*COPIES, "SOURCE.md", ".gitattributes"}
    assert re.search(r"`[0-9a-f]{40}`", (FORMATS / "SOURCE.md").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", COPIES)
def test_copy_has_its_recorded_hash(name):
    assert hashlib.sha256((FORMATS / name).read_bytes()).hexdigest() == recorded().get(name)
