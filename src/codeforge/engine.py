"""Campaign runner: plan, generate, validate, repair, deduplicate, store. Resumable."""
from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from pydantic import ValidationError

from . import prompts
from .blueprints import plan
from .config import CampaignConfig, ModelConfig
from .dedup import signature, task_text
from .providers import Provider, ProviderError, extract_json
from .quality import score
from .registry import Registry
from .schema import AgentStep, Blueprint, Draft, Scenario, SourceFile, Status
from .validate import Validator


def trajectory(sc: Scenario) -> list[AgentStep]:
    """Explore, run the tests, edit, run again. The factory builds it; the sandbox supplies every observation."""
    step = lambda tool, thought, path="", content="": AgentStep(tool=tool, thought=thought, path=path, content=content)
    steps = [step("list_files", "I will start by looking at the repository layout.")]
    steps += [step("read_file", f"I need to understand {f.path} before changing anything.", f.path) for f in sc.project_files]
    steps.append(step("run_tests", "Running the tests first shows what currently fails."))
    for i, f in enumerate(sc.solution_files):
        thought = sc.solution_explanation if i == 0 else f"Now I update {f.path} to match."
        steps.append(step("write_file", thought, f.path, f.content))
    steps.append(step("run_tests", "I run the tests again to confirm the change works."))
    return steps


def _rank(sc: Scenario) -> tuple:
    order = {Status.VALIDATED: 2, Status.UNVERIFIED: 1}
    return order.get(sc.validation.status, 0), sc.quality_score


