"""Deterministic HSL-based Dynamic Theme Generation Engine.

Combines weather condition presets, continuous temperature-to-hue mapping,
time-of-day atmospheric tinting, adaptation mode, and user preferences,
then validates/fixes every palette against WCAG 2.1 AA contrast rules.
"""

from __future__ import annotations

import hashlib
from typing import Any

from backend.services.accessibility_engine import (
    clamp,
    hsl_to_hex,
    pick_readable_text_on,
    validate_and_fix_palette,
)

# Distinct presets defining atmospheric hue, saturation, and lightness anchors
CONDITION_PRESETS: dict[str, dict[str, Any]] = {
    "sunny": {
        "display_name": "Sunlit Amber",
        "base_hue": 38.0,
        "secondary_shift": 148.0,
        "accent_shift": -16.0,
        "sat": 68.0,
        "bg_sat": 36.0,
        "bg_light": 96.5,
        "dark_bg_light": 11.0,
        "temp_blend": 0.30,
    },
    "partly_cloudy": {
        "display_name": "Breezy Sky",
        "base_hue": 196.0,
        "secondary_shift": -36.0,
        "accent_shift": -162.0,
        "sat": 54.0,
        "bg_sat": 24.0,
        "bg_light": 96.5,
        "dark_bg_light": 11.5,
        "temp_blend": 0.35,
    },
    "cloudy": {
        "display_name": "Overcast Slate",
        "base_hue": 214.0,
        "secondary_shift": -28.0,
        "accent_shift": 26.0,
        "sat": 26.0,
        "bg_sat": 14.0,
        "bg_light": 95.0,
        "dark_bg_light": 12.0,
        "temp_blend": 0.25,
    },
    "rainy": {
        "display_name": "Monsoon Indigo",
        "base_hue": 212.0,
        "secondary_shift": -24.0,
        "accent_shift": -32.0,
        "sat": 58.0,
        "bg_sat": 26.0,
        "bg_light": 94.5,
        "dark_bg_light": 10.5,
        "temp_blend": 0.20,
    },
    "thunderstorm": {
        "display_name": "Storm Electric",
        "base_hue": 252.0,
        "secondary_shift": -42.0,
        "accent_shift": -198.0,
        "sat": 62.0,
        "bg_sat": 22.0,
        "bg_light": 94.0,
        "dark_bg_light": 9.5,
        "temp_blend": 0.15,
    },
    "snow": {
        "display_name": "Alpine Frost",
        "base_hue": 202.0,
        "secondary_shift": 22.0,
        "accent_shift": 145.0,
        "sat": 50.0,
        "bg_sat": 32.0,
        "bg_light": 97.5,
        "dark_bg_light": 11.0,
        "temp_blend": 0.25,
    },
    "fog": {
        "display_name": "Silver Fog",
        "base_hue": 190.0,
        "secondary_shift": 24.0,
        "accent_shift": -140.0,
        "sat": 18.0,
        "bg_sat": 10.0,
        "bg_light": 95.2,
        "dark_bg_light": 12.5,
        "temp_blend": 0.20,
    },
    "mist": {
        "display_name": "Coastal Mist",
        "base_hue": 176.0,
        "secondary_shift": 28.0,
        "accent_shift": 18.0,
        "sat": 34.0,
        "bg_sat": 18.0,
        "bg_light": 95.8,
        "dark_bg_light": 11.5,
        "temp_blend": 0.25,
    },
    "night": {
        "display_name": "Starlit Night",
        "base_hue": 232.0,
        "secondary_shift": -28.0,
        "accent_shift": -186.0,
        "sat": 54.0,
        "bg_sat": 26.0,
        "bg_light": 94.5,
        "dark_bg_light": 9.5,
        "temp_blend": 0.20,
    },
}

TIME_PERIOD_MODIFIERS: dict[str, dict[str, float]] = {
    "sunrise": {"hue_shift": -14.0, "sat_mult": 1.04, "light_shift": 0.5},
    "morning": {"hue_shift": 0.0, "sat_mult": 1.00, "light_shift": 1.0},
    "daylight": {"hue_shift": 4.0, "sat_mult": 0.96, "light_shift": 1.2},
    "afternoon": {"hue_shift": -8.0, "sat_mult": 1.02, "light_shift": 0.0},
    "sunset": {"hue_shift": -24.0, "sat_mult": 1.12, "light_shift": -1.0},
    "night": {"hue_shift": 14.0, "sat_mult": 0.94, "light_shift": -2.0},
}

COLOR_TEMP_OFFSETS: dict[str, float] = {
    "warm": -16.0,     # nudges toward amber/coral
    "neutral": 0.0,
    "cool": 18.0,      # nudges toward cyan/indigo
}

