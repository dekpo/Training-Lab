"""Diverse scenario planning: a deterministic walk over stack x skill x domain x difficulty."""
from __future__ import annotations

import random

from .exams import blueprint_faults, subjects
from .schema import Blueprint
from .stacks import STACKS

DOMAINS = [
    "hospital appointment scheduling", "warehouse inventory", "invoice reconciliation", "library lending",
    "ride dispatch", "hotel booking", "payroll", "subscription billing", "school grading", "parcel tracking",
    "energy metering", "event ticketing", "insurance claims", "restaurant ordering", "fleet maintenance",
    "crop irrigation", "museum collections", "gym memberships", "public transit timetables", "lab sample tracking",
    "real estate listings", "helpdesk tickets", "donation management", "manufacturing quality control",
    "podcast publishing", "car rental", "election-poll aggregation", "weather alerting",
]

SKILLS: dict[str, str] = {
    # skill -> task_type
    "business rules implementation": "implement",
    "data transformation and parsing": "implement",
    "design patterns": "implement",
    "layered architecture": "implement",
    "debugging a logic error": "debug",
    "repairing state and concurrency bugs": "debug",
    "handling malformed input": "debug",
    "refactoring for maintainability": "refactor",
    "performance optimization": "optimize",
    "unit testing difficult behaviour": "implement",
    "API development": "implement",
    "integration between modules": "implement",
    "input validation and access control": "security",
    "injection and path-traversal hardening": "security",
    "multi-file feature change": "multifile",
    "agentic repository task": "agentic",
}

DIFFICULTIES = ["easy", "medium", "hard", "expert"]


def plan(stacks: list[str], count: int, seed: int = 0,
         difficulties: list[str] | None = None, skills: list[str] | None = None) -> list[Blueprint]:
    """Stacks, skills and domains rotate on shuffled cycles so no cell repeats early."""
    rng = random.Random(seed)
    difficulties = difficulties or DIFFICULTIES
    out: list[Blueprint] = []
    seen: set[tuple] = set()

    def cycle(values):
        while True:
            batch = list(values)
            rng.shuffle(batch)
            yield from batch

    per_stack = {}
    for name in stacks:
        allowed = [s for s in STACKS[name].skills(SKILLS) if not skills or s in skills]
        if not allowed:
            raise ValueError(f"no requested skill applies to stack {name}")
        # A bench stack feeds the code range's training set: no exam subject there.
        domains = [d for d in DOMAINS if not (STACKS[name].bench and subjects(d))]
        per_stack[name] = (cycle(allowed), cycle(domains), cycle(difficulties))

    attempts = 0
    stack_cycle = cycle(stacks)
    while len(out) < count:
        name = next(stack_cycle)
        skill_c, domain_c, diff_c = per_stack[name]
        key = (name, next(skill_c), next(domain_c), next(diff_c))
        attempts += 1
        if key in seen and attempts < count * 20:
            continue
        seen.add(key)
        stack = STACKS[name]
        out.append(Blueprint(stack=name, language=stack.language, technology=stack.technology,
                             skill=key[1], task_type=SKILLS[key[1]], domain=key[2], difficulty=key[3]))
    if faults := [f for bp in out if STACKS[bp.stack].bench for f in blueprint_faults(bp)]:
        raise ValueError("exam guard: " + "; ".join(dict.fromkeys(faults)))
    return out
