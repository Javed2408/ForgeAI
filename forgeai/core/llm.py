"""LLM provider abstraction.

A provider is any object with `name: str` and `chat(messages, schema=None) -> str`.
`OllamaLLM` is the real one. Tests pass their own scripted object; nothing here fakes a response.
"""
from __future__ import annotations

import json
import re
from typing import Protocol, TypeVar

import requests
from pydantic import BaseModel, ValidationError

from forgeai.core.config import Settings

SETUP_GUIDE = """\
ForgeAI needs a local Ollama server with a pulled model.
  1. Install Ollama: https://ollama.com/download
  2. Start it:        ollama serve
  3. Pull a model:    ollama pull llama3.2:3b      (any chat model works)
  4. Configure:       cp .env.example .env  and set FORGEAI_MODEL=<model name>
Check with:           python -m forgeai check"""


class LLMError(RuntimeError):
    pass


class LLMUnavailable(LLMError):
    pass


class LLM(Protocol):
    name: str

    def chat(self, messages: list[dict], schema: dict | None = None) -> str: ...


class OllamaLLM:
    def __init__(self, model: str, base_url: str, timeout: float = 300, num_ctx: int = 8192, num_predict: int = 1024):
        self.model, self.base_url, self.timeout, self.num_ctx, self.num_predict = model, base_url, timeout, num_ctx, num_predict
        self.name = f"ollama:{model}"

    def check(self) -> None:
        try:
            tags = requests.get(f"{self.base_url}/api/tags", timeout=10).json()
        except requests.RequestException as e:
            raise LLMUnavailable(f"Ollama is not reachable at {self.base_url} ({e}).\n{SETUP_GUIDE}") from e
        names = {m["name"] for m in tags.get("models", [])}
        if self.model not in names and f"{self.model}:latest" not in names:
            raise LLMUnavailable(f"Model '{self.model}' is not pulled (have: {sorted(names) or 'none'}).\n{SETUP_GUIDE}")

    def chat(self, messages: list[dict], schema: dict | None = None) -> str:
        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            # num_predict stops small models looping until the read timeout
            "options": {"temperature": 0, "seed": 7, "num_ctx": self.num_ctx, "num_predict": self.num_predict},
        }
        if schema is not None:
            body["format"] = schema
        try:
            r = requests.post(f"{self.base_url}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            raise LLMError(f"Ollama request failed: {e}") from e
        return r.json()["message"]["content"]


def get_llm(settings: Settings, role: str = "agent") -> OllamaLLM:
    model = settings.judge_model if role == "judge" else settings.model
    if not model:
        raise LLMUnavailable(f"FORGEAI_MODEL is not set.\n{SETUP_GUIDE}")
    llm = OllamaLLM(model, settings.ollama_url, settings.timeout, settings.num_ctx, settings.num_predict)
    llm.check()
    return llm


T = TypeVar("T", bound=BaseModel)


def extract_json(text: str) -> str:
    """Models sometimes wrap JSON in prose or code fences; take the outermost object."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


def chat_json(llm: LLM, system: str, user: str, model_cls: type[T], retries: int = 2) -> T:
    """Ask for JSON matching `model_cls`; on invalid output, show the model its error and retry."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    schema = model_cls.model_json_schema()
    last = ""
    for _ in range(retries + 1):
        raw = llm.chat(messages, schema)
        try:
            return model_cls.model_validate_json(extract_json(raw))
        except (ValidationError, json.JSONDecodeError, ValueError) as e:
            last = str(e)[:800]
            messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"That output was invalid: {last}\nReturn only valid JSON matching the schema."},
            ]
    raise LLMError(f"{llm.name} did not return valid {model_cls.__name__} JSON after {retries + 1} attempts: {last}")
