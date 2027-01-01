"""Exact, near (shingle Jaccard) and optional semantic duplicate detection."""
from __future__ import annotations

import hashlib
import math
import re

from .schema import Scenario

NEAR_DUPLICATE = 0.6      # reject
RELATED = 0.3             # must share a split
SEMANTIC_DUPLICATE = 0.95
_SIZE = 128


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+|[^\sa-z\d]", text.lower())


def _shingles(tokens: list[str], n: int = 5) -> set[int]:
    return {int.from_bytes(hashlib.blake2b(" ".join(tokens[i:i + n]).encode(), digest_size=8).digest(), "big")
            for i in range(max(len(tokens) - n + 1, 1))}


def minhash(text: str) -> list[int]:
    """Bottom-k sketch: the k smallest shingle hashes."""
    return sorted(_shingles(_tokens(text)))[:_SIZE]


def similarity(a: list[int], b: list[int]) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    union = sorted(sa | sb)[:_SIZE]
    return sum(1 for h in union if h in sa and h in sb) / len(union)


def cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


def task_text(sc: Scenario) -> str:
    return "\n".join([sc.description, sc.interface, *sc.functional_requirements, *([sc.request] if sc.blueprint.code_family else [])])


def signature(sc: Scenario) -> dict:
    code = "\n".join(f.content for f in sorted(sc.solution_files, key=lambda f: f.path))
    exact = hashlib.sha256(" ".join(_tokens(sc.description + "\n" + code)).encode()).hexdigest()
    return {"exact": exact, "text": minhash(task_text(sc)), "code": minhash(code)}


def compare(a: dict, b: dict) -> float:
    if a["exact"] == b["exact"]:
        return 1.0
    score = max(similarity(a["text"], b["text"]), similarity(a["code"], b["code"]))
    if a.get("vector") and b.get("vector") and cosine(a["vector"], b["vector"]) >= SEMANTIC_DUPLICATE:
        return 1.0
    return score
