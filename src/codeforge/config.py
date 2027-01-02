from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .families import ROUNDS
from .stacks import STACKS


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    temperature: float = Field(0.7, ge=0, le=2)
    num_ctx: int = 32768
    num_predict: int = 16000        # the reasoning counts in it
    think: bool | str | None = None  # the reasoning level sent to the engine; None: the engine's own default


class CampaignConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[\w.-]+$")
    count: int = Field(200, ge=1)   # with a round: the most drafts of one run, when it is given
    round: str = ""                 # a round of the code range: its shares (families.py) replace the plan below
    batch_size: int = Field(8, ge=1)
    workers: int = Field(3, ge=1, le=16)
    seed: int = 0
    # A campaign names the bench stacks to get them: the plans of the earlier campaigns stay what they were.
    stacks: list[str] = Field(default_factory=lambda: [name for name, stack in STACKS.items() if not stack.bench])
    difficulties: list[str] = Field(default_factory=lambda: ["easy", "medium", "hard", "expert"])
    skills: list[str] = Field(default_factory=list)
    generators: list[ModelConfig] = Field(min_length=1)   # rotated across scenarios
    reviewer: ModelConfig | None = None                   # writes the independent tests
    review_last: bool = False                             # ask the reviewer only for a draft that passed everything else
    embedding_model: str = ""
    max_attempts: int = Field(2, ge=1)                    # fresh generations per blueprint
    max_repairs: int = Field(3, ge=0)                     # targeted repairs from validation feedback
    repair_temperature: float = Field(0.2, ge=0, le=2)
    ollama_url: str = "http://127.0.0.1:11434"
    home: str = "data"

    def model_post_init(self, _context) -> None:
        if unknown := set(self.stacks) - set(STACKS):
            raise ValueError(f"unknown stacks: {sorted(unknown)}")
        if self.round and self.round not in ROUNDS:
            raise ValueError(f"unknown round {self.round!r}: {sorted(ROUNDS)}")
        if self.round and not all(STACKS[name].bench for name in self.stacks):
            raise ValueError("a round of the code range names its stacks: bench-python, bench-node")


def load(path: str | Path) -> CampaignConfig:
    return CampaignConfig.model_validate(yaml.safe_load(Path(path).read_text()))
