"""Tool registry. Each tool: name, description, Pydantic input schema, execute function,
validation (the schema) and error handling (`run` never raises)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, ValidationError


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    fn: Callable[..., Any]
    # Words in a brief/requirements that show the tool is needed (used by tool selection).
    signals: tuple[str, ...] = ()
    needs_csv: bool = False
    context: dict = field(default_factory=dict)  # runtime-bound data, e.g. allowed CSV docs

    def spec(self) -> dict:
        return {"name": self.name, "description": self.description, "input_schema": self.input_model.model_json_schema()}

    def run(self, args: dict) -> dict:
        try:
            parsed = self.input_model.model_validate(args or {})
        except ValidationError as e:
            return {"ok": False, "error": f"invalid arguments: {e.errors(include_url=False)}"}
        try:
            return {"ok": True, "result": self.fn(parsed, **self.context)}
        except Exception as e:  # tool failures are reported to the agent, never crash it
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def registry() -> dict[str, Tool]:
    from forgeai.tools import calculator, csv_lookup, date_time, weather

    tools = [csv_lookup.TOOL, calculator.TOOL, weather.TOOL, date_time.TOOL]
    return {t.name: t for t in tools}
