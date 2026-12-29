"""Context Detection Engine: evaluates weather, local time, sunrise/sunset, and priority rules."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any

from backend.db import DEFAULT_PRIORITY_ORDER

DEFAULT_SCHEDULE_MAP = [
    {"period_key": "sunrise", "label": "Sunrise", "start_hour": 6, "end_hour": 9, "enabled": True, "force_dark": False, "color_temperature": "warm", "override_theme_key": None, "intensity_override": None},
    {"period_key": "morning", "label": "Morning", "start_hour": 9, "end_hour": 12, "enabled": True, "force_dark": False, "color_temperature": "neutral", "override_theme_key": None, "intensity_override": None},
    {"period_key": "daylight", "label": "Daylight", "start_hour": 12, "end_hour": 15, "enabled": True, "force_dark": False, "color_temperature": "neutral", "override_theme_key": None, "intensity_override": None},
    {"period_key": "afternoon", "label": "Afternoon", "start_hour": 15, "end_hour": 18, "enabled": True, "force_dark": False, "color_temperature": "warm", "override_theme_key": None, "intensity_override": None},
    {"period_key": "sunset", "label": "Sunset", "start_hour": 18, "end_hour": 20, "enabled": True, "force_dark": False, "color_temperature": "warm", "override_theme_key": None, "intensity_override": None},
    {"period_key": "night", "label": "Night", "start_hour": 20, "end_hour": 6, "enabled": True, "force_dark": True, "color_temperature": "cool", "override_theme_key": None, "intensity_override": None},
]


def _hour_in_range(hour: int, start_hour: int, end_hour: int) -> bool:
    """Check whether hour (0..23) falls within [start_hour, end_hour), supporting wraparound."""
    h = hour % 24
    s = start_hour % 24
    e = end_hour % 24
    if s == e:
        return True
    if s < e:
        return s <= h < e
    return h >= s or h < e


def determine_local_datetime(
    timezone_offset: int = 0,
    now_ts: float | None = None,
    hour_override: int | None = None,
) -> datetime:
    """Return timezone-aware local datetime from an offset in seconds."""
    tz = timezone(timedelta(seconds=int(timezone_offset or 0)))
    dt = datetime.fromtimestamp(now_ts, tz=tz) if now_ts is not None else datetime.now(tz=tz)
    if hour_override is not None:
        dt = dt.replace(hour=int(hour_override) % 24, minute=0, second=0, microsecond=0)
    return dt


def classify_time_period(
    local_dt: datetime,
    sunrise_ts: int | None = None,
    sunset_ts: int | None = None,
    schedules: list[dict[str, Any]] | None = None,
    use_solar_window: bool = True,
) -> tuple[str, dict[str, Any] | None]:
    """Classify local time period using solar sunrise/sunset windows or user schedule hours."""
    sched_list = schedules if schedules else DEFAULT_SCHEDULE_MAP
    by_key = {s["period_key"]: s for s in sched_list}

    if use_solar_window and sunrise_ts and sunset_ts:
        now_ts = local_dt.timestamp()
        # Only apply solar timestamps if they fall near the current local day
        if abs(now_ts - sunrise_ts) < 90000 and abs(now_ts - sunset_ts) < 90000:
            if sunrise_ts - 1800 <= now_ts < sunrise_ts + 5400:
                return "sunrise", by_key.get("sunrise")
            if sunset_ts - 3600 <= now_ts < sunset_ts + 2700:
                return "sunset", by_key.get("sunset")
            if now_ts < sunrise_ts - 1800 or now_ts >= sunset_ts + 2700:
                return "night", by_key.get("night")

    hour = local_dt.hour
    # Check enabled user schedules in priority sequence
    for sched in sched_list:
        if not sched.get("enabled", True):
            continue
        if _hour_in_range(hour, int(sched["start_hour"]), int(sched["end_hour"])):
            return str(sched["period_key"]), sched

    # Fallback default buckets
    if 6 <= hour < 9:
        return "sunrise", by_key.get("sunrise")
    if 9 <= hour < 12:
        return "morning", by_key.get("morning")
    if 12 <= hour < 15:
        return "daylight", by_key.get("daylight")
    if 15 <= hour < 18:
        return "afternoon", by_key.get("afternoon")
    if 18 <= hour < 20:
        return "sunset", by_key.get("sunset")
    return "night", by_key.get("night")


def evaluate_context(
    weather: dict[str, Any],
    preferences: dict[str, Any] | None = None,
    schedules: list[dict[str, Any]] | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Resolve effective theme context applying configurable priority rules.

    Default priority:
      1. manual_override
      2. schedule
      3. nighttime
      4. weather
      5. default
    """
    prefs = preferences or {}
    tz_offset = int(weather.get("timezone_offset", 0))
    hour_override = weather.get("simulated_hour")
    local_dt = determine_local_datetime(tz_offset, now_ts=now_ts, hour_override=hour_override)

    time_enabled = bool(prefs.get("time_enabled", True))
    weather_enabled = bool(prefs.get("weather_enabled", True))
    control_mode = str(prefs.get("control_mode", "auto")).lower()
    dark_mode_pref = str(prefs.get("dark_mode", "auto")).lower()
    color_temp = str(prefs.get("color_temperature", "neutral")).lower()
    intensity = float(prefs.get("theme_intensity", 0.70))
    brightness_offset = float(prefs.get("brightness_offset", 0.00))
    adaptation_mode = str(prefs.get("adaptation_mode", "enhanced")).lower()
    manual_theme_key = prefs.get("manual_theme_key")
    priority_order = prefs.get("priority_order") or DEFAULT_PRIORITY_ORDER

    raw_weather_condition = str(weather.get("weather_condition", "partly_cloudy")).lower()
    temperature_c = float(weather.get("temperature_c", 20.0))

    time_period, active_schedule = classify_time_period(
        local_dt=local_dt,
        sunrise_ts=weather.get("sunrise"),
        sunset_ts=weather.get("sunset"),
        schedules=schedules,
        use_solar_window=(hour_override is None),
    )

    effective_condition = "partly_cloudy"
    is_dark = False
    decision_source = "default"
    reasons: list[str] = []

    # Resolve theme decision according to priority_order
    decided = False
    for rule in priority_order:
        if decided:
            break

        if rule == "manual_override":
            if control_mode == "manual" and manual_theme_key:
                effective_condition = str(manual_theme_key).lower()
                decision_source = "manual_override"
                reasons.append(f"Manual override selected '{effective_condition}'.")
                decided = True

        elif rule == "schedule":
            if time_enabled and active_schedule and active_schedule.get("enabled", True):
                if active_schedule.get("override_theme_key"):
                    effective_condition = str(active_schedule["override_theme_key"]).lower()
                    decision_source = "schedule"
                    reasons.append(
                        f"Schedule period '{time_period}' overrides theme to '{effective_condition}'."
                    )
                    decided = True
                # Apply subtle schedule modifiers even when weather chooses base condition
                if active_schedule.get("intensity_override") is not None:
                    intensity = float(active_schedule["intensity_override"])
                if color_temp == "neutral" and active_schedule.get("color_temperature"):
                    color_temp = str(active_schedule["color_temperature"]).lower()

        elif rule == "nighttime":
            if time_enabled and time_period == "night":
                is_dark = True
                if weather_enabled and raw_weather_condition in {"rainy", "thunderstorm", "snow", "fog"}:
                    effective_condition = raw_weather_condition
                    reasons.append(
                        f"Nighttime dark mode combined with {raw_weather_condition} weather."
                    )
                else:
                    effective_condition = "night"
                    reasons.append("Automatic nighttime preference activated.")
                decision_source = "nighttime"
                decided = True

        elif rule == "weather":
            if weather_enabled:
                effective_condition = raw_weather_condition
                decision_source = "weather"
                reasons.append(
                    f"Weather condition '{raw_weather_condition}' at {temperature_c:.1f}°C."
                )
                decided = True

        elif rule == "default":
            effective_condition = "partly_cloudy"
            decision_source = "default"
            reasons.append("Default balanced theme fallback applied.")
            decided = True

    # User explicit dark/light preference ALWAYS wins over automatic nighttime
    if dark_mode_pref == "dark":
        is_dark = True
        reasons.append("User dark mode preference enforced.")
    elif dark_mode_pref == "light":
        is_dark = False
        reasons.append("User light mode preference enforced.")
    elif time_enabled and active_schedule and active_schedule.get("force_dark"):
        is_dark = True

    if effective_condition == "night" and dark_mode_pref != "light":
        is_dark = True

    return {
        "effective_condition": effective_condition,
        "weather_condition": raw_weather_condition,
        "temperature_c": temperature_c,
        "time_period": time_period,
        "local_time_iso": local_dt.isoformat(),
        "local_time_display": local_dt.strftime("%H:%M"),
        "is_dark": is_dark,
        "adaptation_mode": adaptation_mode,
        "control_mode": control_mode,
        "color_temperature": color_temp,
        "theme_intensity": round(intensity, 2),
        "brightness_offset": round(brightness_offset, 2),
        "decision_source": decision_source,
        "priority_order": list(priority_order),
        "explanation": " ".join(reasons),
    }
