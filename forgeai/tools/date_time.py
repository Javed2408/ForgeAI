from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator

from forgeai.tools.registry import Tool


class DateTimeInput(BaseModel):
    timezone: str = Field("UTC", description="IANA zone, e.g. Asia/Kolkata")
    add_days: int = Field(0, ge=-3650, le=3650, description="offset from today, e.g. 30 for a delivery date")

    @field_validator("timezone")
    @classmethod
    def _zone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"unknown timezone '{v}'") from e
        return v


def now(args: DateTimeInput) -> dict:
    current = datetime.now(ZoneInfo(args.timezone))
    target = current + timedelta(days=args.add_days)
    return {"now": current.isoformat(timespec="seconds"), "target_date": target.date().isoformat(), "weekday": target.strftime("%A")}


TOOL = Tool(
    name="date_time",
    description="Current date/time in a timezone, optionally offset by N days (deadlines, delivery dates).",
    input_model=DateTimeInput,
    fn=now,
    signals=("today", "current date", "deadline", "delivery date", "due date", "how many days until", "lead time"),
)
