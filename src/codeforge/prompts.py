from __future__ import annotations

import json

from pydantic import BaseModel

from .exams import SUBJECT_NAMES
from .families import FAMILIES, MISSION
from .schema import Blueprint, Draft, Rename, Requirement, Scenario, SourceFile, TextEdit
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


_FAMILY_SYSTEM = (
    "You write small, realistic projects and the requests their users type to a coding assistant inside their editor, with hidden tests "
    "that measure the work. Only legitimate software development: never malware, credential theft or destructive commands. "
    "Everything is complete, correct and runs offline. Answer with one JSON object matching the schema."
)


# What refused most of the first pilot's drafts (docs/records/TL3.md).
_CHECKED = {
    "python": """- ruff, mypy and bandit read the finished work: annotate every container made empty or of mixed values (`ROWS: list[dict[str, Any]] = [...]`)
  and every `X | None`, leave no unused import, and give a package's __init__.py that re-exports names an `__all__`;
- no test method has a docstring;""",
    "javascript": """- eslint reads the finished work: no child_process outside the tests, no eval, no unreachable code;
- a project's package.json has no dependency;"""}


def _last_look(bp: Blueprint) -> str:
    return f"""Before you answer, read it all again as the program that checks it does:
{_CHECKED[bp.language]}
- each name in `requirements[].tests` is the exact name of one hidden test, and each hidden test is there once: none is left out;
- a test of a guard passes on the project as given: it uses nothing that the work adds or renames;
- every other requirement has a test that fails on the project as given because the work is missing;
- each hidden test passes on the finished work: follow the code line by line with the test's own values;
- the limits are tested: a value just under, at and just over each limit, each default value, each refusal, and this for every
  function of the files that the work changes, not only for the one that changes;
- the project's own test files, as given, still pass unchanged on the finished work: none of them checks what the work changes. New tests
  of the project go in a new file."""


def _family_generation(bp: Blueprint) -> list[dict]:
    """A task of the code range, in the terms of the extension's bench."""
    stack, family = STACKS[bp.stack], FAMILIES[bp.code_family]
    mission = bp.kind == MISSION
    kind = (f"a mission of 4 to 6 requirements, 3 at least that are not guards. {family.mission}" if mission else
            f"a single task of 1 or 2 requirements, the guard included: group the tests of one requirement. {family.single}")
    written = ("The finished work comes from the edits and the command alone." if family.played else
               "solution_files holds the whole content of each new or changed file, never a hidden test.")
    user = f"""Create one task: {family.title}.
Technology: {stack.technology}
Subject: {bp.domain}. Invent a project that belongs to it, with its own words, and no generic exercise.
Size: {kind}
Difficulty: {bp.difficulty}

What the project holds as given (project_files): {family.given}
What the request asks (request): {family.asks}
What the hidden tests check (test_files): {family.checks}
What the finished work is: {family.reference}

The request is what the user types in the editor: plain sentences in the first person, as one writes to a colleague. Its reader sees the
project's files and nothing else of your answer: every name, path, value, rounding, order, status code and kind of error that a test
checks is in the request or in the project. Each requirement is asked by the request; never an id such as R1, never a word about hidden
tests. {"Several requests in one message, not a numbered list of ids." if mission else ""}
requirements: one entry for each thing asked, with `label` (one sentence), `tests` (the exact names of the hidden tests that check it: method
names in Python, titles in Node.js) and `guard` (true only when it already holds in the project as given and must stay so). Every hidden
test is named by exactly one requirement. A requirement that is not a guard has a test that fails on the project as given.

The runner's rules: {stack.rules}
Write at least 4 hidden tests, each on its own and none skipped; a test that writes makes its folder beside its own file (the system's
temporary folder is closed) and removes it. Work out each expected value by hand before writing it. A work left half done must fail.
The project and the finished work hold at most 40 000 characters together, and the project is complete: it starts, and it has a README.
{written} It changes at least one code file.
description, interface and functional_requirements say for a reviewer what the request says, more formally.
Do not use lint suppression comments. Write everything in English.
Never write about one of these subjects, nor use them in a name: {", ".join(SUBJECT_NAMES)}.

{_last_look(bp)}"""
    return [{"role": "system", "content": _FAMILY_SYSTEM}, {"role": "user", "content": user}]