class Engine:
    def __init__(self, config: CampaignConfig, provider: Provider, validator: Validator, registry: Registry,
                 model_digests: dict[str, str] | None = None, echo=print):
        self.cfg, self.provider, self.validator, self.registry = config, provider, validator, registry
        self.digests, self.echo = model_digests or {}, echo
        self.log_path = Path(config.home) / "logs" / f"{config.name}.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_lock = threading.Lock()

    def log(self, event: str, **data) -> None:
        line = json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **data}, default=str)
        with self._log_lock, self.log_path.open("a") as handle:
            handle.write(line + "\n")

    def run(self) -> dict[str, int]:
        cfg = self.cfg
        blueprints = plan(cfg.stacks, cfg.count, cfg.seed, cfg.difficulties, cfg.skills or None)
        done = self.registry.done_slots(cfg.name)
        todo = [(slot, bp) for slot, bp in enumerate(blueprints) if slot not in done]
        self.log("campaign_start", config=cfg.model_dump(), remaining=len(todo))
        self.echo(f"campaign {cfg.name}: {len(todo)} to do, {len(done)} already done")
        counts: dict[str, int] = {}
        finished = 0
        for start in range(0, len(todo), cfg.batch_size):
            with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
                futures = {pool.submit(self._slot, slot, bp): (slot, bp) for slot, bp in todo[start:start + cfg.batch_size]}
                for future in as_completed(futures):
                    slot, bp = futures[future]
                    finished += 1
                    try:
                        status = future.result()
                    except Exception as exc:  # one bad slot must not stop a long campaign; it is retried on resume
                        status = "error"
                        self.log("slot_error", slot=slot, error=f"{type(exc).__name__}: {exc}")
                    counts[status] = counts.get(status, 0) + 1
                    self.echo(f"[{finished}/{len(todo)}] {bp.stack}/{bp.task_type}/{bp.difficulty} {bp.domain}: {status}")
        self.log("campaign_end", counts=counts)
        return counts

    def _slot(self, slot: int, bp: Blueprint) -> str:
        cfg = self.cfg
        model = cfg.generators[slot % len(cfg.generators)]
        status, last_error = "error", ""
        for attempt in range(cfg.max_attempts):
            seed = cfg.seed * 1_000_003 + slot * 101 + attempt
            try:
                status = self._attempt(slot, bp, model, seed)
            except (ProviderError, ValidationError, KeyError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                self.log("generation_failed", slot=slot, attempt=attempt, error=last_error[:1500])
                continue
            if status in (Status.VALIDATED.value, Status.UNVERIFIED.value):
                break
        if status != "error":  # provider or parsing failures stay open for the next resume
            self.registry.finish_slot(cfg.name, slot)
        return status

    def _ask(self, model: ModelConfig, messages: list[dict], schema: dict, seed: int) -> str:
        return self.provider.chat(model, messages, schema, seed)

    def _attempt(self, slot: int, bp: Blueprint, model: ModelConfig, seed: int) -> str:
        """One fresh draft, then targeted repairs driven by what verification reported."""
        answer = self._ask(model, prompts.generation(bp), prompts.draft_schema(bp), seed)
        draft = Draft.model_validate(extract_json(answer))
        fixer = model.model_copy(update={"temperature": min(model.temperature, self.cfg.repair_temperature)})
        sc = best = None
        for round_ in range(self.cfg.max_repairs + 1):
            previous, sc = sc, self._scenario(draft, bp, model, seed, round_)
            if previous:
                sc.id = previous.id  # repaired versions replace the earlier attempt
            self.validator.tidy(sc)
            if bp.task_type == "agentic":
                sc.agent_steps = trajectory(sc)
            sig = self._signature(sc)
            if twin := self.registry.duplicate_of(sig, sc.id):
                sc.validation.status = Status.DUPLICATE
                sc.provenance["duplicate_of"] = twin
                self.registry.add(sc, self.cfg.name, slot, sig)
                self.log("duplicate", slot=slot, id=sc.id, of=twin)
                return Status.DUPLICATE.value
            sc.validation = self.validator.validate(sc, self._independent_tests(sc, seed))
            sc.quality_score = score(sc)
            split = self.registry.add(sc, self.cfg.name, slot, sig)
            failures = [c for c in sc.validation.checks if c.outcome != "pass"]
            self.log("validated", slot=slot, id=sc.id, round=round_, status=sc.validation.status, split=split,
                     problems=[c.model_dump() for c in failures])
            if best is None or _rank(sc) >= _rank(best[0]):
                best = (sc, sig)
            # A failed check is repairable (including reviewer disagreement); a check that could not run is not.
            if not any(c.outcome == "fail" for c in failures) or round_ == self.cfg.max_repairs:
                break
            problem = "\n".join(f"{c.name}: {c.detail}" for c in failures if c.outcome == "fail")
            try:
                current = Draft.model_validate(sc.model_dump(include=set(Draft.model_fields)))
                reply = self._ask(fixer, prompts.repair(bp, current, problem), prompts.Patch.model_json_schema(),
                                  seed + round_ + 1)
                draft = prompts.apply_patch(current, prompts.Patch.model_validate(extract_json(reply)))
            except (ProviderError, ValidationError) as exc:
                self.log("repair_failed", slot=slot, id=sc.id, round=round_, error=str(exc)[:800])
                break
        if best[0] is not sc:
            self.registry.add(best[0], self.cfg.name, slot, best[1])
        return best[0].validation.status.value

    def _scenario(self, draft: Draft, bp: Blueprint, model: ModelConfig, seed: int, repairs: int) -> Scenario:
        return Scenario(**draft.model_dump(), id=f"sc-{uuid.uuid4().hex[:16]}", blueprint=bp, provenance={
            "generator": model.name, "digest": self.digests.get(model.name, ""), "temperature": model.temperature,
            "seed": seed, "repairs": repairs, "campaign": self.cfg.name})

    def _signature(self, sc: Scenario) -> dict:
        sig = signature(sc)
        if self.cfg.embedding_model:
            try:
                sig["vector"] = self.provider.embed(self.cfg.embedding_model, task_text(sc))
            except ProviderError as exc:
                self.log("embedding_failed", error=str(exc))
        return sig

    def _independent_tests(self, sc: Scenario, seed: int) -> list[SourceFile] | None:
        reviewer = self.cfg.reviewer
        generator = sc.provenance["generator"]
        if reviewer is None or reviewer.name == generator or not sc.test_files:
            return None  # a model reviewing itself is not independent
        suite = None
        for attempt in range(3):  # local models sometimes loop or emit invalid JSON
            try:
                answer = self._ask(reviewer, prompts.review(sc), prompts.TestSuite.model_json_schema(), seed + 7919 * attempt)
                suite = prompts.TestSuite.model_validate(extract_json(answer)).test_files
                break
            except (ProviderError, ValidationError) as exc:
                self.log("reviewer_failed", id=sc.id, attempt=attempt, error=str(exc)[:500])
        if suite is None:
            return None
        if sc.blueprint.stack == "sql":
            for f in suite:
                f.path += "" if f.path.endswith(".sql") else ".sql"
        sc.provenance["reviewer"] = reviewer.name
        sc.provenance["reviewer_tests"] = [f.model_dump() for f in suite]
        return suite or None
