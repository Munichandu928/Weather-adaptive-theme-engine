"""Weather and saved-location endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from backend.auth import login_required, optional_auth
from backend.db import get_db, parse_json_field
from backend.services.context_engine import evaluate_context
from backend.services.theme_engine import generate_theme
from backend.validators import sanitize_text, validate_coordinates

weather_bp = Blueprint("weather", __name__, url_prefix="/api/weather")


def _load_user_context_inputs(user_id: int | None):
    if not user_id:
        return {}, []
    db = get_db()
    pref_row = db.fetch_one(
        "SELECT * FROM user_preferences WHERE user_id = %s", (user_id,)
    )
    prefs = {}
    if pref_row:
        prefs = dict(pref_row)
        prefs["priority_order"] = parse_json_field(
            pref_row.get("priority_order_json"), None
        )
    sched_rows = db.fetch_all(
        "SELECT * FROM theme_schedules WHERE user_id = %s ORDER BY start_hour ASC",
        (user_id,),
    )
    return prefs, sched_rows


@weather_bp.route("/current", methods=["GET"])
@optional_auth
def get_current_weather():
    weather_service = current_app.extensions["weather_service"]
    city = request.args.get("city", "").strip() or None
    lat_raw = request.args.get("lat")
    lon_raw = request.args.get("lon")
    bypass_cache = request.args.get("refresh", "").lower() in {"1", "true", "yes"}
    demo_condition = request.args.get("demo", "").strip().lower() or None

    user_id = g.current_user["id"] if g.current_user else None
    prefs, schedules = _load_user_context_inputs(user_id)

    if demo_condition:
        hour_raw = request.args.get("hour")
        hour_val = int(hour_raw) if (hour_raw is not None and hour_raw.isdigit()) else None
        weather_data = weather_service.get_demo_weather(demo_condition, hour_override=hour_val)
    elif lat_raw is not None and lon_raw is not None:
        coords, err = validate_coordinates(lat_raw, lon_raw)
        if err:
            return jsonify({"ok": False, "error": err}), 400
        weather_data = weather_service.fetch_current_weather(
            lat=coords[0], lon=coords[1], bypass_cache=bypass_cache
        )
    elif city:
        weather_data = weather_service.fetch_current_weather(
            city=city, bypass_cache=bypass_cache
        )
    elif prefs.get("preferred_lat") is not None and prefs.get("preferred_lon") is not None:
        weather_data = weather_service.fetch_current_weather(
            lat=float(prefs["preferred_lat"]),
            lon=float(prefs["preferred_lon"]),
            bypass_cache=bypass_cache,
        )
    elif prefs.get("preferred_city"):
        weather_data = weather_service.fetch_current_weather(
            city=str(prefs["preferred_city"]), bypass_cache=bypass_cache
        )
    else:
        weather_data = weather_service.build_fallback_weather(
            "Provide a city or allow geolocation to fetch live weather."
        )

    context = evaluate_context(weather_data, preferences=prefs, schedules=schedules)
    theme = generate_theme(context)

    return jsonify(
        {
            "ok": True,
            "weather": weather_data,
            "context": context,
            "theme": theme,
        }
    )


@weather_bp.route("/demo", methods=["GET"])
def list_demo_conditions():
    weather_service = current_app.extensions["weather_service"]
    condition = request.args.get("condition", "").strip().lower()
    hour_raw = request.args.get("hour")
    hour_val = int(hour_raw) if (hour_raw is not None and hour_raw.isdigit()) else None
    if condition:
        weather_data = weather_service.get_demo_weather(condition, hour_override=hour_val)
        context = evaluate_context(weather_data)
        theme = generate_theme(context)
        return jsonify(
            {"ok": True, "weather": weather_data, "context": context, "theme": theme}
        )

    from backend.services.weather_service import DEMO_WEATHER_PRESETS

    return jsonify(
        {
            "ok": True,
            "presets": [
                {
                    "key": k,
                    "city": v["city"],
                    "temperature_c": v["temperature_c"],
                    "description": v["description"],
                }
                for k, v in DEMO_WEATHER_PRESETS.items()
            ],
        }
    )


@weather_bp.route("/locations", methods=["GET"])
@login_required
def list_locations():
    db = get_db()
    rows = db.fetch_all(
        """
        SELECT id, label, city_name, country_code, latitude, longitude, is_default, created_at
        FROM saved_locations
        WHERE user_id = %s
        ORDER BY is_default DESC, created_at DESC
        """,
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "locations": rows})


@weather_bp.route("/locations", methods=["POST"])
@login_required
def add_location():
    body = request.get_json(silent=True) or {}
    label = sanitize_text(body.get("label") or body.get("city_name"), 80)
    city_name = sanitize_text(body.get("city_name"), 120)
    country_code = sanitize_text(body.get("country_code"), 2).upper() or None
    if not city_name:
        return jsonify({"ok": False, "error": "city_name is required."}), 400
    coords, err = validate_coordinates(body.get("latitude"), body.get("longitude"))
    if err:
        return jsonify({"ok": False, "error": err}), 400

    is_default = 1 if body.get("is_default") else 0
    db = get_db()
    if is_default:
        db.execute(
            "UPDATE saved_locations SET is_default = 0 WHERE user_id = %s",
            (g.current_user["id"],),
        )
    try:
        loc_id = db.execute(
            """
            INSERT INTO saved_locations (user_id, label, city_name, country_code, latitude, longitude, is_default)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (g.current_user["id"], label, city_name, country_code, coords[0], coords[1], is_default),
        )
    except Exception:
        return jsonify({"ok": False, "error": "Location coordinates are already saved."}), 409

    row = db.fetch_one("SELECT * FROM saved_locations WHERE id = %s", (loc_id,))
    return jsonify({"ok": True, "location": row}), 201


@weather_bp.route("/locations/<int:loc_id>", methods=["DELETE"])
@login_required
def delete_location(loc_id: int):
    db = get_db()
    affected = db.execute(
        "DELETE FROM saved_locations WHERE id = %s AND user_id = %s",
        (loc_id, g.current_user["id"]),
    )
    if not affected:
        return jsonify({"ok": False, "error": "Saved location not found."}), 404
    return jsonify({"ok": True, "deleted_id": loc_id})
