"""codeforge: generate | stats | dataset | bench-tasks | bench | train-prepare | doctor | revalidate"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import bench, benchtasks, export, train
from .config import ModelConfig, load
from .engine import Engine
from .providers import OllamaProvider, ProviderError
from .registry import Registry
from .stacks import STACKS
from .validate import Validator


def use_project_runtime() -> None:
    """Point at the project's own VM unless the caller chose another Docker host."""
    home = Path(os.environ.get("CODEFORGE_HOME", Path.home() / ".codeforge"))
    if "DOCKER_HOST" not in os.environ and (home / "colima").exists():
        os.environ["DOCKER_HOST"] = f"unix://{home}/colima/codeforge/docker.sock"
        os.environ["DOCKER_CONFIG"] = str(home / "docker")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="codeforge")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="run or resume a campaign")
    gen.add_argument("config")
    gen.add_argument("--count", type=int, help="how many scenarios; for a round, the most drafts of this run")
    for name, text in (("stats", "what the registry holds"), ("doctor", "check the sandbox and models")):
        sub.add_parser(name, help=text).add_argument("--home", default="data")
    data = sub.add_parser("dataset", help="build an immutable dataset version")
    data.add_argument("version")
    data.add_argument("--home", default="data")
    data.add_argument("--stack", action="append")
    data.add_argument("--difficulty", action="append")
    data.add_argument("--min-quality", type=float, default=0.0)
    data.add_argument("--include-unverified", action="store_true")
    tasks = sub.add_parser("bench-tasks", help="write the validated bench scenarios as task folders of the extension's bench")
    tasks.add_argument("version")
    tasks.add_argument("--out", required=True, help="a folder outside git; its index.json keeps every number given")
    tasks.add_argument("--home", default="data")
    mark = sub.add_parser("bench", help="score a model on the held-out test split")
    mark.add_argument("model")
    mark.add_argument("--home", default="data")
    mark.add_argument("--limit", type=int)
    prep = sub.add_parser("train-prepare", help="write an MLX LoRA config for a dataset version")
    prep.add_argument("version")
    prep.add_argument("model")
    prep.add_argument("--home", default="data")
    args = parser.parse_args(argv)
    use_project_runtime()

    if args.command == "generate":
        cfg = load(args.config)
        if args.count:
            cfg.count = args.count
        provider = OllamaProvider(cfg.ollama_url)
        try:
            digests = provider.models()
        except ProviderError as exc:
            sys.exit(f"{exc}\nStart it with scripts/up.sh")
        wanted = [m.name for m in cfg.generators] + ([cfg.reviewer.name] if cfg.reviewer else [])
        wanted += [cfg.embedding_model] if cfg.embedding_model else []
        if missing := [m for m in wanted if m not in digests and f"{m}:latest" not in digests]:
            sys.exit(f"models not pulled: {missing}")
        validator = Validator()
        images = {STACKS[s].image for s in cfg.stacks if STACKS[s].image}
        if down := sorted(i for i in images if not validator.sandbox.available(i)):
            sys.exit(f"sandbox images unavailable: {down}. Run scripts/up.sh and scripts/build-images.sh")
        counts = Engine(cfg, provider, validator, Registry(cfg.home), digests,
                        echo=lambda line: print(line, flush=True)).run()
        print(json.dumps(counts))
    elif args.command == "doctor":
        box = Validator().sandbox
        for image in sorted({s.image for s in STACKS.values() if s.image}):
            print(f"{image}: {'ok' if box.available(image) else 'MISSING'}")
        try:
            print("models:", ", ".join(OllamaProvider().models()) or "none")
        except ProviderError as exc:
            print(exc)
    elif args.command == "stats":
        for stack, status, split, count in Registry(args.home).stats():
            print(f"{stack:12} {status:11} {split or '-':11} {count}")
    elif args.command == "dataset":
        manifest = export.build(Registry(args.home), Path(args.home) / "datasets", args.version,
                                include_unverified=args.include_unverified, stacks=args.stack,
                                difficulties=args.difficulty, min_quality=args.min_quality)
        print({split: len(ids) for split, ids in manifest["splits"].items()})
    elif args.command == "bench-tasks":
        try:
            result = benchtasks.export(Registry(args.home), args.version, args.out)
        except ValueError as exc:
            sys.exit(str(exc))
        print(f"{len(result['written'])} tasks written to {args.out}, {len(result['refused'])} refused")
        for scenario, faults in result["refused"].items():
            print(f"{scenario}:\n" + "\n".join(f"  - {fault}" for fault in faults))
        return 1 if result["refused"] else 0
    elif args.command == "bench":
        scenarios = [sc for sc, _ in Registry(args.home).query(split="test")][: args.limit]
        out = Path(args.home) / "bench" / f"{args.model.replace('/', '_').replace(':', '_')}.json"
        report = bench.run(scenarios, ModelConfig(name=args.model, temperature=0.0), OllamaProvider(), Validator(), out)
        print(f"{report['passed']}/{report['total']} passed; report: {out}")
    else:
        dataset = Path(args.home) / "datasets" / args.version
        print(train.prepare_mlx(dataset, Path(args.home) / "training" / args.version, args.model))
    return 0


if __name__ == "__main__":
    sys.exit(main())
