"""Score a model on the held-out test split by running its code against the hidden tests."""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .config import ModelConfig
from .export import SYSTEM, instruction
from .providers import Provider, ProviderError, extract_json
from .schema import Scenario, SourceFile
from .stacks import STACKS
from .validate import _CHEATS, _FORBIDDEN_NAMES, Validator, files_dict


class Answer(BaseModel):
    files: list[SourceFile]


def solve(sc: Scenario, files: list[SourceFile], validator: Validator) -> bool:
    stack = STACKS[sc.blueprint.stack]
    tests, answer = files_dict(sc.test_files), files_dict(files)
    if any(p in tests or p in stack.harness or _FORBIDDEN_NAMES.search(p) or _CHEATS.search(c) for p, c in answer.items()):
        return False
    with validator.sandbox.session(stack, {**files_dict(sc.project_files), **answer, **tests}) as box:
        result = box.test()
    return result.green and not result.skipped


def run(scenarios: list[Scenario], model: ModelConfig, provider: Provider, validator: Validator,
        out: str | Path, echo=print) -> dict:
    results = []
    for index, sc in enumerate(s for s in scenarios if STACKS[s.blueprint.stack].image):
        prompt = instruction(sc) + "\n\nReturn JSON with `files`: the complete content of each file you create or change."
        try:
            raw = provider.chat(model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                                Answer.model_json_schema(), index)
            passed = solve(sc, Answer.model_validate(extract_json(raw)).files, validator)
        except (ProviderError, ValidationError) as exc:
            passed = False
            echo(f"  {sc.id}: {type(exc).__name__}")
        results.append({"id": sc.id, "stack": sc.blueprint.stack, "difficulty": sc.blueprint.difficulty, "passed": passed})
        echo(f"  {sc.id} {sc.blueprint.stack}/{sc.blueprint.difficulty}: {'pass' if passed else 'fail'}")

    def rate(key: str) -> dict:
        groups: dict[str, list[bool]] = {}
        for r in results:
            groups.setdefault(r[key], []).append(r["passed"])
        return {k: {"passed": sum(v), "total": len(v)} for k, v in sorted(groups.items())}

    report = {"model": model.name, "total": len(results), "passed": sum(r["passed"] for r in results),
              "by_stack": rate("stack"), "by_difficulty": rate("difficulty"), "results": results}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(report, indent=2))
    return report