def generation(bp: Blueprint) -> list[dict]:
    if bp.code_family:
        return _family_generation(bp)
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
    removed_files: list[str] = []
    renames: list[Rename] = []
    command: str = ""
    first_edits: list[TextEdit] = []
    last_edits: list[TextEdit] = []


# Fields that only the stacks run by the extension's bench use: the other stacks' models never see them.
_BENCH_FIELDS = {"request", "requirements"}
_FAMILY_FIELDS = {name for family in FAMILIES.values() for name in family.fields}


def _unused(bp: Blueprint) -> set[str]:
    """The fields a model is not asked for, and never sees."""
    family = FAMILIES.get(bp.code_family)
    unused = _FAMILY_FIELDS - set(family.fields if family else ())
    if family and family.played:
        unused.add("solution_files")
    return unused if STACKS[bp.stack].bench else unused | _BENCH_FIELDS


def _without(schema: dict, names: set[str]) -> dict:
    for name in names:
        schema["properties"].pop(name, None)
    for name in ("Requirement", "Rename", "TextEdit"):
        if f'"#/$defs/{name}"' not in json.dumps(schema["properties"]):
            schema["$defs"].pop(name, None)
    return schema


# The engine writes the fields in the schema's order: what is thought out comes before what depends on it. `plan` and `worked_values`
# are the model's own notes, read by nobody: without them it writes a test's expected value before it has computed it.
_NOTES = {
    "plan": "The project's files, what is asked, what each requirement's tests call and what makes them fail on the project as given",
    "worked_values": "For each hidden test: the call, the computation on the finished work line by line, the value it gives",
}
_ORDER = ("title", "plan", "request", "project_files", "command", "renames", "first_edits", "last_edits", "solution_files", "removed_files",
          "worked_values", "test_files", "requirements")
# Said again by the request in a family's task: a repair that may return them returns them in place of the files.
_RETOLD = {"description", "interface", "functional_requirements"}


def _with_notes(schema: dict, names: tuple[str, ...]) -> dict:
    fields = schema["properties"] | {name: {"type": "string", "description": _NOTES[name]} for name in names}
    ranked = [name for name in _ORDER if name in fields] + [name for name in fields if name not in _ORDER]
    schema["properties"] = {name: fields[name] for name in ranked}
    return schema


def patch_schema(bp: Blueprint) -> dict:
    schema = _without(Patch.model_json_schema(), _unused(bp) | (_RETOLD if bp.code_family else set()))
    if bp.code_family:  # a file list left out of the answer is a correction that is told and not made
        fields = _with_notes(schema, ("worked_values",))["properties"]
        schema["properties"] = {"diagnosis": fields.pop("diagnosis"), **fields}
        schema["required"] = [name for name in schema["properties"] if name not in ("request", "removed_files")]
    return schema


def read_draft(bp: Blueprint, answer: dict) -> Draft:
    """A played family's answer has no solution_files: the validator makes them, and until then nothing is changed."""
    if bp.code_family and FAMILIES[bp.code_family].played:
        answer = {**answer, "solution_files": answer.get("project_files")}
    return Draft.model_validate(_retold(answer) if bp.code_family else answer)


def _retold(answer: dict) -> dict:
    """A family's task is its request, its files and its requirements. The fields that say them again, which the bench never gets, are
    taken from the request and the labels when the model leaves them short: no draft is lost for them."""
    request, labels = str(answer.get("request") or ""), [r.get("label", "") for r in answer.get("requirements") or [] if isinstance(r, dict)]
    answer = dict(answer)
    for name, least in (("context", 60), ("description", 100), ("interface", 10), ("solution_explanation", 40)):
        if isinstance(answer.get(name), str) and len(answer[name]) < least <= len(request):
            answer[name] = request
    for name, least in (("functional_requirements", 2), ("constraints", 1), ("edge_cases", 2), ("evaluation_criteria", 2), ("common_mistakes", 2)):
        if isinstance(answer.get(name), list) and len(answer[name]) < least and request:
            answer[name] = [*answer[name], *labels, request, request][:max(least, len(labels))]
    return answer


