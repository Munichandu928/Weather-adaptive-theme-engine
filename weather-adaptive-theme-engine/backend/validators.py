"""Input validation and normalization utilities."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,60}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DOMAIN_RE = re.compile(
    r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"
)

VALID_ADAPTATION_MODES = {"conservative", "enhanced", "custom"}
VALID_CONTROL_MODES = {"auto", "manual"}
VALID_DARK_MODES = {"auto", "light", "dark"}
VALID_COLOR_TEMPERATURES = {"warm", "neutral", "cool"}
VALID_PERIOD_KEYS = {"sunrise", "morning", "daylight", "afternoon", "sunset", "night"}
VALID_PRIORITY_KEYS = {"manual_override", "schedule", "nighttime", "weather", "default"}
VALID_WEATHER_KEYS = {
    "sunny",
    "cloudy",
    "partly_cloudy",
    "rainy",
    "thunderstorm",
    "snow",
    "fog",
    "mist",
    "night",
}


def validate_username(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Username must be a string."
    cleaned = value.strip()
    if not USERNAME_RE.match(cleaned):
        return None, "Username must be 3-60 characters (letters, numbers, _ . -)."
    return cleaned, None


def validate_email(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Email must be a string."
    cleaned = value.strip().lower()
    if len(cleaned) > 255 or not EMAIL_RE.match(cleaned):
        return None, "Please enter a valid email address."
    return cleaned, None


def validate_password(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Password must be a string."
    if len(value) < 8:
        return None, "Password must be at least 8 characters long."
    if len(value) > 128:
        return None, "Password must be at most 128 characters long."
    return value, None


def validate_coordinates(lat: Any, lon: Any) -> tuple[tuple[float, float] | None, str | None]:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None, "Latitude and longitude must be valid numbers."
    if not (-90.0 <= lat_f <= 90.0):
        return None, "Latitude must be between -90 and 90."
    if not (-180.0 <= lon_f <= 180.0):
        return None, "Longitude must be between -180 and 180."
    return (round(lat_f, 6), round(lon_f, 6)), None


def normalize_domain(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Domain must be a string."
    raw = value.strip().lower()
    if raw.startswith(("http://", "https://")):
        raw = urlparse(raw).netloc
    raw = raw.split("/")[0].split(":")[0].strip()
    if raw.startswith("www."):
        raw = raw[4:]
    if raw == "localhost":
        return raw, None
    if not DOMAIN_RE.match(raw):
        return None, "Enter a valid domain name (e.g. example.com)."
    return raw, None


def clamp_float(value: Any, min_v: float, max_v: float, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return max(min_v, min(max_v, parsed))


def clamp_int(value: Any, min_v: int, max_v: int, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_v, min(max_v, parsed))


def validate_enum(value: Any, allowed: set[str], field_name: str) -> tuple[str | None, str | None]:
    if not isinstance(value, str) or value.strip().lower() not in allowed:
        return None, f"Invalid {field_name}. Allowed: {sorted(allowed)}."
    return value.strip().lower(), None


def sanitize_text(value: Any, max_len: int = 120) -> str:
    if value is None:
        return ""
    return str(value).strip()[:max_len]
