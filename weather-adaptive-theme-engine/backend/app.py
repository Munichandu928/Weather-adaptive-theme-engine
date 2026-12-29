"""Flask application factory for Weather-Adaptive Theme Engine."""

from __future__ import annotations

import re
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from backend.config import Config
from backend.db import Database
from backend.routes.auth_routes import auth_bp
from backend.routes.health_routes import health_bp
from backend.routes.preferences_routes import preferences_bp
from backend.routes.schedules_routes import schedules_bp
from backend.routes.themes_routes import themes_bp
from backend.routes.weather_routes import weather_bp
from backend.services.weather_service import WeatherService

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
SHARED_DIR = PROJECT_ROOT / "shared"


def _build_cors_origins(configured: list[str]):
    """Convert wildcard origin entries like chrome-extension://* into regexes safely."""
    patterns = []
    for origin in configured:
        if "*" in origin:
            escaped = re.escape(origin).replace(r"\*", ".*")
            patterns.append(re.compile(f"^{escaped}$"))
        else:
            patterns.append(origin)
    return patterns


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_class)

    # Strict CORS origins (never wildcard '*' with credentials)
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": _build_cors_origins(app.config["CORS_ALLOWED_ORIGINS"]),
                "allow_headers": ["Content-Type", "Authorization"],
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            }
        },
    )

    # Initialize database layer & weather service
    Database(app)
    app.extensions["weather_service"] = WeatherService(
        api_key=app.config["OPENWEATHER_API_KEY"],
        base_url=app.config["OPENWEATHER_BASE_URL"],
        cache_ttl_seconds=app.config["WEATHER_CACHE_TTL_SECONDS"],
    )

    # Register REST API blueprints
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(weather_bp)
    app.register_blueprint(preferences_bp)
    app.register_blueprint(themes_bp)
    app.register_blueprint(schedules_bp)

    # Security headers on every response
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Serve responsive web dashboard and shared JS core
    @app.route("/")
    def serve_dashboard_index():
        return send_from_directory(DASHBOARD_DIR, "index.html")

    @app.route("/shared/<path:filename>")
    def serve_shared(filename: str):
        return send_from_directory(SHARED_DIR, filename)

    @app.route("/<path:filename>")
    def serve_dashboard_asset(filename: str):
        if filename.startswith("api/"):
            return jsonify({"ok": False, "error": "API endpoint not found."}), 404
        return send_from_directory(DASHBOARD_DIR, filename)

    # Consistent JSON error handlers
    @app.errorhandler(404)
    def handle_404(_err):
        return jsonify({"ok": False, "error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_405(_err):
        return jsonify({"ok": False, "error": "Method not allowed."}), 405

    @app.errorhandler(500)
    def handle_500(_err):
        return jsonify({"ok": False, "error": "Internal server error."}), 500

    return app
