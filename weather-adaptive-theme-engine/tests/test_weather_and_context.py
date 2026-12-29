"""Unit tests for weather classification, caching, API validation, fallback, and context engine."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest
import requests

from backend.services.context_engine import classify_time_period, evaluate_context
from backend.services.weather_service import (
    WeatherCache,
    WeatherService,
    classify_condition_code,
    validate_openweather_payload,
)


class TestWeatherClassification:
    @pytest.mark.parametrize(
        "code,expected",
        [
            (200, "thunderstorm"),
            (232, "thunderstorm"),
            (301, "rainy"),
            (500, "rainy"),
            (531, "rainy"),
            (601, "snow"),
            (701, "mist"),
            (721, "mist"),
            (741, "fog"),
            (800, "sunny"),
            (801, "partly_cloudy"),
            (802, "partly_cloudy"),
            (803, "cloudy"),
            (804, "cloudy"),
        ],
    )
    def test_condition_codes(self, code: int, expected: str):
        assert classify_condition_code(code) == expected

    def test_validate_openweather_payload(self):
        raw = {
            "name": "Bengaluru",
            "sys": {"country": "IN", "sunrise": 1700000000, "sunset": 1700043000},
            "coord": {"lat": 12.9716, "lon": 77.5946},
            "main": {"temp": 27.44, "feels_like": 28.2, "humidity": 58},
            "clouds": {"all": 20},
            "wind": {"speed": 3.4},
            "weather": [{"id": 801, "description": "few clouds"}],
            "timezone": 19800,
            "dt": 1700010000,
        }
        parsed = validate_openweather_payload(raw)
        assert parsed["city"] == "Bengaluru"
        assert parsed["weather_condition"] == "partly_cloudy"
        assert parsed["temperature_c"] == 27.4
        assert parsed["is_demo"] is False
        assert parsed["source"] == "openweather"

    def test_validate_rejects_bad_payload(self):
        with pytest.raises(ValueError):
            validate_openweather_payload({"name": "Nowhere"})

    def test_validate_rejects_extreme_temp(self):
        with pytest.raises(ValueError):
            validate_openweather_payload(
                {"main": {"temp": 999}, "weather": [{"id": 800, "description": "broken"}]}
            )


class TestWeatherServiceAndCache:
    def test_cache_hit_and_ttl(self):
        cache = WeatherCache(ttl_seconds=60)
        cache.set("city:test", {"city": "Test", "temperature_c": 22.0})
        hit = cache.get("city:test")
        assert hit is not None
        assert hit["is_cached"] is True
        assert cache.get("city:missing") is None

    def test_fetch_uses_cache_instead_of_repeating_http_call(self):
        svc = WeatherService(api_key="real-looking-key", cache_ttl_seconds=900)
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "name": "London",
            "sys": {"country": "GB"},
            "coord": {"lat": 51.5, "lon": -0.12},
            "main": {"temp": 15.0, "humidity": 65},
            "clouds": {"all": 75},
            "wind": {"speed": 4.0},
            "weather": [{"id": 803, "description": "broken clouds"}],
            "timezone": 0,
        }
        with patch("backend.services.weather_service.requests.get", return_value=mock_resp) as mocked_get:
            first = svc.fetch_current_weather(city="London")
            second = svc.fetch_current_weather(city="London")
            assert mocked_get.call_count == 1
            assert first["is_cached"] is False
            assert second["is_cached"] is True
            assert second["weather_condition"] == "cloudy"

    def test_timeout_returns_explicit_fallback(self):
        svc = WeatherService(api_key="real-looking-key")
        with patch(
            "backend.services.weather_service.requests.get",
            side_effect=requests.Timeout("timed out"),
        ):
            res = svc.fetch_current_weather(city="Mumbai")
            assert res["is_fallback"] is True
            assert res["source"] == "fallback"
            assert "timed out" in res["fallback_reason"].lower()

    def test_unconfigured_key_returns_fallback(self):
        svc = WeatherService(api_key="replace-with-your-openweather-api-key")
        res = svc.fetch_current_weather(city="Tokyo")
        assert res["is_fallback"] is True

    def test_demo_weather_makes_no_http_requests(self):
        svc = WeatherService(api_key="")
        with patch("backend.services.weather_service.requests.get") as mocked_get:
            demo = svc.get_demo_weather("thunderstorm", hour_override=21)
            assert mocked_get.call_count == 0
            assert demo["is_demo"] is True
            assert demo["weather_condition"] == "thunderstorm"
            assert demo["simulated_hour"] == 21


class TestContextEngine:
    @pytest.mark.parametrize(
        "hour,expected_period",
        [
            (6, "sunrise"),
            (8, "sunrise"),
            (9, "morning"),
            (12, "daylight"),
            (15, "afternoon"),
            (18, "sunset"),
            (20, "night"),
            (23, "night"),
            (2, "night"),
        ],
    )
    def test_time_classification(self, hour: int, expected_period: str):
        dt = datetime(2026, 6, 15, hour, 30, tzinfo=timezone.utc)
        period, _ = classify_time_period(dt, use_solar_window=False)
        assert period == expected_period

    def test_manual_override_beats_weather_and_night(self):
        weather = {"weather_condition": "rainy", "temperature_c": 24.0, "simulated_hour": 22}
        prefs = {
            "control_mode": "manual",
            "manual_theme_key": "sunny",
            "dark_mode": "light",
            "weather_enabled": True,
            "time_enabled": True,
        }
        ctx = evaluate_context(weather, preferences=prefs)
        assert ctx["decision_source"] == "manual_override"
        assert ctx["effective_condition"] == "sunny"
        assert ctx["is_dark"] is False

    def test_user_dark_mode_beats_sunny_morning(self):
        weather = {"weather_condition": "sunny", "temperature_c": 30.0, "simulated_hour": 10}
        prefs = {"dark_mode": "dark", "control_mode": "auto"}
        ctx = evaluate_context(weather, preferences=prefs)
        assert ctx["is_dark"] is True

    def test_nighttime_activates_dark_theme_automatically(self):
        weather = {"weather_condition": "sunny", "temperature_c": 19.0, "simulated_hour": 22}
        ctx = evaluate_context(weather, preferences={"dark_mode": "auto", "time_enabled": True})
        assert ctx["decision_source"] == "nighttime"
        assert ctx["is_dark"] is True
        assert ctx["effective_condition"] == "night"
