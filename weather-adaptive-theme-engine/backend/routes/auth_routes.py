"""Authentication routes: register, login, logout, me, password change."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from backend.auth import (
    generate_token,
    hash_password,
    login_required,
    verify_password,
)
from backend.db import get_db, seed_defaults_for_user
from backend.validators import validate_email, validate_password, validate_username

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    body = request.get_json(silent=True) or {}
    username, err = validate_username(body.get("username"))
    if err:
        return jsonify({"ok": False, "error": err}), 400
    email, err = validate_email(body.get("email"))
    if err:
        return jsonify({"ok": False, "error": err}), 400
    password, err = validate_password(body.get("password"))
    if err:
        return jsonify({"ok": False, "error": err}), 400

    db = get_db()
    existing = db.fetch_one(
        "SELECT id FROM users WHERE username = %s OR email = %s",
        (username, email),
    )
    if existing:
        return (
            jsonify({"ok": False, "error": "Username or email is already registered."}),
            409,
        )

    pw_hash = hash_password(password)
    user_id = db.execute(
        "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
        (username, email, pw_hash),
    )
    seed_defaults_for_user(db, user_id)

    token = generate_token(user_id, username, token_version=1)
    return (
        jsonify(
            {
                "ok": True,
                "token": token,
                "user": {"id": user_id, "username": username, "email": email},
            }
        ),
        201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    body = request.get_json(silent=True) or {}
    identifier = str(body.get("identifier") or body.get("email") or body.get("username") or "").strip()
    password = body.get("password") or ""
    if not identifier or not isinstance(password, str) or not password:
        return jsonify({"ok": False, "error": "Email/username and password are required."}), 400

    db = get_db()
    user = db.fetch_one(
        """
        SELECT id, username, email, password_hash, token_version, is_active
        FROM users
        WHERE lower(email) = lower(%s) OR lower(username) = lower(%s)
        """,
        (identifier, identifier),
    )
    if not user or not user["is_active"] or not verify_password(user["password_hash"], password):
        return jsonify({"ok": False, "error": "Invalid credentials."}), 401

    token = generate_token(
        int(user["id"]), user["username"], int(user["token_version"])
    )
    return jsonify(
        {
            "ok": True,
            "token": token,
            "user": {
                "id": int(user["id"]),
                "username": user["username"],
                "email": user["email"],
            },
        }
    )


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Server-side token revocation by incrementing token_version."""
    db = get_db()
    db.execute(
        "UPDATE users SET token_version = token_version + 1 WHERE id = %s",
        (g.current_user["id"],),
    )
    return jsonify({"ok": True, "message": "Logged out and active tokens revoked."})


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    return jsonify(
        {
            "ok": True,
            "user": {
                "id": g.current_user["id"],
                "username": g.current_user["username"],
                "email": g.current_user["email"],
            },
        }
    )


@auth_bp.route("/password", methods=["PUT"])
@login_required
def change_password():
    body = request.get_json(silent=True) or {}
    current_pw = body.get("current_password") or ""
    new_pw, err = validate_password(body.get("new_password"))
    if err:
        return jsonify({"ok": False, "error": err}), 400

    db = get_db()
    row = db.fetch_one(
        "SELECT password_hash, token_version FROM users WHERE id = %s",
        (g.current_user["id"],),
    )
    if not row or not verify_password(row["password_hash"], current_pw):
        return jsonify({"ok": False, "error": "Current password is incorrect."}), 401

    new_hash = hash_password(new_pw)
    new_version = int(row["token_version"]) + 1
    db.execute(
        "UPDATE users SET password_hash = %s, token_version = %s WHERE id = %s",
        (new_hash, new_version, g.current_user["id"]),
    )
    fresh_token = generate_token(
        g.current_user["id"], g.current_user["username"], new_version
    )
    return jsonify(
        {
            "ok": True,
            "message": "Password updated successfully.",
            "token": fresh_token,
        }
    )
