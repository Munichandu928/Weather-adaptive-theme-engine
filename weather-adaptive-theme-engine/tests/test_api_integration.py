"""End-to-end Flask REST API, authentication, DB persistence, and revocation tests."""

from __future__ import annotations

import pytest

from backend.app import create_app
from backend.config import TestConfig


@pytest.fixture()
def client():
    app = create_app(TestConfig)
    with app.test_client() as test_client:
        yield test_client


def _register_user(client, username="alice_dev", email="alice@example.com", password="StrongPassword123!"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert data["database"]["connected"] is True
    assert data["database"]["engine"] == "sqlite"


def test_auth_lifecycle_and_server_side_revocation(client):
    # Register
    reg = _register_user(client)
    assert reg.status_code == 201
    token = reg.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email fails cleanly
    dup = _register_user(client)
    assert dup.status_code == 409

    # Protected /me works with valid token
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.get_json()["user"]["username"] == "alice_dev"

    # Password change revokes old token and returns fresh token
    pw_res = client.put(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "StrongPassword123!", "new_password": "NewStrongPassword456!"},
    )
    assert pw_res.status_code == 200
    new_token = pw_res.get_json()["token"]
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    new_headers = {"Authorization": f"Bearer {new_token}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200

    # Logout revokes active token immediately
    assert client.post("/api/auth/logout", headers=new_headers).status_code == 200
    assert client.get("/api/auth/me", headers=new_headers).status_code == 401

    # Login works with new password only
    bad_login = client.post("/api/auth/login", json={"identifier": "alice@example.com", "password": "StrongPassword123!"})
    assert bad_login.status_code == 401
    good_login = client.post("/api/auth/login", json={"identifier": "alice@example.com", "password": "NewStrongPassword456!"})
    assert good_login.status_code == 200


def test_preferences_exclusions_locations_schedules_themes_and_history(client):
    token = _register_user(client, "bob_dev", "bob@example.com").get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Preferences persistence
    upd = client.put(
        "/api/preferences",
        headers=headers,
        json={
            "adaptation_mode": "conservative",
            "color_temperature": "cool",
            "theme_intensity": 0.45,
            "dark_mode": "dark",
            "preferred_city": "Bengaluru",
            "reduced_motion": True,
        },
    )
    assert upd.status_code == 200
    prefs = client.get("/api/preferences", headers=headers).get_json()["preferences"]
    assert prefs["adaptation_mode"] == "conservative"
    assert prefs["color_temperature"] == "cool"
    assert prefs["theme_intensity"] == pytest.approx(0.45)
    assert prefs["dark_mode"] == "dark"
    assert prefs["reduced_motion"] is True

    # Invalid enum rejected
    bad = client.put("/api/preferences", headers=headers, json={"adaptation_mode": "neon_crazy"})
    assert bad.status_code == 400

    # Exclusions CRUD
    excl = client.post("/api/exclusions", headers=headers, json={"domain": "https://www.Figma.com/file/123", "reason": "Design fidelity"})
    assert excl.status_code == 201
    excl_id = excl.get_json()["exclusion"]["id"]
    assert excl.get_json()["exclusion"]["domain"] == "figma.com"
    assert len(client.get("/api/exclusions", headers=headers).get_json()["exclusions"]) == 1
    assert client.delete(f"/api/exclusions/{excl_id}", headers=headers).status_code == 200

    # Saved Locations CRUD
    loc = client.post(
        "/api/weather/locations",
        headers=headers,
        json={"city_name": "Bengaluru", "country_code": "IN", "latitude": 12.9716, "longitude": 77.5946, "is_default": True},
    )
    assert loc.status_code == 201
    loc_id = loc.get_json()["location"]["id"]
    assert len(client.get("/api/weather/locations", headers=headers).get_json()["locations"]) == 1
    assert client.delete(f"/api/weather/locations/{loc_id}", headers=headers).status_code == 200

    # Schedules update
    sched_upd = client.put(
        "/api/schedules",
        headers=headers,
        json={
            "schedules": [
                {"period_key": "night", "label": "Night", "start_hour": 19, "end_hour": 6, "enabled": True, "force_dark": True, "color_temperature": "cool"}
            ]
        },
    )
    assert sched_upd.status_code == 200
    night = [s for s in sched_upd.get_json()["schedules"] if s["period_key"] == "night"][0]
    assert night["start_hour"] == 19

    # Themes create + history + delete
    t_res = client.post(
        "/api/themes",
        headers=headers,
        json={
            "name": "Rainy Focus",
            "weather_condition": "rainy",
            "time_period": "afternoon",
            "adaptation_mode": "enhanced",
            "temperature_c": 22.0,
        },
    )
    assert t_res.status_code == 201
    theme_id = t_res.get_json()["theme"]["id"]
    assert len(client.get("/api/themes", headers=headers).get_json()["themes"]) == 1
    hist = client.get("/api/themes/history", headers=headers).get_json()["history"]
    assert len(hist) == 1
    assert hist[0]["wcag_passed"] is True
    assert client.delete(f"/api/themes/{theme_id}", headers=headers).status_code == 200


def test_weather_demo_endpoint_and_authorization_isolation(client):
    demo = client.get("/api/weather/current?demo=snow&hour=22")
    assert demo.status_code == 200
    data = demo.get_json()
    assert data["weather"]["is_demo"] is True
    assert data["weather"]["weather_condition"] == "snow"
    assert data["theme"]["is_dark"] is True
    assert data["theme"]["wcag_report"]["passed"] is True

    # Invalid coordinates rejected
    bad_coords = client.get("/api/weather/current?lat=999&lon=0")
    assert bad_coords.status_code == 400

    # Private endpoints reject unauthenticated access
    assert client.get("/api/preferences").status_code == 401
    assert client.get("/api/themes").status_code == 401
    assert client.get("/api/schedules").status_code == 401
