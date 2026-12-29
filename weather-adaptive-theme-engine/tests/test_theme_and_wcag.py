"""Unit tests for HSL deterministic theme generation and WCAG 2.1 AA accessibility engine."""

from __future__ import annotations

import pytest

from backend.services.accessibility_engine import (
    contrast_ratio,
    ensure_contrast,
    relative_luminance,
    validate_and_fix_palette,
)
from backend.services.theme_engine import (
    CONDITION_PRESETS,
    generate_theme,
    temperature_to_hue,
)


class TestWCAGEngine:
    def test_black_white_extremes(self):
        assert relative_luminance("#000000") == pytest.approx(0.0, abs=1e-4)
        assert relative_luminance("#FFFFFF") == pytest.approx(1.0, abs=1e-4)
        assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)

    def test_ensure_contrast_fixes_poor_yellow_on_white(self):
        # Classic failing pair
        assert contrast_ratio("#FFEE55", "#FFFFFF") < 2.0
        fixed, ratio, adjusted = ensure_contrast("#FFEE55", "#FFFFFF", min_ratio=4.5)
        assert adjusted is True
        assert ratio >= 4.5
        assert contrast_ratio(fixed, "#FFFFFF") >= 4.5

    def test_validate_and_fix_palette_auto_repairs_bad_colors(self):
        bad_palette = {
            "primary": "#CCCCCC",
            "secondary": "#DDDDDD",
            "accent": "#FACC15",
            "accent_text": "#FFFFFF",
            "bg": "#FFFFFF",
            "surface": "#F8FAFC",
            "card_bg": "#FFFFFF",
            "text_primary": "#CCCCCC",
            "text_secondary": "#D1D5DB",
            "text_muted": "#E5E7EB",
            "border": "#E2E8F0",
            "link": "#BFDBFE",
            "button_bg": "#FEF08A",
            "button_text": "#FFFFFF",
            "button_hover": "#FDE047",
            "focus_ring": "#E2E8F0",
        }
        fixed, report = validate_and_fix_palette(bad_palette)
        assert report["passed"] is True
        assert report["auto_adjustments_count"] > 0
        assert contrast_ratio(fixed["text_primary"], fixed["bg"]) >= 4.5
        assert contrast_ratio(fixed["button_text"], fixed["button_bg"]) >= 4.5
        assert contrast_ratio(fixed["accent_text"], fixed["accent"]) >= 4.5


class TestThemeEngine:
    def test_temperature_to_hue_monotonic(self):
        assert temperature_to_hue(-15) == pytest.approx(240.0)
        assert temperature_to_hue(15) == pytest.approx(120.0)
        assert temperature_to_hue(45) == pytest.approx(0.0)
        assert temperature_to_hue(-5) > temperature_to_hue(25)

    def test_determinism_same_inputs_exact_same_palette(self):
        ctx = {
            "effective_condition": "rainy",
            "time_period": "afternoon",
            "temperature_c": 23.5,
            "is_dark": False,
            "adaptation_mode": "enhanced",
            "color_temperature": "cool",
            "theme_intensity": 0.72,
            "brightness_offset": 0.05,
        }
        t1 = generate_theme(ctx)
        t2 = generate_theme(ctx)
        assert t1["theme_id"] == t2["theme_id"]
        assert t1["palette"] == t2["palette"]

    def test_different_conditions_produce_distinct_palettes(self):
        sunny = generate_theme({"effective_condition": "sunny", "temperature_c": 32})
        snow = generate_theme({"effective_condition": "snow", "temperature_c": -4})
        storm = generate_theme({"effective_condition": "thunderstorm", "temperature_c": 26})
        assert sunny["palette"]["primary"] != snow["palette"]["primary"]
        assert storm["palette"]["primary"] != sunny["palette"]["primary"]

    def test_all_presets_light_and_dark_pass_wcag_aa(self):
        for condition in CONDITION_PRESETS:
            for is_dark in (False, True):
                for mode in ("conservative", "enhanced", "custom"):
                    theme = generate_theme(
                        {
                            "effective_condition": condition,
                            "time_period": "night" if is_dark else "morning",
                            "temperature_c": -2.0 if condition == "snow" else 24.0,
                            "is_dark": is_dark,
                            "adaptation_mode": mode,
                            "color_temperature": "warm",
                            "theme_intensity": 0.85,
                            "brightness_offset": 0.10,
                        }
                    )
                    assert theme["wcag_report"]["passed"] is True, (
                        f"WCAG failed for {condition} dark={is_dark} mode={mode}"
                    )
                    assert all(k.startswith("--wate-") for k in theme["css_variables"])
                    assert len(theme["palette"]) == 16
