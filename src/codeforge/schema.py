"""Scenario model. The model produces a Draft; the factory adds identity and verification."""
from __future__ import annotations

import posixpath
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = 3
# 2: `request` and `requirements`, for the stacks the extension's bench runs
# 3: what a family of the code range needs: `removed_files`, `renames`, `command`, `first_edits`, `last_edits`


class Status(str, Enum):
    GENERATED = "generated"    # not yet checked
    VALIDATED = "validated"    # every required gate passed
    UNVERIFIED = "unverified"  # no failure, but at least one required gate could not run
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


class SourceFile(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    content: str = Field(max_length=60_000)

    @field_validator("path")
    @classmethod
    def safe_relative_path(cls, v: str) -> str:
        v = v.strip()
        norm = posixpath.normpath(v)
        if v.startswith(("/", "~")) or norm == ".." or norm.startswith("../") or "\\" in v or "\x00" in v:
            raise ValueError(f"unsafe path: {v!r}")
        if norm == "." or any(part.startswith("-") for part in norm.split("/")):
            raise ValueError(f"unsafe path: {v!r}")
        return norm


class AgentStep(BaseModel):
    thought: str
    tool: Literal["list_files", "read_file", "write_file", "run_tests"]
    path: str = ""
    content: str = ""


class Requirement(BaseModel):
    """One requirement of a bench task. Its limits are checked by `contract.py`, so that a fault is repaired."""
    label: str = Field(description="What is checked, in one sentence")
    tests: list[str] = Field(description="Names of the tests that must all pass: method names, or test titles")
    guard: bool = Field(False, description="True when it already holds in the project as given and must stay so")


class Rename(BaseModel):
    old: str = Field(min_length=3, description="The old name, exactly as the code and the documents write it")
    new: str = Field(min_length=3, description="The name that replaces it")


class TextEdit(BaseModel):
    """One edit, as the panel makes it."""
    path: str
    old_text: str = Field(description="Copied exactly from the file as it is at that moment, and found there only once")
    new_text: str


class Draft(BaseModel):
    """Exactly what a generator model must return."""
    title: str = Field(min_length=5)
    context: str = Field(min_length=60)
    description: str = Field(min_length=100)
    interface: str = Field(min_length=10, description="File names, public signatures, routes or table names")
    project_files: list[SourceFile] = Field(default_factory=list, description="Starting code, stubs or buggy code")
    functional_requirements: list[str] = Field(min_length=2)
    constraints: list[str] = Field(min_length=1)
    solution_explanation: str = Field(min_length=40)
    solution_files: list[SourceFile] = Field(min_length=1)
    test_files: list[SourceFile] = Field(default_factory=list)
    edge_cases: list[str] = Field(min_length=2)
    evaluation_criteria: list[str] = Field(min_length=2)
    common_mistakes: list[str] = Field(min_length=2)
    agent_steps: list[AgentStep] = Field(default_factory=list)
    request: str = Field("", description="The user's own words: sentences that ask for every requirement, never a list of ids")
    requirements: list[Requirement] = Field(default_factory=list)
    removed_files: list[str] = Field(default_factory=list, description="Files of project_files that the finished work no longer has")
    renames: list[Rename] = Field(default_factory=list)
    command: str = Field("", description="The project's own command, as typed from its root")
    first_edits: list[TextEdit] = Field(default_factory=list, description="The edits made before `command` runs")
    last_edits: list[TextEdit] = Field(default_factory=list, description="The edits made after `command` has rewritten the file")


class CheckResult(BaseModel):
    name: str
    outcome: Literal["pass", "fail", "not_run"]
    detail: str = ""


class Validation(BaseModel):
    status: Status = Status.GENERATED
    checks: list[CheckResult] = Field(default_factory=list)
    validator_version: str = "1"
    runner_image: str = ""


class Blueprint(BaseModel):
    stack: str
    language: str
    technology: str
    skill: str
    task_type: str
    domain: str
    difficulty: Literal["easy", "medium", "hard", "expert"]
    # The code range only (families.py); empty for every other campaign.
    code_family: str = ""
    kind: Literal["", "mission", "single"] = ""
    held_out: bool | None = None

    @property
    def family(self) -> str:
        """Samples of one family always land in the same split."""
        if self.code_family:
            return f"subject|{self.domain}"  # whatever the code family: a subject has one side of the held-out line
        return f"{self.skill}|{self.domain}"  # stack-independent: no translated twins across splits


class Scenario(Draft):
    id: str
    schema_version: int = SCHEMA_VERSION
    blueprint: Blueprint
    provenance: dict = Field(default_factory=dict)
    validation: Validation = Field(default_factory=Validation)
    quality_score: float = 0.0
