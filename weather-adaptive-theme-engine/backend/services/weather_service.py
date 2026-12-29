"""OpenWeather API integration, condition classification, 15-min caching, fallback & demo data."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests

# Demo presets — explicitly flagged with is_demo=True and source="demo".
DEMO_WEATHER_PRESETS: dict[str, dict[str, Any]] = {
    "sunny": {
        "city": "Bengaluru (Demo)",
        "country": "IN",
        "lat": 12.9716,
        "lon": 77.5946,
        "temperature_c": 29.5,
        "feels_like_c": 30.8,
        "humidity": 42,
        "cloud_coverage": 8,
        "wind_speed_ms": 2.9,
        "condition_code": 800,
        "description": "clear sky",
        "weather_condition": "sunny",
        "timezone_offset": 19800,
    },
    "partly_cloudy": {
        "city": "Lisbon (Demo)",
        "country": "PT",
        "lat": 38.7223,
        "lon": -9.1393,
        "temperature_c": 21.0,
        "feels_like_c": 20.6,
        "humidity": 56,
        "cloud_coverage": 38,
        "wind_speed_ms": 4.2,
        "condition_code": 802,
        "description": "scattered clouds",
        "weather_condition": "partly_cloudy",
        "timezone_offset": 0,
    },
    "cloudy": {
        "city": "London (Demo)",
        "country": "GB",
        "lat": 51.5072,
        "lon": -0.1276,
        "temperature_c": 14.2,
        "feels_like_c": 13.5,
        "humidity": 71,
        "cloud_coverage": 90,
        "wind_speed_ms": 5.1,
        "condition_code": 804,
        "description": "overcast clouds",
        "weather_condition": "cloudy",
        "timezone_offset": 0,
    },
    "rainy": {
        "city": "Mumbai (Demo)",
        "country": "IN",
        "lat": 19.076,
        "lon": 72.8777,
        "temperature_c": 24.4,
        "feels_like_c": 25.7,
        "humidity": 88,
        "cloud_coverage": 96,
        "wind_speed_ms": 6.4,
        "condition_code": 501,
        "description": "moderate rain",
        "weather_condition": "rainy",
        "timezone_offset": 19800,
    },
    "thunderstorm": {
        "city": "Singapore (Demo)",
        "country": "SG",
        "lat": 1.3521,
        "lon": 103.8198,
        "temperature_c": 26.8,
        "feels_like_c": 29.4,
        "humidity": 92,
        "cloud_coverage": 100,
        "wind_speed_ms": 9.8,
        "condition_code": 211,
        "description": "thunderstorm",
        "weather_condition": "thunderstorm",
        "timezone_offset": 28800,
    },
    "snow": {
        "city": "Reykjavik (Demo)",
        "country": "IS",
        "lat": 64.1466,
        "lon": -21.9426,
        "temperature_c": -3.5,
        "feels_like_c": -8.2,
        "humidity": 80,
        "cloud_coverage": 92,
        "wind_speed_ms": 7.5,
        "condition_code": 601,
        "description": "snow",
        "weather_condition": "snow",
        "timezone_offset": 0,
    },
    "fog": {
        "city": "San Francisco (Demo)",
        "country": "US",
        "lat": 37.7749,
        "lon": -122.4194,
        "temperature_c": 12.6,
        "feels_like_c": 12.0,
        "humidity": 94,
        "cloud_coverage": 85,
        "wind_speed_ms": 3.1,
        "condition_code": 741,
        "description": "dense fog",
        "weather_condition": "fog",
        "timezone_offset": -25200,
    },
    "mist": {
        "city": "Darjeeling (Demo)",
        "country": "IN",
        "lat": 27.041,
        "lon": 88.2663,
        "temperature_c": 11.4,
        "feels_like_c": 10.6,
        "humidity": 86,
        "cloud_coverage": 72,
        "wind_speed_ms": 2.4,
        "condition_code": 701,
        "description": "light mist",
        "weather_condition": "mist",
        "timezone_offset": 19800,
    },
}


def classify_condition_code(code: int, cloud_coverage: int | None = None) -> str:
    """Map an OpenWeather condition ID to one of the supported weather categories."""
    try:
        code_i = int(code)
    except (TypeError, ValueError):
        return "cloudy"

    if 200 <= code_i < 300:
        return "thunderstorm"
    if 300 <= code_i < 600:
        return "rainy"
    if 600 <= code_i < 700:
        return "snow"
    if code_i == 701 or code_i in {721, 731, 751, 761}:
        return "mist"
    if 700 <= code_i < 800:
        return "fog"
    if code_i == 800:
        return "sunny"
    if code_i in {801, 802}:
        return "partly_cloudy"
    if code_i in {803, 804}:
        return "cloudy"
    if cloud_coverage is not None:
        if cloud_coverage >= 75:
            return "cloudy"
        if cloud_coverage >= 25:
            return "partly_cloudy"
        return "sunny"
    return "partly_cloudy"


def validate_openweather_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an OpenWeather /data/2.5/weather response payload."""
    if not isinstance(payload, dict):
        raise ValueError("Invalid weather API payload type.")

    main = payload.get("main")
    weather_list = payload.get("weather")
    if not isinstance(main, dict) or "temp" not in main:
        raise ValueError("Weather payload missing main.temp field.")
    if not isinstance(weather_list, list) or not weather_list:
        raise ValueError("Weather payload missing weather conditions array.")

    primary = weather_list[0] or {}
    condition_code = int(primary.get("id", 800))
    description = str(primary.get("description") or primary.get("main") or "unknown").strip()

    clouds = payload.get("clouds") or {}
    cloud_coverage = int(max(0, min(100, float(clouds.get("all", 0)))))

    wind = payload.get("wind") or {}
    sys_info = payload.get("sys") or {}
    coord = payload.get("coord") or {}

    temp_c = round(float(main["temp"]), 1)
    if not (-90.0 <= temp_c <= 65.0):
        raise ValueError("Weather API returned out-of-range temperature.")

    humidity = int(max(0, min(100, float(main.get("humidity", 50)))))
    condition_key = classify_condition_code(condition_code, cloud_coverage)

    return {
        "city": str(payload.get("name") or "Unknown location"),
        "country": str(sys_info.get("country") or ""),
        "lat": round(float(coord.get("lat", 0.0)), 4),
        "lon": round(float(coord.get("lon", 0.0)), 4),
        "temperature_c": temp_c,
        "feels_like_c": round(float(main.get("feels_like", temp_c)), 1),
        "humidity": humidity,
        "cloud_coverage": cloud_coverage,
        "wind_speed_ms": round(float(wind.get("speed", 0.0)), 1),
        "condition_code": condition_code,
        "description": description,
        "weather_condition": condition_key,
        "sunrise": int(sys_info["sunrise"]) if sys_info.get("sunrise") else None,
        "sunset": int(sys_info["sunset"]) if sys_info.get("sunset") else None,
        "timezone_offset": int(payload.get("timezone", 0)),
        "observed_at": int(payload.get("dt") or time.time()),
        "fetched_at": int(time.time()),
        "source": "openweather",
        "is_cached": False,
        "is_fallback": False,
        "is_demo": False,
    }


