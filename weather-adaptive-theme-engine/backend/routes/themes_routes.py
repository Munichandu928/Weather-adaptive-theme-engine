"""Themes CRUD, dynamic theme generation, and history routes."""

from __future__ import annotations

import json

from flask import Blueprint, g, jsonify, request

from backend.auth import login_required, optional_auth
from backend.db import get_db, parse_json_field
from backend.services.theme_engine import generate_theme
from backend.validators import (
    VALID_ADAPTATION_MODES,
    VALID_COLOR_TEMPERATURES,
    VALID_PERIOD_KEYS,
    VALID_WEATHER_KEYS,
    clamp_float,
    sanitize_text,
)

themes_bp = Blueprint("themes", __name__, url_prefix="/api/themes")


def _serialize_theme_row(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "description": row.get("description"),
        "weather_condition": row["weather_condition"],
        "time_period": row["time_period"],
        "adaptation_mode": row["adaptation_mode"],
        "color_temperature": row["color_temperature"],
        "theme_intensity": float(row["theme_intensity"]),
        "brightness_offset": float(row["brightness_offset"]),
        "is_dark": bool(row["is_dark"]),
        "palette": parse_json_field(row.get("palette_json"), {}),
        "wcag_report": parse_json_field(row.get("wcag_report_json"), {}),
        "is_favorite": bool(row.get("is_favorite", 0)),
        "created_at": row.get("created_at"),
    }


@themes_bp.route("", methods=["GET"])
@login_required
def list_themes():
    db = get_db()
    rows = db.fetch_all(
        """
        SELECT * FROM theme_configurations
        WHERE user_id = %s
        ORDER BY is_favorite DESC, created_at DESC
        """,
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "themes": [_serialize_theme_row(r) for r in rows]})


@themes_bp.route("", methods=["POST"])
@login_required
def create_theme():
    body = request.get_json(silent=True) or {}
    name = sanitize_text(body.get("name"), 100)
    if not name:
        return jsonify({"ok": False, "error": "Theme name is required."}), 400

    condition = str(body.get("weather_condition", "sunny")).lower()
    if condition not in VALID_WEATHER_KEYS:
        condition = "partly_cloudy"

    time_period = str(body.get("time_period", "morning")).lower()
    if time_period not in VALID_PERIOD_KEYS:
        time_period = "morning"

    adaptation_mode = str(body.get("adaptation_mode", "custom")).lower()
    if adaptation_mode not in VALID_ADAPTATION_MODES:
        adaptation_mode = "custom"

    color_temp = str(body.get("color_temperature", "neutral")).lower()
    if color_temp not in VALID_COLOR_TEMPERATURES:
        color_temp = "neutral"

    intensity = clamp_float(body.get("theme_intensity"), 0.0, 1.0, 0.70)
    brightness_offset = clamp_float(body.get("brightness_offset"), -0.30, 0.30, 0.00)
    temperature_c = clamp_float(body.get("temperature_c"), -40.0, 55.0, 22.0)
    is_dark = bool(body.get("is_dark", False))

    generated = generate_theme(
        {
            "effective_condition": condition,
            "time_period": time_period,
            "temperature_c": temperature_c,
            "is_dark": is_dark,
            "adaptation_mode": adaptation_mode,
            "color_temperature": color_temp,
            "theme_intensity": intensity,
            "brightness_offset": brightness_offset,
            "decision_source": "saved_configuration",
        }
    )

    db = get_db()
    theme_id = db.execute(
        """
        INSERT INTO theme_configurations (
          user_id, name, description, weather_condition, time_period,
          adaptation_mode, color_temperature, theme_intensity, brightness_offset,
          is_dark, palette_json, wcag_report_json, is_favorite
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            g.current_user["id"],
            name,
            sanitize_text(body.get("description"), 255) or None,
            condition,
            time_period,
            adaptation_mode,
            color_temp,
            round(intensity, 2),
            round(brightness_offset, 2),
            int(is_dark),
            json.dumps(generated["palette"]),
            json.dumps(generated["wcag_report"]),
            int(bool(body.get("is_favorite", False))),
        ),
    )

    if body.get("record_history", True):
        db.execute(
            """
            INSERT INTO theme_history (
              user_id, theme_name, weather_condition, temperature_c, time_period,
              adaptation_mode, decision_source, palette_json, wcag_passed, min_contrast_ratio
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                g.current_user["id"],
                name,
                condition,
                temperature_c,
                time_period,
                adaptation_mode,
                "saved_configuration",
                json.dumps(generated["palette"]),
                int(generated["wcag_report"]["passed"]),
                float(generated["wcag_report"]["min_contrast_ratio"]),
            ),
        )

    saved_row = db.fetch_one("SELECT * FROM theme_configurations WHERE id = %s", (theme_id,))
    return jsonify({"ok": True, "theme": _serialize_theme_row(saved_row)}), 201


