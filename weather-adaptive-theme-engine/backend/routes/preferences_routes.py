"""User preferences and website exclusions endpoints."""

from __future__ import annotations

import json

from flask import Blueprint, g, jsonify, request

from backend.auth import login_required
from backend.db import DEFAULT_PRIORITY_ORDER, get_db, parse_json_field
from backend.validators import (
    VALID_ADAPTATION_MODES,
    VALID_COLOR_TEMPERATURES,
    VALID_CONTROL_MODES,
    VALID_DARK_MODES,
    VALID_PRIORITY_KEYS,
    clamp_float,
    clamp_int,
    normalize_domain,
    sanitize_text,
    validate_coordinates,
    validate_enum,
)

preferences_bp = Blueprint("preferences", __name__, url_prefix="/api")


def _serialize_preferences(row: dict) -> dict:
    return {
        "adaptation_mode": row["adaptation_mode"],
        "control_mode": row["control_mode"],
        "weather_enabled": bool(row["weather_enabled"]),
        "time_enabled": bool(row["time_enabled"]),
        "auto_switch": bool(row["auto_switch"]),
        "dark_mode": row["dark_mode"],
        "color_temperature": row["color_temperature"],
        "theme_intensity": float(row["theme_intensity"]),
        "brightness_offset": float(row["brightness_offset"]),
        "transition_ms": int(row["transition_ms"]),
        "reduced_motion": bool(row["reduced_motion"]),
        "manual_theme_key": row.get("manual_theme_key"),
        "preferred_city": row.get("preferred_city"),
        "preferred_lat": float(row["preferred_lat"]) if row.get("preferred_lat") is not None else None,
        "preferred_lon": float(row["preferred_lon"]) if row.get("preferred_lon") is not None else None,
        "priority_order": parse_json_field(
            row.get("priority_order_json"), DEFAULT_PRIORITY_ORDER
        ),
        "updated_at": row.get("updated_at"),
    }


@preferences_bp.route("/preferences", methods=["GET"])
@login_required
def get_preferences():
    db = get_db()
    row = db.fetch_one(
        "SELECT * FROM user_preferences WHERE user_id = %s",
        (g.current_user["id"],),
    )
    if not row:
        return jsonify({"ok": False, "error": "Preferences not found."}), 404
    exclusions = db.fetch_all(
        "SELECT id, domain, reason, created_at FROM website_exclusions WHERE user_id = %s ORDER BY domain ASC",
        (g.current_user["id"],),
    )
    return jsonify(
        {
            "ok": True,
            "preferences": _serialize_preferences(row),
            "exclusions": exclusions,
        }
    )


