"""Local model providers. Anything with chat() and embed() works."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Protocol

from .config import ModelConfig


class ProviderError(RuntimeError):
    pass


class Provider(Protocol):
    def chat(self, model: ModelConfig, messages: list[dict], schema: dict, seed: int) -> str: ...
    def embed(self, model: str, text: str) -> list[float]: ...


class OllamaProvider:
    def __init__(self, url: str = "http://127.0.0.1:11434", timeout: int = 1200):
        self.url, self.timeout = url.rstrip("/"), timeout

    def _post(self, path: str, body: dict) -> dict:
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read())
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as exc:
            detail = exc.read().decode()[:300] if isinstance(exc, urllib.error.HTTPError) else str(exc)
            raise ProviderError(f"ollama {path}: {detail}") from exc

    def chat(self, model: ModelConfig, messages: list[dict], schema: dict, seed: int) -> str:
        body = {"model": model.name, "messages": messages, "stream": False, "format": schema, "keep_alive": "30m",
                "options": {"temperature": model.temperature, "seed": seed, "num_ctx": model.num_ctx,
                            "num_predict": model.num_predict}}
        if model.name.startswith("gpt-oss"):
            body["think"] = "medium"
        reply = self._post("/api/chat", body)
        if reply.get("done_reason") == "length":
            raise ProviderError("answer truncated at num_predict")
        return reply["message"]["content"]

    def embed(self, model: str, text: str) -> list[float]:
        return self._post("/api/embed", {"model": model, "input": text[:8000], "truncate": True})["embeddings"][0]

    def models(self) -> dict[str, str]:
        """name -> digest, recorded as provenance."""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=10) as response:
                return {m["name"]: m["digest"] for m in json.loads(response.read())["models"]}
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ProviderError(f"cannot reach Ollama at {self.url}: {exc}") from exc


def extract_json(text: str) -> dict:
    """Tolerate fences or chatter around the JSON object."""
    decoder = json.JSONDecoder(strict=False)
    text = re.sub(r"<think>[\s\S]*?</think>", "", text)
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ProviderError("no JSON object in model answer")
