"""Health check endpoint."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify

from backend.db import get_db

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.route("/health", methods=["GET"])
def health_check():
    db_ok, db_detail = get_db().ping()
    weather_service = current_app.extensions["weather_service"]
    weather_configured = weather_service._is_key_configured()
    status_code = 200 if db_ok else 503
    return (
        jsonify(
            {
                "ok": db_ok,
                "service": "weather-adaptive-theme-engine",
                "version": "1.0.0",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "database": {
                    "connected": db_ok,
                    "engine": current_app.config["DB_ENGINE"],
                    "detail": "ok" if db_ok else db_detail,
                },
                "weather_api": {
                    "configured": weather_configured,
                    "cache_ttl_seconds": weather_service.cache.ttl_seconds,
                },
            }
        ),
        status_code,
    )
