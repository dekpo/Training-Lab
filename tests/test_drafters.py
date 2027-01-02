"""Lot TL3: the drafters' settings, what a call costs, the pilot's round."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from codeforge.config import ModelConfig, load
from codeforge.families import FAMILIES, MISSION, plan_round
from codeforge.prompts import draft_schema, patch_schema, read_draft
from codeforge.providers import OllamaProvider, ProviderError, engine_schema
from codeforge.schema import Draft, Rename
from codeforge.validate import Validator, _without_docstrings, tidy_family
from family_fixtures import ALL
from test_bench_tasks import HostSandbox

CONFIGS = Path(__file__).parents[1] / "configs"


def test_the_pilot_drafts_two_tasks_a_family_once():
    config = load(CONFIGS / "coder-pilot.yaml")
    plan = [bp for cell in plan_round(config.round, config.seed, config.stacks).values() for _, bp in cell]
    assert Counter(bp.code_family for bp in plan) == dict.fromkeys(FAMILIES, 2) and not any(bp.held_out for bp in plan)


def test_round_a_has_the_drafters_of_the_pilot_and_its_own_registry():
    pilot, full = load(CONFIGS / "coder-pilot.yaml"), load(CONFIGS / "coder-round-a.yaml")
    assert (pilot.generators, pilot.reviewer, pilot.max_repairs) == (full.generators, full.reviewer, full.max_repairs)
    assert full.round == "a" and full.home == "data" != pilot.home
    assert full.reviewer.name not in {m.name for m in full.generators}


@pytest.mark.parametrize("name, think, sent", [("a", None, None), ("a", False, False), ("gpt-oss:20b", None, "medium"), ("gpt-oss:20b", "low", "low")])
def test_the_reasoning_level_is_sent_only_when_it_is_set(monkeypatch, name, think, sent):
    seen = {}
    reply = {"message": {"content": "{}", "thinking": "abc"}, "done_reason": "stop", "eval_count": 7, "eval_duration": 2_000_000_000}
    monkeypatch.setattr(OllamaProvider, "_post", lambda self, path, body: seen.update(body) or reply)
    provider = OllamaProvider()
    assert provider.chat(ModelConfig(name=name, think=think), [], {}, 1) == "{}"
    assert seen.get("think") == sent and ("think" in seen) is (sent is not None)
    assert (provider.usage["answer_tokens"], provider.usage["answer"], provider.usage["thinking_chars"]) == (7, 2.0, 3)


def test_the_engine_never_sees_the_bounds_of_a_text():
    schema = Draft.model_json_schema()
    assert '"maxLength"' in json.dumps(schema)  # else this test proves nothing
    sent = json.dumps(engine_schema(schema))
    assert "Length" not in sent and '"minItems"' in sent and '"pattern"' not in sent
    assert engine_schema({"properties": {"maxLength": {"type": "string", "maxLength": 3}}}) == {"properties": {"maxLength": {"type": "string"}}}


def test_a_failed_call_still_says_how_long_it_waited(monkeypatch):
    def down(self, path, body):
        raise ProviderError("down")
    monkeypatch.setattr(OllamaProvider, "_post", down)
    provider = OllamaProvider()
    with pytest.raises(ProviderError):
        provider.chat(ModelConfig(name="a"), [], {}, 1)
    assert set(provider.usage) == {"waited"}


def test_the_reviewer_is_asked_last_and_only_for_a_draft_that_passed_the_rest():
    asked = []
    sc = ALL["stop-when-done"].model_copy(deep=True)
    ask = lambda: asked.append(1) or sc.test_files
    validator = Validator(HostSandbox())
    validator.tidy(sc)
    assert validator.validate(sc, ask).status.value == "validated" and asked == [1]
    sc.requirements[0].tests.append("test_that_is_nowhere")
    report = validator.validate(sc, ask)
    assert report.status.value == "rejected" and asked == [1]
    assert json.loads(report.model_dump_json())["checks"][-2]["detail"] == "not asked for: another check failed"


def test_a_family_s_schema_asks_for_a_project_and_the_right_count_of_requirements():
    for cell in plan_round("pilot", 1, ["bench-python", "bench-node"]).values():
        for _, bp in cell:
            fields = draft_schema(bp)["properties"]
            assert fields["project_files"]["minItems"] == fields["test_files"]["minItems"] == 1
            assert (fields["requirements"]["minItems"], fields["requirements"]["maxItems"]) == ((4, 6) if bp.kind == MISSION else (1, 2))
            assert all(fields[name]["minItems"] == 1 for name in ("first_edits", "last_edits", "renames") if name in fields)


def test_a_docstring_is_taken_out_of_a_hidden_test_and_nothing_else_moves():
    given = ('import unittest\n\n\nclass T(unittest.TestCase):\n    """Kept."""\n\n    def test_a(self):\n        """Two\n        lines."""\n'
             '        self.assertEqual(1, 1)\n\n    def helper(self):\n        """Kept."""\n\n    def test_b(self): "on the line"; x = 1\n\n'
             '    def test_c(self):\n        """Alone."""\n')
    assert _without_docstrings(given) == given.replace('        """Two\n        lines."""\n', "")
    assert _without_docstrings("def broken(:\n") == "def broken(:\n"


def test_a_moved_file_is_not_a_renamed_name():
    sc = ALL["rename"].model_copy(deep=True)
    names = list(sc.renames)
    sc.renames = [*names, Rename(old="src/old.js", new="src/new.js")]
    tidy_family(sc)
    assert sc.renames == names
    sc.renames = [Rename(old="src/old.js", new="src/new.js")]
    tidy_family(sc)
    assert len(sc.renames) == 1  # nothing else would be left: the checks will say it


def test_a_family_s_lint_fault_does_not_hide_what_its_tests_say():
    sc = ALL["stop-when-done"].model_copy(deep=True)

    class Linted(HostSandbox):
        def session(self, stack, files):
            box = super().session(stack, files)
            run = box.run
            box.run = lambda command, **k: type("R", (), {"exit_code": 1, "output": "E1"})() if command in dict(stack.checks[1:]).values() else run(command, **k)
            return box

    checks = {c.name: c.outcome for c in Validator(Linted()).validate(sc, sc.test_files).checks}
    assert "fail" in checks.values() and checks["solution_tests"] == "pass" and checks["bench_contract"] == "pass"


def test_what_is_thought_out_comes_before_what_depends_on_it():
    for cell in plan_round("pilot", 1, ["bench-python", "bench-node"]).values():
        for _, bp in cell:
            order = list(draft_schema(bp)["properties"])
            assert order[:4] == ["title", "plan", "request", "project_files"] and {"plan", "worked_values"} <= set(draft_schema(bp)["required"])
            assert order.index("worked_values") < order.index("test_files") < order.index("requirements")


def test_a_repair_says_what_it_does_with_each_list():
    for cell in plan_round("pilot", 1, ["bench-python", "bench-node"]).values():
        for _, bp in cell:
            schema = patch_schema(bp)
            assert next(iter(schema["properties"])) == "diagnosis" and not {"description", "interface"} & set(schema["properties"])
            assert set(schema["properties"]) - set(schema["required"]) <= {"request", "removed_files"}


def test_the_reviewer_s_docstrings_do_not_hide_its_results():
    sc = next(s for s in ALL.values() if s.blueprint.language == "python").model_copy(deep=True)
    validator = Validator(HostSandbox())
    validator.tidy(sc)
    told = [f.model_copy(update={"content": re.sub(r"(    def test_\w+\(self\):\n)", r'\1        """What it checks."""\n', f.content)}) for f in sc.test_files]
    assert '"""What it checks."""' in told[0].content
    assert validator.validate(sc, told).status.value == "validated"


def test_a_field_nobody_reads_does_not_lose_a_draft():
    sc = ALL["stop-when-done"]
    answer = sc.model_dump(include=set(Draft.model_fields), mode="json")
    short = read_draft(sc.blueprint, {**answer, "context": "", "edge_cases": [], "functional_requirements": ["one"]})
    assert short.context == sc.request and len(short.edge_cases) == 2 and short.functional_requirements[0] == "one"
    assert read_draft(sc.blueprint, answer) == Draft.model_validate(answer)
    with pytest.raises(ValidationError):  # what the task is made of is never filled in
        read_draft(sc.blueprint, {**answer, "project_files": [{"path": "/etc/x", "content": ""}]})