def repair(bp: Blueprint, draft: Draft, problem: str) -> list[dict]:
    current = draft.model_dump_json(include=set(Draft.model_fields) - {"agent_steps"} - _unused(bp))
    contract = ("" if not STACKS[bp.stack].bench else " If bench_contract failed, each line of it is one fault: return the corrected request or "
                "the whole corrected list of requirements when the fault is there.")
    if bp.code_family:
        contract += (" An empty list or text means: as it was. A file named in `diagnosis` is returned whole, in the same answer; when you "
                     "add, rename or remove a hidden test, return `requirements` too. A survivor named `left as given` is a work half done "
                     "that your tests accept: test what it leaves. The independent tester read the request, the labels of the requirements and "
                     "the project as given, nothing else: if its tests fail and your code is right, the request is not precise enough.")
        if FAMILIES[bp.code_family].played:
            contract += (" There is no solution_files here: correct project_files, or return the whole corrected first_edits, command or "
                         "last_edits.")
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
                                   ("request", patch.request), ("requirements", patch.requirements),
                                   ("removed_files", patch.removed_files), ("renames", patch.renames), ("command", patch.command),
                                   ("first_edits", patch.first_edits), ("last_edits", patch.last_edits)) if v})
    return Draft.model_validate(data)


class TestSuite(BaseModel):
    test_files: list[SourceFile]


def review(sc: Scenario) -> list[dict]:
    """The reviewer sees the specification and the starting code, never the solution or its tests."""
    stack = STACKS[sc.blueprint.stack]
    if sc.blueprint.code_family:
        return _family_review(sc)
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


def _family_review(sc: Scenario) -> list[dict]:
    """What the agent will have: the request and the project as given, with the labels of the requirements. If that is not
    enough to write tests, it is not enough to do the work."""
    stack = STACKS[sc.blueprint.stack]
    names = {f.path.rsplit(".", 1)[-1] for f in sc.test_files}
    place = "hidden/test_independent.py" if stack.bench == "unittest" else f"hidden/independent.test.{'mjs' if 'mjs' in names else 'cjs'}"
    task = {"request": sc.request,
            "requirements": [{"label": r.label, "already_true_of_the_project": r.guard} for r in sc.requirements],
            "project_as_given": [f.model_dump() for f in sc.project_files]}
    user = (f"A user typed this request to a coding assistant working in this project ({stack.technology}). You are an independent "
            f"tester: write the tests that the finished work must pass, in one file, {place}.\n"
            f"The runner's rules: {stack.rules}\n"
            "Write at least 4 tests, one at least for each requirement. They run on the project after the work is done. Check only what "
            "the request and the requirements state, on the project's real names and paths; do not guess a message, a name or a detail "
            "they do not give, nor how the work is done inside. Do not run the project's own tests or commands. A test that writes makes "
            "its folder beside its own file and removes it. A server is started on 127.0.0.1 with port 0 and closed by the test.\n\n"
            + json.dumps(task, indent=1, ensure_ascii=False))
    return [{"role": "system", "content": _FAMILY_SYSTEM}, {"role": "user", "content": user}]


def draft_schema(bp: Blueprint) -> dict:
    schema = _without(Draft.model_json_schema(), _unused(bp))
    required = set(schema.get("required", [])) | {"test_files", "project_files"} | _BENCH_FIELDS
    if bp.code_family:  # a rename may move no file
        required |= _FAMILY_FIELDS - {"removed_files"}
        for name in required & set(schema["properties"]):  # an empty list costs a repair: the engine's grammar forbids it
            if schema["properties"][name].get("type") == "array":
                schema["properties"][name].setdefault("minItems", 1)
        least, most = (4, 6) if bp.kind == MISSION else (1, 2)
        schema["properties"]["requirements"] |= {"minItems": least, "maxItems": most}
        required |= set(_NOTES)
        _with_notes(schema, tuple(_NOTES))
    schema["properties"].pop("agent_steps")  # built by the factory from real execution
    schema["required"] = sorted(required & set(schema["properties"]))
    return schema
