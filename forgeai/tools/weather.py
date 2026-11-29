from __future__ import annotations

import requests
from pydantic import BaseModel, Field

from forgeai.tools.registry import Tool


class WeatherInput(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


def current_weather(args: WeatherInput) -> dict:
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={"latitude": args.latitude, "longitude": args.longitude, "current": "temperature_2m,wind_speed_10m,precipitation"},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()
    return {"current": data.get("current", {}), "units": data.get("current_units", {})}


TOOL = Tool(
    name="weather",
    description="Current weather from the keyless Open-Meteo API for a latitude/longitude.",
    input_model=WeatherInput,
    fn=current_weather,
    signals=("weather", "temperature", "forecast", "wind", "rain", "sea state"),
)
