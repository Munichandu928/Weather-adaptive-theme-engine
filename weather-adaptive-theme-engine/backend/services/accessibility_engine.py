"""WCAG 2.1 AA accessibility engine: color conversions, luminance, contrast, auto-fix."""

from __future__ import annotations

import colorsys
from typing import Any


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def hsl_to_hex(h: float, s: float, l: float) -> str:
    """Convert HSL (h in 0..360, s/l in 0..100) to uppercase #RRGGBB."""
    h_norm = (h % 360.0) / 360.0
    s_norm = clamp(s, 0.0, 100.0) / 100.0
    l_norm = clamp(l, 0.0, 100.0) / 100.0
    r, g, b = colorsys.hls_to_rgb(h_norm, l_norm, s_norm)
    return f"#{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Parse #RGB or #RRGGBB into (r, g, b) integers in 0..255."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    return (
        int(cleaned[0:2], 16),
        int(cleaned[2:4], 16),
        int(cleaned[4:6], 16),
    )


def hex_to_hsl(hex_color: str) -> tuple[float, float, float]:
    """Convert #RRGGBB to HSL tuple (h 0..360, s 0..100, l 0..100)."""
    r, g, b = hex_to_rgb(hex_color)
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    return (round(h * 360.0, 2), round(s * 100.0, 2), round(l * 100.0, 2))


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for an sRGB hex color."""
    r, g, b = hex_to_rgb(hex_color)

    def _channel(c: int) -> float:
        srgb = c / 255.0
        return srgb / 12.92 if srgb <= 0.03928 else ((srgb + 0.055) / 1.055) ** 2.4

    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(color_a: str, color_b: str) -> float:
    """Return WCAG 2.1 contrast ratio between two hex colors (1.0 to 21.0)."""
    la = relative_luminance(color_a)
    lb = relative_luminance(color_b)
    lighter = max(la, lb)
    darker = min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    min_ratio: float = 4.5,
) -> tuple[str, float, bool]:
    """Adjust foreground lightness while preserving hue/saturation until contrast >= min_ratio.

    Returns (adjusted_hex, achieved_ratio, was_adjusted).
    """
    current_ratio = contrast_ratio(fg_hex, bg_hex)
    if current_ratio >= min_ratio:
        return fg_hex.upper(), current_ratio, False

    h, s, l = hex_to_hsl(fg_hex)
    bg_lum = relative_luminance(bg_hex)

    # Pick direction: darken on light backgrounds, lighten on dark backgrounds.
    directions = [-1, 1] if bg_lum > 0.36 else [1, -1]

    best_hex = fg_hex.upper()
    best_ratio = current_ratio

    for direction in directions:
        test_l = l
        for _ in range(100):
            test_l = clamp(test_l + direction * 1.5, 0.0, 100.0)
            candidate = hsl_to_hex(h, s, test_l)
            ratio = contrast_ratio(candidate, bg_hex)
            if ratio > best_ratio:
                best_hex = candidate
                best_ratio = ratio
            if ratio >= min_ratio:
                return candidate, ratio, True
            if test_l in (0.0, 100.0):
                break

    # Absolute guarantee fallback (pure white or near-black)
    fallback = "#0A0D12" if contrast_ratio("#0A0D12", bg_hex) >= contrast_ratio("#FFFFFF", bg_hex) else "#FFFFFF"
    return fallback, contrast_ratio(fallback, bg_hex), True


def pick_readable_text_on(bg_hex: str, dark_candidate: str = "#111827", light_candidate: str = "#F9FAFB") -> str:
    """Select whichever text candidate gives stronger WCAG contrast against bg_hex."""
    dark_ratio = contrast_ratio(dark_candidate, bg_hex)
    light_ratio = contrast_ratio(light_candidate, bg_hex)
    chosen = dark_candidate if dark_ratio >= light_ratio else light_candidate
    fixed, _, _ = ensure_contrast(chosen, bg_hex, min_ratio=4.5)
    return fixed


def validate_and_fix_palette(palette: dict[str, str]) -> tuple[dict[str, str], dict[str, Any]]:
    """Validate WCAG 2.1 AA contrast rules across a full theme palette and auto-fix failures."""
    fixed = {k: v.upper() for k, v in palette.items()}
    adjustments: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    def _check_pair(
        fg_key: str,
        bg_key: str,
        min_ratio: float,
        label: str,
        fix_fg: bool = True,
    ) -> None:
        fg_val = fixed[fg_key]
        bg_val = fixed[bg_key]
        before = contrast_ratio(fg_val, bg_val)
        adjusted = False
        final_fg = fg_val
        after = before
        if before < min_ratio and fix_fg:
            final_fg, after, adjusted = ensure_contrast(fg_val, bg_val, min_ratio=min_ratio)
            fixed[fg_key] = final_fg
            if adjusted:
                adjustments.append(
                    {
                        "token": fg_key,
                        "against": bg_key,
                        "before_hex": fg_val,
                        "after_hex": final_fg,
                        "before_ratio": before,
                        "after_ratio": after,
                        "required_ratio": min_ratio,
                    }
                )
        checks.append(
            {
                "label": label,
                "fg_token": fg_key,
                "bg_token": bg_key,
                "fg": final_fg,
                "bg": bg_val,
                "ratio": after,
                "required": min_ratio,
                "passed": after >= min_ratio,
                "auto_adjusted": adjusted,
            }
        )

    # Normal text (4.5:1 minimum) against primary backgrounds
    for bg_key in ("bg", "surface", "card_bg"):
        _check_pair("text_primary", bg_key, 4.5, f"Primary text on {bg_key}")
        _check_pair("text_secondary", bg_key, 4.5, f"Secondary text on {bg_key}")
        _check_pair("text_muted", bg_key, 4.5, f"Muted text on {bg_key}")
        _check_pair("link", bg_key, 4.5, f"Link on {bg_key}")

    # Controls & accents
    _check_pair("button_text", "button_bg", 4.5, "Button text on button_bg")
    _check_pair("button_text", "button_hover", 4.5, "Button text on button_hover")
    _check_pair("accent_text", "accent", 4.5, "Accent text on accent")

    # Non-text UI / focus ring & large text (>= 3.0:1)
    _check_pair("focus_ring", "bg", 3.0, "Focus ring on bg")
    _check_pair("focus_ring", "card_bg", 3.0, "Focus ring on card_bg")
    _check_pair("primary", "bg", 3.0, "Primary large/UI on bg")

    all_passed = all(c["passed"] for c in checks)
    min_ratio = min((c["ratio"] for c in checks), default=0.0)
    normal_ratios = [c["ratio"] for c in checks if c["required"] >= 4.5]
    min_normal_ratio = min(normal_ratios, default=0.0)

    report = {
        "standard": "WCAG 2.1 AA",
        "passed": all_passed,
        "min_contrast_ratio": round(min_ratio, 2),
        "min_normal_text_ratio": round(min_normal_ratio, 2),
        "auto_adjustments_count": len(adjustments),
        "adjustments": adjustments,
        "checks": checks,
    }
    return fixed, report