@preferences_bp.route("/preferences", methods=["PUT"])
@login_required
def update_preferences():
    body = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.fetch_one(
        "SELECT * FROM user_preferences WHERE user_id = %s",
        (g.current_user["id"],),
    )
    if not existing:
        return jsonify({"ok": False, "error": "Preferences not found."}), 404

    current = _serialize_preferences(existing)

    # Validate enums
    if "adaptation_mode" in body:
        val, err = validate_enum(body["adaptation_mode"], VALID_ADAPTATION_MODES, "adaptation_mode")
        if err:
            return jsonify({"ok": False, "error": err}), 400
        current["adaptation_mode"] = val

    if "control_mode" in body:
        val, err = validate_enum(body["control_mode"], VALID_CONTROL_MODES, "control_mode")
        if err:
            return jsonify({"ok": False, "error": err}), 400
        current["control_mode"] = val

    if "dark_mode" in body:
        val, err = validate_enum(body["dark_mode"], VALID_DARK_MODES, "dark_mode")
        if err:
            return jsonify({"ok": False, "error": err}), 400
        current["dark_mode"] = val

    if "color_temperature" in body:
        val, err = validate_enum(body["color_temperature"], VALID_COLOR_TEMPERATURES, "color_temperature")
        if err:
            return jsonify({"ok": False, "error": err}), 400
        current["color_temperature"] = val

    # Booleans
    for field in ("weather_enabled", "time_enabled", "auto_switch", "reduced_motion"):
        if field in body:
            current[field] = bool(body[field])

    # Clamped numerics
    if "theme_intensity" in body:
        current["theme_intensity"] = clamp_float(body["theme_intensity"], 0.0, 1.0, current["theme_intensity"])
    if "brightness_offset" in body:
        current["brightness_offset"] = clamp_float(body["brightness_offset"], -0.30, 0.30, current["brightness_offset"])
    if "transition_ms" in body:
        current["transition_ms"] = clamp_int(body["transition_ms"], 0, 5000, current["transition_ms"])

    if "manual_theme_key" in body:
        val = sanitize_text(body["manual_theme_key"], 40).lower()
        current["manual_theme_key"] = val or None

    if "preferred_city" in body:
        city = sanitize_text(body["preferred_city"], 120)
        current["preferred_city"] = city or None

    if "preferred_lat" in body or "preferred_lon" in body:
        if body.get("preferred_lat") is None and body.get("preferred_lon") is None:
            current["preferred_lat"] = None
            current["preferred_lon"] = None
        else:
            coords, err = validate_coordinates(body.get("preferred_lat"), body.get("preferred_lon"))
            if err:
                return jsonify({"ok": False, "error": err}), 400
            current["preferred_lat"], current["preferred_lon"] = coords

    if "priority_order" in body:
        raw_order = body["priority_order"]
        if not isinstance(raw_order, list) or not raw_order:
            return jsonify({"ok": False, "error": "priority_order must be a non-empty list."}), 400
        cleaned_order = [str(item).strip().lower() for item in raw_order if str(item).strip().lower() in VALID_PRIORITY_KEYS]
        if not cleaned_order:
            return jsonify({"ok": False, "error": f"priority_order must contain valid keys: {sorted(VALID_PRIORITY_KEYS)}"}), 400
        # Ensure deduplicated and preserves all keys
        seen = set()
        deduped = []
        for k in cleaned_order + DEFAULT_PRIORITY_ORDER:
            if k not in seen:
                seen.add(k)
                deduped.append(k)
        current["priority_order"] = deduped

    db.execute(
        """
        UPDATE user_preferences SET
          adaptation_mode = %s,
          control_mode = %s,
          weather_enabled = %s,
          time_enabled = %s,
          auto_switch = %s,
          dark_mode = %s,
          color_temperature = %s,
          theme_intensity = %s,
          brightness_offset = %s,
          transition_ms = %s,
          reduced_motion = %s,
          manual_theme_key = %s,
          preferred_city = %s,
          preferred_lat = %s,
          preferred_lon = %s,
          priority_order_json = %s
        WHERE user_id = %s
        """,
        (
            current["adaptation_mode"],
            current["control_mode"],
            int(current["weather_enabled"]),
            int(current["time_enabled"]),
            int(current["auto_switch"]),
            current["dark_mode"],
            current["color_temperature"],
            round(current["theme_intensity"], 2),
            round(current["brightness_offset"], 2),
            int(current["transition_ms"]),
            int(current["reduced_motion"]),
            current["manual_theme_key"],
            current["preferred_city"],
            current["preferred_lat"],
            current["preferred_lon"],
            json.dumps(current["priority_order"]),
            g.current_user["id"],
        ),
    )

    updated = db.fetch_one(
        "SELECT * FROM user_preferences WHERE user_id = %s",
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "preferences": _serialize_preferences(updated)})


@preferences_bp.route("/exclusions", methods=["GET"])
@login_required
def list_exclusions():
    db = get_db()
    rows = db.fetch_all(
        "SELECT id, domain, reason, created_at FROM website_exclusions WHERE user_id = %s ORDER BY domain ASC",
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "exclusions": rows})


@preferences_bp.route("/exclusions", methods=["POST"])
@login_required
def add_exclusion():
    body = request.get_json(silent=True) or {}
    domain, err = normalize_domain(body.get("domain"))
    if err:
        return jsonify({"ok": False, "error": err}), 400
    reason = sanitize_text(body.get("reason"), 160) or None

    db = get_db()
    try:
        excl_id = db.execute(
            "INSERT INTO website_exclusions (user_id, domain, reason) VALUES (%s, %s, %s)",
            (g.current_user["id"], domain, reason),
        )
    except Exception:
        return jsonify({"ok": False, "error": f"{domain} is already excluded."}), 409

    row = db.fetch_one(
        "SELECT id, domain, reason, created_at FROM website_exclusions WHERE id = %s",
        (excl_id,),
    )
    return jsonify({"ok": True, "exclusion": row}), 201


@preferences_bp.route("/exclusions/<int:excl_id>", methods=["DELETE"])
@login_required
def remove_exclusion(excl_id: int):
    db = get_db()
    affected = db.execute(
        "DELETE FROM website_exclusions WHERE id = %s AND user_id = %s",
        (excl_id, g.current_user["id"]),
    )
    if not affected:
        return jsonify({"ok": False, "error": "Exclusion entry not found."}), 404
    return jsonify({"ok": True, "deleted_id": excl_id})
