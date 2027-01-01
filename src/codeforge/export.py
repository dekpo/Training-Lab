"""Dataset versions in the formats common fine-tuning tools read. Depends only on stored scenarios."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .registry import Registry
from .schema import Scenario, SourceFile
from .stacks import STACKS

SYSTEM = "You are a careful software engineer. Give complete, working code."
FORMATS = ("messages", "sharegpt", "alpaca", "tasks")
_LANG = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".ts": "typescript", ".tsx": "tsx",
         ".php": "php", ".sql": "sql", ".sh": "bash", ".yaml": "yaml", ".yml": "yaml", ".md": "markdown"}


def render_files(files: list[SourceFile]) -> str:
    out = []
    for f in files:
        fence = "````" if "```" in f.content else "```"
        out.append(f"File `{f.path}`:\n{fence}{_LANG.get(Path(f.path).suffix, '')}\n{f.content.rstrip()}\n{fence}")
    return "\n\n".join(out)


def instruction(sc: Scenario) -> str:
    bullets = lambda items: "\n".join(f"- {i}" for i in items)
    parts = [f"{sc.context}\n\n{sc.description}", f"Technology: {sc.blueprint.technology}",
             f"Interface:\n{sc.interface}", f"Requirements:\n{bullets(sc.functional_requirements)}",
             f"Constraints:\n{bullets(sc.constraints)}"]
    if sc.project_files:
        parts.append("Current project:\n\n" + render_files(sc.project_files))
    return "\n\n".join(parts)


def response(sc: Scenario) -> str:
    return f"{sc.solution_explanation}\n\n{render_files(sc.solution_files)}"


BENCH_STACKS = tuple(name for name, stack in STACKS.items() if stack.bench)
NOT_FROM_HERE = ("a task of bench-python or bench-node is no training example: the examples are the traces of a teacher "
                 "that the extension's bench runs on it (codeforge bench-tasks exports the task)")


def messages(sc: Scenario) -> list[dict]:
    if sc.blueprint.stack in BENCH_STACKS:
        raise ValueError(NOT_FROM_HERE)
    head = [{"role": "system", "content": SYSTEM}]
    observations = sc.provenance.get("observations")
    if not (sc.agent_steps and observations):
        return head + [{"role": "user", "content": instruction(sc)}, {"role": "assistant", "content": response(sc)}]
    # Agentic trajectory: project files are discovered through tools, outputs come from the real replay.
    task = sc.model_copy(update={"project_files": []})
    turns = head + [{"role": "user", "content": instruction(task)}]
    for step, observed in zip(sc.agent_steps, observations):
        args = {k: v for k, v in (("path", step.path), ("content", step.content if step.tool == "write_file" else "")) if v}
        turns.append({"role": "assistant", "content": step.thought,
                      "tool_calls": [{"type": "function", "function": {"name": step.tool, "arguments": args}}]})
        turns.append({"role": "tool", "name": step.tool, "content": observed})
    return turns + [{"role": "assistant", "content": sc.solution_explanation}]


def record(sc: Scenario, fmt: str) -> dict:
    if fmt == "messages":
        return {"messages": messages(sc)}
    if fmt == "sharegpt":
        names = {"system": "system", "user": "human", "assistant": "gpt", "tool": "observation"}
        turns = []
        for m in messages(sc):
            for call in m.get("tool_calls", []):
                turns.append({"from": "function_call", "value": json.dumps(call["function"])})
            if not m.get("tool_calls"):
                turns.append({"from": names[m["role"]], "value": m["content"]})
        return {"conversations": turns}
    if fmt == "alpaca":
        return {"instruction": instruction(sc), "input": "", "output": response(sc), "system": SYSTEM}
    return sc.model_dump(mode="json")


def build(registry: Registry, out_dir: str | Path, version: str, formats=FORMATS, include_unverified=False,
          stacks=None, difficulties=None, min_quality: float = 0.0) -> dict:
    if asked := [s for s in stacks or () if s in BENCH_STACKS]:
        raise ValueError(f"{', '.join(asked)}: {NOT_FROM_HERE}")
    target = Path(out_dir) / version
    if target.exists():
        raise FileExistsError(f"dataset version {version} already exists; versions are immutable")
    statuses = ("validated", "unverified") if include_unverified else ("validated",)
    target.mkdir(parents=True)
    manifest = {"version": version, "statuses": statuses, "filters": {
        "stacks": stacks, "difficulties": difficulties, "min_quality": min_quality}, "splits": {}, "files": {}}
    for split in ("train", "validation", "test"):
        rows = [sc for sc, _ in registry.query(statuses, split, stacks, difficulties, min_quality)
                if sc.blueprint.stack not in BENCH_STACKS]
        manifest["splits"][split] = [sc.id for sc in rows]
        for fmt in formats:
            path = target / f"{split}.{fmt}.jsonl"
            path.write_text("".join(json.dumps(record(sc, fmt), ensure_ascii=False) + "\n" for sc in rows))
            manifest["files"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest
