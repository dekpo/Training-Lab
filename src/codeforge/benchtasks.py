"""Validated scenarios as task folders of the extension's bench (docs/formats/BENCH-TASK-FORMAT.md, version 1)."""
from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

from .contract import changed_files, hidden_name, static_faults
from .exams import exam_faults
from .familychecks import static_faults as family_faults
from .registry import Registry
from .schema import Scenario
from .stacks import STACKS

FORMAT, FIRST_NUMBER, MAX_NAME = 1, 1000, 40
MISSION_FROM = 3  # the panel reads a request of three requirements or more as a mission
_REPOSITORY = Path(__file__).parents[2]


def task_name(title: str, taken: set[str]) -> str:
    """Lower-case words joined by `-`, at most 40 characters, never used before."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    words = re.findall(r"[a-z0-9]+", plain)
    if not words or words[0][0].isdigit():
        words.insert(0, "task")

    def fit(room: int) -> str:
        kept = words[0][:room]
        for word in words[1:]:
            if len(kept) + 1 + len(word) > room:
                break
            kept += "-" + word
        return kept

    name, turn = fit(MAX_NAME), 2
    while name in taken:
        name, turn = f"{fit(MAX_NAME - 1 - len(str(turn)))}-{turn}", turn + 1
    return name


def task_files(sc: Scenario, number: int, name: str) -> dict[str, str]:
    """Every file of the task's folder, by its path from that folder."""
    stack, measured = STACKS[sc.blueprint.stack], sc.provenance["bench"]
    changed = {f.path: f.content for f in changed_files(sc)}
    touched = sorted({*changed, *sc.removed_files})
    spec: dict = {
        "format": FORMAT, "number": number, "name": name, "language": stack.language, "request": sc.request,
        "hidden": {"runner": stack.bench, "entries": sorted(hidden_name(f.path) for f in sc.test_files)},
        "requirements": [
            {"id": f"R{i}", "label": r.label, "tests": r.tests, **({"guard": True} if r.guard else {"attempted": touched})}
            for i, r in enumerate(sc.requirements, 1)],
    }
    if measured["stable"]:
        spec["stable"] = measured["stable"]
    spec["right"] = {"remove": sorted(sc.removed_files)}
    files = {f"project/{f.path}": f.content for f in sc.project_files}
    files |= {f"hidden/{hidden_name(f.path)}": f.content for f in sc.test_files}
    files |= {f"right/{path}": content for path, content in changed.items()}
    for wrong in measured["wrong"]:
        folder = f"wrong/breaks-{wrong['breaks'].lower()}"
        spec.setdefault("wrong", []).append({"label": wrong["label"], "dir": folder, "breaks": wrong["breaks"],
                                             "remove": wrong["remove"]})
        files |= {f"{folder}/{path}": content for path, content in wrong["files"].items()}
    return {"task.json": json.dumps(spec, indent=2, ensure_ascii=False) + "\n", **files}


def _write(folder: Path, files: dict[str, str]) -> None:
    for path, content in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode())  # bytes: no line end is ever converted


def _read_index(out: Path) -> dict:
    path = out / "index.json"
    index = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"format": FORMAT, "tasks": []}
    known = {entry["name"] for entry in index["tasks"]}
    if strangers := sorted(p.parent.name for p in out.glob("*/task.json") if not p.parent.name.startswith(".") and p.parent.name not in known):
        raise ValueError(f"{out} holds tasks that its index.json does not know, so their numbers could be given twice: {strangers}")
    return index


def export(registry: Registry, version: str, out: str | Path) -> dict:
    """Write the validated bench scenarios. Returns {"written": [...], "refused": {scenario id: every fault}}.

    Numbers and names are given once and kept in index.json, with the version a task first came out in."""
    out = Path(out).resolve()
    if out.is_relative_to(_REPOSITORY) and not out.is_relative_to(_REPOSITORY / "data"):
        raise ValueError(f"{out} is inside this public repository: the exported tasks stay outside git")
    index = _read_index(out)
    entries = {entry["scenario"]: entry for entry in index["tasks"]}
    tasks: list[tuple[dict, Scenario]] = []
    refused: dict[str, list[str]] = {}
    for sc, split in registry.query(stacks=[name for name, stack in STACKS.items() if stack.bench]):
        entry = entries.get(sc.id)
        name = entry["name"] if entry else task_name(sc.title, {e["name"] for e in index["tasks"]})
        faults = exam_faults(sc, name) + static_faults(sc, STACKS[sc.blueprint.stack]) + family_faults(sc)
        if "bench" not in sc.provenance:
            faults.append("its bench contract was never measured: validate it again")
        if split not in ("train", "validation", "test"):
            faults.append(f"its split is {split or 'missing'}: it may be close to tasks on both sides of the held-out line")
        if faults:
            refused[sc.id] = faults
            continue
        if entry is None:
            entry = {"scenario": sc.id, "number": max((e["number"] for e in index["tasks"]), default=FIRST_NUMBER - 1) + 1,
                     "name": name, "version": version, "family": sc.blueprint.code_family or sc.blueprint.family,
                     "kind": "mission" if len(sc.requirements) >= MISSION_FROM else "single", "held_out": split != "train",
                     "drafter": sc.provenance.get("generator", ""), "reviewer": sc.provenance.get("reviewer", "")}
            index["tasks"].append(entry)
        tasks.append((entry, sc))
    out.mkdir(parents=True, exist_ok=True)
    # The index first: a number is never given twice, even when the export stops half-way.
    _write(out, {".index.json": json.dumps(index, indent=2, ensure_ascii=False) + "\n"})
    os.replace(out / ".index.json", out / "index.json")
    for entry, sc in tasks:
        draft, final = out / f".{entry['name']}", out / entry["name"]  # the bench ignores a folder starting with "."
        shutil.rmtree(draft, ignore_errors=True)
        _write(draft, task_files(sc, entry["number"], entry["name"]))
        if final.exists():
            shutil.rmtree(final)
        draft.rename(final)
    return {"written": [entry["name"] for entry, _ in tasks], "refused": refused}
