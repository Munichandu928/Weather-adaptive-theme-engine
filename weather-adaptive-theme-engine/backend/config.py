"""Environment-driven application configuration."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """Base configuration loaded from environment variables."""

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(48)
    TOKEN_EXPIRY_SECONDS: int = int(os.environ.get("TOKEN_EXPIRY_SECONDS", "604800"))
    FLASK_ENV: str = os.environ.get("FLASK_ENV", "development")
    DEBUG: bool = os.environ.get("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"}
    HOST: str = os.environ.get("FLASK_HOST", "127.0.0.1")
    PORT: int = int(os.environ.get("FLASK_PORT", "5000"))

    # Database configuration ("mysql" is primary production engine)
    DB_ENGINE: str = os.environ.get("DB_ENGINE", "mysql").lower().strip()
    MYSQL_HOST: str = os.environ.get("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT: int = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.environ.get("MYSQL_USER", "wate_user")
    MYSQL_PASSWORD: str = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DATABASE: str = os.environ.get("MYSQL_DATABASE", "weather_theme_engine")
    SQLITE_PATH: str = os.environ.get(
        "SQLITE_PATH", str(PROJECT_ROOT / "weather_theme_engine.db")
    )

    # OpenWeather API (strictly server-side)
    OPENWEATHER_API_KEY: str = os.environ.get("OPENWEATHER_API_KEY", "").strip()
    OPENWEATHER_BASE_URL: str = os.environ.get(
        "OPENWEATHER_BASE_URL", "https://api.openweathermap.org/data/2.5/weather"
    ).strip()
    WEATHER_CACHE_TTL_SECONDS: int = int(
        os.environ.get("WEATHER_CACHE_TTL_SECONDS", "900")
    )

    # CORS
    _raw_origins: str = os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://127.0.0.1:5000,http://localhost:5000",
    )
    CORS_ALLOWED_ORIGINS: list[str] = [
        o.strip() for o in _raw_origins.split(",") if o.strip()
    ]


class TestConfig(Config):
    """Isolated test configuration using in-file/temp SQLite database."""

    TESTING: bool = True
    DEBUG: bool = False
    SECRET_KEY: str = "test-secret-key-weather-adaptive-theme-engine"
    DB_ENGINE: str = "sqlite"
    SQLITE_PATH: str = ":memory:"
    OPENWEATHER_API_KEY: str = "test-api-key"
    WEATHER_CACHE_TTL_SECONDS: int = 900
    CORS_ALLOWED_ORIGINS: list[str] = ["http://localhost:5000", "http://127.0.0.1:5000"]
