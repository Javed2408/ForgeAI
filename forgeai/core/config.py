"""Settings come from environment variables (optionally a local .env). Nothing model-specific is hardcoded."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

MAX_ITERATIONS = 3  # hard cap required by the assignment


def load_dotenv(path: str | Path = ".env") -> None:
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    model: str | None
    judge_model: str | None
    ollama_url: str
    timeout: float
    num_ctx: int
    num_predict: int
    threshold: float
    max_iterations: int
    judge_swap: bool


def get_settings() -> Settings:
    load_dotenv()
    model = os.getenv("FORGEAI_MODEL") or None
    return Settings(
        model=model,
        judge_model=os.getenv("FORGEAI_JUDGE_MODEL") or model,
        ollama_url=os.getenv("FORGEAI_OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        timeout=float(os.getenv("FORGEAI_TIMEOUT", "300")),
        num_ctx=int(os.getenv("FORGEAI_NUM_CTX", "8192")),
        num_predict=int(os.getenv("FORGEAI_NUM_PREDICT", "1024")),
        threshold=float(os.getenv("FORGEAI_EVAL_THRESHOLD", "0.8")),
        max_iterations=min(MAX_ITERATIONS, int(os.getenv("FORGEAI_MAX_ITERATIONS", str(MAX_ITERATIONS)))),
        judge_swap=os.getenv("FORGEAI_JUDGE_SWAP", "1") != "0",
    )
