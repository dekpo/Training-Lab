"""MLX LoRA preparation. Reads exported files only; knows nothing about generation or validation."""
from __future__ import annotations

import json
import shutil
from pathlib import Path


def prepare_mlx(dataset_dir: str | Path, out: str | Path, model: str) -> str:
    source, out = Path(dataset_dir), Path(out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    for split, name in (("train", "train"), ("validation", "valid"), ("test", "test")):
        shutil.copyfile(source / f"{split}.messages.jsonl", out / "data" / f"{name}.jsonl")
    sizes = {p.stem: sum(1 for _ in p.open()) for p in (out / "data").glob("*.jsonl")}
    if not sizes.get("train") or not sizes.get("valid"):
        raise ValueError(f"training and validation data must not be empty: {sizes}")
    (out / "lora.yaml").write_text(
        f"model: {json.dumps(model)}\ntrain: true\ndata: {json.dumps(str(out / 'data'))}\n"
        f"adapter_path: {json.dumps(str(out / 'adapters'))}\nfine_tune_type: lora\nbatch_size: 2\n"
        f"iters: {max(100, sizes['train'] * 3)}\nlearning_rate: 1.0e-5\nnum_layers: 16\nmax_seq_length: 8192\n"
        "grad_checkpoint: true\nseed: 0\n")
    return f"uvx --from mlx-lm mlx_lm.lora --config {out / 'lora.yaml'}"