class WeatherCache:
    """Thread-safe in-memory TTL cache for weather responses."""

    def __init__(self, ttl_seconds: int = 900) -> None:
        self.ttl_seconds = max(30, int(ttl_seconds))
        self._lock = threading.Lock()
        self._store: dict[str, tuple[float, dict[str, Any]]] = {}

    def get(self, key: str) -> dict[str, Any] | None:
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, data = entry
            if now >= expires_at:
                self._store.pop(key, None)
                return None
            copy = dict(data)
            copy["is_cached"] = True
            return copy

    def set(self, key: str, value: dict[str, Any]) -> None:
        with self._lock:
            self._store[key] = (time.time() + self.ttl_seconds, dict(value))

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class WeatherService:
    """Fetches, validates, caches, and gracefully falls back for weather data."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openweathermap.org/data/2.5/weather",
        cache_ttl_seconds: int = 900,
        timeout_seconds: int = 6,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self.cache = WeatherCache(ttl_seconds=cache_ttl_seconds)

    def _is_key_configured(self) -> bool:
        return bool(self.api_key) and not self.api_key.startswith("replace-with-")

    def build_cache_key(
        self, city: str | None = None, lat: float | None = None, lon: float | None = None
    ) -> str:
        if lat is not None and lon is not None:
            return f"coord:{lat:.2f},{lon:.2f}"
        if city:
            return f"city:{city.strip().lower()}"
        return "default:global"

    def get_demo_weather(self, condition: str = "sunny", hour_override: int | None = None) -> dict[str, Any]:
        """Return explicit simulated weather without making any external API request."""
        key = (condition or "sunny").strip().lower()
        base = DEMO_WEATHER_PRESETS.get(key, DEMO_WEATHER_PRESETS["sunny"])
        now = int(time.time())
        tz_offset = int(base.get("timezone_offset", 0))
        # Calculate realistic local sunrise (06:15) and sunset (18:30) for current UTC day
        local_day_start = ((now + tz_offset) // 86400) * 86400 - tz_offset
        sunrise = local_day_start + (6 * 3600) + (15 * 60)
        sunset = local_day_start + (18 * 3600) + (30 * 60)

        data = dict(base)
        data.update(
            {
                "sunrise": sunrise,
                "sunset": sunset,
                "observed_at": now,
                "fetched_at": now,
                "source": "demo",
                "is_cached": False,
                "is_fallback": False,
                "is_demo": True,
            }
        )
        if hour_override is not None:
            data["simulated_hour"] = int(hour_override) % 24
        return data

    def build_fallback_weather(
        self,
        reason: str,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> dict[str, Any]:
        """Return a safe, explicitly marked fallback weather record when live API is unavailable."""
        now = int(time.time())
        return {
            "city": city or "Fallback (Offline)",
            "country": "",
            "lat": round(lat, 4) if lat is not None else None,
            "lon": round(lon, 4) if lon is not None else None,
            "temperature_c": 20.0,
            "feels_like_c": 20.0,
            "humidity": 55,
            "cloud_coverage": 30,
            "wind_speed_ms": 2.0,
            "condition_code": 801,
            "description": "weather service unavailable (using balanced fallback)",
            "weather_condition": "partly_cloudy",
            "sunrise": None,
            "sunset": None,
            "timezone_offset": 0,
            "observed_at": now,
            "fetched_at": now,
            "source": "fallback",
            "is_cached": False,
            "is_fallback": True,
            "is_demo": False,
            "fallback_reason": reason,
        }

    def fetch_current_weather(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        bypass_cache: bool = False,
    ) -> dict[str, Any]:
        """Fetch live weather with caching, validation, and graceful fallback."""
        if not city and (lat is None or lon is None):
            return self.build_fallback_weather("No city or coordinates provided.")

        cache_key = self.build_cache_key(city=city, lat=lat, lon=lon)
        if not bypass_cache:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached

        if not self._is_key_configured():
            return self.build_fallback_weather(
                "OPENWEATHER_API_KEY is not configured on the backend.",
                city=city,
                lat=lat,
                lon=lon,
            )

        params: dict[str, Any] = {
            "appid": self.api_key,
            "units": "metric",
        }
        if lat is not None and lon is not None:
            params["lat"] = lat
            params["lon"] = lon
        else:
            params["q"] = city.strip()

        try:
            resp = requests.get(
                self.base_url, params=params, timeout=self.timeout_seconds
            )
            if resp.status_code == 404:
                return self.build_fallback_weather(
                    f"City '{city}' was not found by OpenWeather.",
                    city=city,
                    lat=lat,
                    lon=lon,
                )
            if resp.status_code == 401:
                return self.build_fallback_weather(
                    "OpenWeather API key was rejected (401).",
                    city=city,
                    lat=lat,
                    lon=lon,
                )
            if resp.status_code == 429:
                return self.build_fallback_weather(
                    "OpenWeather API rate limit reached (429).",
                    city=city,
                    lat=lat,
                    lon=lon,
                )
            resp.raise_for_status()
            normalized = validate_openweather_payload(resp.json())
            self.cache.set(cache_key, normalized)
            return normalized
        except requests.Timeout:
            return self.build_fallback_weather(
                "Weather API request timed out.", city=city, lat=lat, lon=lon
            )
        except requests.RequestException as exc:
            return self.build_fallback_weather(
                f"Weather API network error: {exc.__class__.__name__}.",
                city=city,
                lat=lat,
                lon=lon,
            )
        except ValueError as exc:
            return self.build_fallback_weather(
                f"Weather API response validation failed: {exc}",
                city=city,
                lat=lat,
                lon=lon,
            )