MODE_SAT_MULTIPLIER: dict[str, float] = {
    "conservative": 0.52,
    "enhanced": 1.0,
    "custom": 1.08,
}


def temperature_to_hue(temp_c: float) -> float:
    """Continuous mathematical mapping from temperature (-15°C..45°C) to hue (240°..0°)."""
    t = clamp(float(temp_c), -15.0, 45.0)
    return 240.0 - ((t + 15.0) / 60.0) * 240.0


def _blend_hues(base_h: float, target_h: float, weight: float) -> float:
    """Shortest-arc circular interpolation between two hue angles in degrees."""
    diff = ((target_h - base_h + 180.0) % 360.0) - 180.0
    return (base_h + diff * clamp(weight, 0.0, 1.0)) % 360.0


def _theme_name(condition: str, time_period: str, is_dark: bool, mode: str) -> str:
    preset = CONDITION_PRESETS.get(condition, CONDITION_PRESETS["partly_cloudy"])
    period_label = time_period.replace("_", " ").title()
    tone = "Dark" if is_dark else "Light"
    if mode == "conservative":
        return f"{preset['display_name']} Subtle ({tone})"
    return f"{preset['display_name']} · {period_label} ({tone})"


def generate_theme(context: dict[str, Any]) -> dict[str, Any]:
    """Deterministically generate a complete WCAG-validated theme object from context."""
    condition = str(context.get("effective_condition", "partly_cloudy")).lower()
    if condition not in CONDITION_PRESETS:
        condition = "partly_cloudy"

    time_period = str(context.get("time_period", "morning")).lower()
    if time_period not in TIME_PERIOD_MODIFIERS:
        time_period = "morning"

    temperature_c = float(context.get("temperature_c", 20.0))
    is_dark = bool(context.get("is_dark", False))
    adaptation_mode = str(context.get("adaptation_mode", "enhanced")).lower()
    if adaptation_mode not in MODE_SAT_MULTIPLIER:
        adaptation_mode = "enhanced"

    color_temp = str(context.get("color_temperature", "neutral")).lower()
    temp_offset = COLOR_TEMP_OFFSETS.get(color_temp, 0.0)
    intensity = clamp(float(context.get("theme_intensity", 0.70)), 0.0, 1.0)
    brightness_offset = clamp(float(context.get("brightness_offset", 0.0)), -0.30, 0.30)

    preset = CONDITION_PRESETS[condition]
    time_mod = TIME_PERIOD_MODIFIERS[time_period]
    mode_mult = MODE_SAT_MULTIPLIER[adaptation_mode]

    # Effective saturation scale driven by intensity + adaptation mode
    sat_scale = (0.35 + 0.85 * intensity) * mode_mult * time_mod["sat_mult"]

    # Primary hue blends preset atmosphere + physical temperature hue + time + user warmth/coolness
    temp_hue = temperature_to_hue(temperature_c)
    blended_hue = _blend_hues(preset["base_hue"], temp_hue, preset["temp_blend"])
    primary_hue = (blended_hue + time_mod["hue_shift"] + temp_offset) % 360.0
    secondary_hue = (primary_hue + preset["secondary_shift"]) % 360.0
    accent_hue = (primary_hue + preset["accent_shift"]) % 360.0

    primary_sat = clamp(preset["sat"] * sat_scale, 10.0, 88.0)
    bg_sat = clamp(preset["bg_sat"] * (0.25 + 0.75 * intensity) * mode_mult, 4.0, 42.0)

    brightness_shift = brightness_offset * 16.0  # up to +/- 4.8% lightness shift

    if is_dark:
        bg_l = clamp(preset["dark_bg_light"] + time_mod["light_shift"] * 0.4 + brightness_shift, 6.0, 18.0)
        surface_l = clamp(bg_l + 4.5, 10.0, 23.0)
        card_l = clamp(bg_l + 8.0, 13.0, 27.0)
        border_l = clamp(bg_l + 18.0, 22.0, 38.0)

        primary = hsl_to_hex(primary_hue, clamp(primary_sat + 8.0, 30.0, 86.0), 64.0)
        secondary = hsl_to_hex(secondary_hue, clamp(primary_sat * 0.85, 22.0, 76.0), 62.0)
        accent = hsl_to_hex(accent_hue, clamp(primary_sat + 12.0, 40.0, 90.0), 60.0)
        bg = hsl_to_hex(primary_hue, bg_sat, bg_l)
        surface = hsl_to_hex(primary_hue, clamp(bg_sat + 4.0, 6.0, 40.0), surface_l)
        card_bg = hsl_to_hex(primary_hue, clamp(bg_sat + 6.0, 8.0, 44.0), card_l)
        border = hsl_to_hex(primary_hue, clamp(bg_sat * 0.9, 8.0, 36.0), border_l)

        text_primary = hsl_to_hex(primary_hue, 18.0, 94.0)
        text_secondary = hsl_to_hex(primary_hue, 14.0, 80.0)
        text_muted = hsl_to_hex(primary_hue, 12.0, 68.0)
        link = hsl_to_hex(primary_hue, clamp(primary_sat + 14.0, 45.0, 92.0), 72.0)
        button_bg = hsl_to_hex(primary_hue, clamp(primary_sat + 10.0, 38.0, 88.0), 58.0)
        button_hover = hsl_to_hex(primary_hue, clamp(primary_sat + 12.0, 42.0, 90.0), 66.0)
        focus_ring = hsl_to_hex(accent_hue, 90.0, 68.0)
    else:
        bg_l = clamp(preset["bg_light"] + time_mod["light_shift"] * 0.4 + brightness_shift, 89.0, 98.5)
        surface_l = clamp(bg_l - 3.0, 85.0, 96.0)
        card_l = 100.0 if adaptation_mode == "conservative" else clamp(bg_l + 2.0, 94.0, 99.5)
        border_l = clamp(bg_l - 13.0, 74.0, 88.0)

        primary = hsl_to_hex(primary_hue, clamp(primary_sat + 6.0, 26.0, 84.0), 40.0)
        secondary = hsl_to_hex(secondary_hue, clamp(primary_sat * 0.85, 22.0, 76.0), 42.0)
        accent = hsl_to_hex(accent_hue, clamp(primary_sat + 10.0, 36.0, 88.0), 44.0)
        bg = hsl_to_hex(primary_hue, bg_sat, bg_l)
        surface = hsl_to_hex(primary_hue, clamp(bg_sat + 4.0, 6.0, 42.0), surface_l)
        card_bg = hsl_to_hex(primary_hue, clamp(bg_sat * 0.45, 2.0, 20.0), card_l)
        border = hsl_to_hex(primary_hue, clamp(bg_sat * 0.9, 6.0, 34.0), border_l)

        text_primary = hsl_to_hex(primary_hue, 26.0, 12.0)
        text_secondary = hsl_to_hex(primary_hue, 20.0, 26.0)
        text_muted = hsl_to_hex(primary_hue, 14.0, 38.0)
        link = hsl_to_hex(primary_hue, clamp(primary_sat + 12.0, 38.0, 86.0), 34.0)
        button_bg = hsl_to_hex(primary_hue, clamp(primary_sat + 10.0, 34.0, 86.0), 38.0)
        button_hover = hsl_to_hex(primary_hue, clamp(primary_sat + 12.0, 36.0, 88.0), 31.0)
        focus_ring = hsl_to_hex(accent_hue, 88.0, 40.0)

    raw_palette = {
        "primary": primary,
        "secondary": secondary,
        "accent": accent,
        "accent_text": pick_readable_text_on(accent),
        "bg": bg,
        "surface": surface,
        "card_bg": card_bg,
        "text_primary": text_primary,
        "text_secondary": text_secondary,
        "text_muted": text_muted,
        "border": border,
        "link": link,
        "button_bg": button_bg,
        "button_text": pick_readable_text_on(button_bg),
        "button_hover": button_hover,
        "focus_ring": focus_ring,
    }

    validated_palette, wcag_report = validate_and_fix_palette(raw_palette)

    # Deterministic fingerprint so identical inputs always yield the exact same ID/palette
    fingerprint_src = (
        f"{condition}|{time_period}|{temperature_c:.1f}|{int(is_dark)}|"
        f"{adaptation_mode}|{color_temp}|{intensity:.2f}|{brightness_offset:.2f}"
    )
    theme_id = hashlib.sha256(fingerprint_src.encode("utf-8")).hexdigest()[:12]

    css_variables = {
        f"--wate-{key.replace('_', '-')}": val for key, val in validated_palette.items()
    }

    return {
        "theme_id": theme_id,
        "name": _theme_name(condition, time_period, is_dark, adaptation_mode),
        "condition": condition,
        "time_period": time_period,
        "temperature_c": round(temperature_c, 1),
        "base_hue_deg": round(primary_hue, 1),
        "is_dark": is_dark,
        "adaptation_mode": adaptation_mode,
        "color_temperature": color_temp,
        "theme_intensity": round(intensity, 2),
        "brightness_offset": round(brightness_offset, 2),
        "decision_source": context.get("decision_source", "weather"),
        "explanation": context.get("explanation", ""),
        "palette": validated_palette,
        "css_variables": css_variables,
        "wcag_report": wcag_report,
    }
