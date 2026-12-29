"""Daily schedule configuration endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from backend.auth import login_required
from backend.db import get_db
from backend.validators import (
    VALID_COLOR_TEMPERATURES,
    VALID_PERIOD_KEYS,
    clamp_float,
    clamp_int,
    sanitize_text,
    validate_enum,
)

schedules_bp = Blueprint("schedules", __name__, url_prefix="/api/schedules")


def _serialize_schedule(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "period_key": row["period_key"],
        "label": row["label"],
        "start_hour": int(row["start_hour"]),
        "end_hour": int(row["end_hour"]),
        "enabled": bool(row["enabled"]),
        "force_dark": bool(row["force_dark"]),
        "override_theme_key": row.get("override_theme_key"),
        "color_temperature": row["color_temperature"],
        "intensity_override": (
            float(row["intensity_override"])
            if row.get("intensity_override") is not None
            else None
        ),
    }


@schedules_bp.route("", methods=["GET"])
@login_required
def get_schedules():
    db = get_db()
    rows = db.fetch_all(
        """
        SELECT * FROM theme_schedules
        WHERE user_id = %s
        ORDER BY start_hour ASC
        """,
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "schedules": [_serialize_schedule(r) for r in rows]})


@schedules_bp.route("", methods=["PUT"])
@login_required
def update_schedules():
    body = request.get_json(silent=True) or {}
    items = body.get("schedules")
    if not isinstance(items, list) or not items:
        return jsonify({"ok": False, "error": "schedules must be a non-empty array."}), 400

    db = get_db()
    for item in items:
        if not isinstance(item, dict):
            continue
        period_key, err = validate_enum(item.get("period_key"), VALID_PERIOD_KEYS, "period_key")
        if err:
            return jsonify({"ok": False, "error": err}), 400

        color_temp = str(item.get("color_temperature", "neutral")).lower()
        if color_temp not in VALID_COLOR_TEMPERATURES:
            color_temp = "neutral"

        start_hour = clamp_int(item.get("start_hour"), 0, 23, 0)
        end_hour = clamp_int(item.get("end_hour"), 0, 24, 24)
        enabled = int(bool(item.get("enabled", True)))
        force_dark = int(bool(item.get("force_dark", False)))
        override_key = sanitize_text(item.get("override_theme_key"), 40).lower() or None
        label = sanitize_text(item.get("label") or period_key.title(), 60)

        intensity_override = None
        if item.get("intensity_override") is not None and item.get("intensity_override") != "":
            intensity_override = round(clamp_float(item.get("intensity_override"), 0.0, 1.0, 0.7), 2)

        existing = db.fetch_one(
            "SELECT id FROM theme_schedules WHERE user_id = %s AND period_key = %s",
            (g.current_user["id"], period_key),
        )
        if existing:
            db.execute(
                """
                UPDATE theme_schedules SET
                  label = %s,
                  start_hour = %s,
                  end_hour = %s,
                  enabled = %s,
                  force_dark = %s,
                  override_theme_key = %s,
                  color_temperature = %s,
                  intensity_override = %s
                WHERE id = %s AND user_id = %s
                """,
                (
                    label,
                    start_hour,
                    end_hour,
                    enabled,
                    force_dark,
                    override_key,
                    color_temp,
                    intensity_override,
                    existing["id"],
                    g.current_user["id"],
                ),
            )
        else:
            db.execute(
                """
                INSERT INTO theme_schedules (
                  user_id, period_key, label, start_hour, end_hour, enabled,
                  force_dark, override_theme_key, color_temperature, intensity_override
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    g.current_user["id"],
                    period_key,
                    label,
                    start_hour,
                    end_hour,
                    enabled,
                    force_dark,
                    override_key,
                    color_temp,
                    intensity_override,
                ),
            )

    rows = db.fetch_all(
        "SELECT * FROM theme_schedules WHERE user_id = %s ORDER BY start_hour ASC",
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "schedules": [_serialize_schedule(r) for r in rows]})