@themes_bp.route("/generate", methods=["POST"])
@optional_auth
def generate_dynamic_theme():
    """Stateless deterministic theme generation (optionally records to theme_history)."""
    body = request.get_json(silent=True) or {}
    context = {
        "effective_condition": str(body.get("condition", "partly_cloudy")).lower(),
        "time_period": str(body.get("time_period", "morning")).lower(),
        "temperature_c": clamp_float(body.get("temperature_c"), -40.0, 55.0, 22.0),
        "is_dark": bool(body.get("is_dark", False)),
        "adaptation_mode": str(body.get("adaptation_mode", "enhanced")).lower(),
        "color_temperature": str(body.get("color_temperature", "neutral")).lower(),
        "theme_intensity": clamp_float(body.get("theme_intensity"), 0.0, 1.0, 0.70),
        "brightness_offset": clamp_float(body.get("brightness_offset"), -0.30, 0.30, 0.00),
        "decision_source": sanitize_text(body.get("decision_source") or "live_preview", 60),
    }
    generated = generate_theme(context)

    if g.current_user and body.get("record_history"):
        db = get_db()
        db.execute(
            """
            INSERT INTO theme_history (
              user_id, theme_name, weather_condition, temperature_c, time_period,
              adaptation_mode, decision_source, palette_json, wcag_passed, min_contrast_ratio
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                g.current_user["id"],
                generated["name"],
                generated["condition"],
                generated["temperature_c"],
                generated["time_period"],
                generated["adaptation_mode"],
                generated["decision_source"],
                json.dumps(generated["palette"]),
                int(generated["wcag_report"]["passed"]),
                float(generated["wcag_report"]["min_contrast_ratio"]),
            ),
        )

    return jsonify({"ok": True, "theme": generated})


@themes_bp.route("/history", methods=["GET"])
@login_required
def get_theme_history():
    limit = request.args.get("limit", "25")
    try:
        limit_i = max(1, min(100, int(limit)))
    except ValueError:
        limit_i = 25

    db = get_db()
    rows = db.fetch_all(
        """
        SELECT id, theme_name, weather_condition, temperature_c, time_period,
               adaptation_mode, decision_source, palette_json, wcag_passed,
               min_contrast_ratio, applied_at
        FROM theme_history
        WHERE user_id = %s
        ORDER BY applied_at DESC, id DESC
        LIMIT %s
        """,
        (g.current_user["id"], limit_i),
    )
    history = []
    for row in rows:
        history.append(
            {
                "id": int(row["id"]),
                "theme_name": row["theme_name"],
                "weather_condition": row["weather_condition"],
                "temperature_c": float(row["temperature_c"]) if row.get("temperature_c") is not None else None,
                "time_period": row["time_period"],
                "adaptation_mode": row["adaptation_mode"],
                "decision_source": row["decision_source"],
                "palette": parse_json_field(row.get("palette_json"), {}),
                "wcag_passed": bool(row["wcag_passed"]),
                "min_contrast_ratio": float(row["min_contrast_ratio"]),
                "applied_at": row.get("applied_at"),
            }
        )
    return jsonify({"ok": True, "history": history})


@themes_bp.route("/<int:theme_id>", methods=["DELETE"])
@login_required
def delete_theme(theme_id: int):
    db = get_db()
    affected = db.execute(
        "DELETE FROM theme_configurations WHERE id = %s AND user_id = %s",
        (theme_id, g.current_user["id"]),
    )
    if not affected:
        return jsonify({"ok": False, "error": "Saved theme not found."}), 404
    return jsonify({"ok": True, "deleted_id": theme_id})
