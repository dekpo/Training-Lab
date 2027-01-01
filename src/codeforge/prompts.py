from __future__ import annotations

import json

from pydantic import BaseModel

from .schema import Blueprint, Draft, Requirement, Scenario, SourceFile
from .stacks import STACKS

SYSTEM = (
    "You write realistic programming exercises used to train coding assistants. Only legitimate software "
    "development and defensive security: never malware, credential theft, exploitation or destructive commands. "
    "Code must be complete, correct and runnable offline. Answer with one JSON object matching the schema."
)

_DIFFICULTY = {
    "easy": "one function or class, about 20-40 lines of solution",
    "medium": "a few interacting functions with non-trivial edge cases, about 40-80 lines",
    "hard": "several collaborating units, subtle edge cases, about 80-150 lines",
    "expert": "a design-heavy problem with interacting invariants, several files, about 120-200 lines",
}

_TASK = {
    "implement": "project_files holds stubs with the public signatures (they raise or return wrong values).",
    "debug": "project_files holds realistic code containing one or more subtle bugs; do not point them out in comments.",
    "refactor": "project_files holds WORKING but badly structured code; the tests pass on it and on your improved version.",
    "optimize": "project_files holds WORKING but inefficient code; the tests pass on it and on your faster version.",
    "security": "project_files holds code with a vulnerability; tests must demonstrate the unsafe inputs are rejected.",
    "multifile": "the change spans at least three files; project_files holds the existing project.",
    "agentic": "project_files holds an existing repository of several files; the task reads like a ticket for a coding "
               "assistant that must explore it, find what to change and make the tests pass.",
}


def generation(bp: Blueprint) -> list[dict]:
    stack = STACKS[bp.stack]
    tests = ("test_files: at least 5 independent test cases covering the requirements and edge cases; no skipped tests. "
             "Tests only use the public interface." if stack.image else "test_files must be empty.")
    user = f"""Create one exercise.
Technology: {stack.technology} ({bp.language})
Skill: {bp.skill}
Business domain: {bp.domain}
Difficulty: {bp.difficulty} - {_DIFFICULTY[bp.difficulty]}
Task type: {bp.task_type} - {_TASK[bp.task_type]}
Environment rules: {stack.rules}
{tests}
Make the problem specific to the domain, not a generic textbook question.
The description, requirements and interface must fully specify every behaviour the tests check
(exact names, signatures, error types, rounding, ordering), so another engineer could write equivalent tests.
The interface must list the path of every file.
solution_files contains the complete content of each new or changed file, never tests or tool configuration.
Do not use lint or type suppression comments.
Unless the task type says both versions work, project_files must NOT already pass your tests.
Every test must pass against your solution: verify expected values by hand before writing them."""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


class Patch(BaseModel):
    """A targeted fix: only the files that change."""
    diagnosis: str
    project_files: list[SourceFile] = []
    solution_files: list[SourceFile] = []
    test_files: list[SourceFile] = []
    description: str = ""
    interface: str = ""
    functional_requirements: list[str] = []
    request: str = ""
    requirements: list[Requirement] = []


# Fields that only the stacks run by the extension's bench use: the other stacks' models never see them.
_BENCH_FIELDS = {"request", "requirements"}


def _unused(bp: Blueprint) -> set[str]:
    return set() if STACKS[bp.stack].bench else _BENCH_FIELDS


def patch_schema(bp: Blueprint) -> dict:
    schema = Patch.model_json_schema()
    for name in _unused(bp):
        schema["properties"].pop(name)
    if _unused(bp):
        schema["$defs"].pop("Requirement")
    return schema


def repair(bp: Blueprint, draft: Draft, problem: str) -> list[dict]:
    current = draft.model_dump_json(include=set(Draft.model_fields) - {"agent_steps"} - _unused(bp))
    contract = ("" if _unused(bp) else " If bench_contract failed, each line of it is one fault: return the corrected request or "
                "the whole corrected list of requirements when the fault is there.")
    return [*generation(bp), {"role": "assistant", "content": current},
            {"role": "user", "content": "Verification rejected this exercise:\n" + problem[:6000] +
             "\n\nFirst explain the root cause in `diagnosis`, deciding whether the solution, a test or the starter "
             "code is wrong according to the requirements. Then return ONLY the files that must change, each with its "
             "complete new content, under the same path. Leave the other lists empty. If mutants survived, add tests "
             "asserting exact values and boundaries. If tests already pass without the solution, make the starter "
             "code really missing or wrong. If only the independent tester's tests failed, either the solution breaks "
             "the requirements, or they are ambiguous: in that case also return an improved description, interface or "
             "functional_requirements that state the exact behaviour, names and types." + contract}]


def apply_patch(draft: Draft, patch: Patch) -> Draft:
    data = draft.model_dump()
    for name in ("project_files", "solution_files", "test_files"):
        files = {f["path"]: f for f in data[name]}
        files.update({f.path: f.model_dump() for f in getattr(patch, name)})
        data[name] = list(files.values())
    data.update({k: v for k, v in (("description", patch.description), ("interface", patch.interface),
                                   ("functional_requirements", patch.functional_requirements),
                                   ("request", patch.request), ("requirements", patch.requirements)) if v})
    return Draft.model_validate(data)


class TestSuite(BaseModel):
    test_files: list[SourceFile]


def review(sc: Scenario) -> list[dict]:
    """The reviewer sees the specification and the starting code, never the solution or its tests."""
    stack = STACKS[sc.blueprint.stack]
    spec = {"context": sc.context, "description": sc.description, "interface": sc.interface,
            "functional_requirements": sc.functional_requirements, "constraints": sc.constraints,
            "starting_files": [f.model_dump() for f in sc.project_files],
            # names only: without them the reviewer cannot import the code
            "files_of_the_finished_work": sorted({f.path for f in [*sc.project_files, *sc.solution_files]}),
            "test_file_locations": [f.path for f in sc.test_files]}
    user = (f"You are an independent tester. Write tests for this specification ({stack.technology}).\n"
            f"Environment rules: {stack.rules}\n"
            "Write at least 4 test cases. Check only behaviour the specification states; do not guess messages "
            "or unspecified details. Never assert the wording of error messages unless the specification quotes it. "
            "Import from the listed files and put your test files at the given locations.\n\n" + json.dumps(spec, indent=1))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def draft_schema(bp: Blueprint) -> dict:
    schema = Draft.model_json_schema()
    required = set(schema.get("required", [])) | {"test_files", "project_files"}
    schema["properties"].pop("agent_steps")  # built by the factory from real execution
    if _unused(bp):
        for name in _BENCH_FIELDS:
            schema["properties"].pop(name)
        schema["$defs"].pop("Requirement")
    else:
        required |= _BENCH_FIELDS
    schema["required"] = sorted(required & set(schema["properties"]))
    return schema
