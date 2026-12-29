"""Secure authentication helpers: password hashing, signed revocable tokens, decorators."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from backend.db import get_db

TOKEN_SALT = "wate-auth-token-v1"


def hash_password(plain_password: str) -> str:
    """Hash a password using Werkzeug's strong salted KDF."""
    return generate_password_hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify a plaintext password against a stored hash safely."""
    if not password_hash or password_hash.startswith("!LOCKED"):
        return False
    return check_password_hash(password_hash, plain_password)


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)


def generate_token(user_id: int, username: str, token_version: int) -> str:
    """Generate a signed, expiring token bound to the user's token_version."""
    return _get_serializer().dumps(
        {"uid": int(user_id), "uname": username, "ver": int(token_version)}
    )


def verify_token(token: str) -> dict[str, Any] | None:
    """Verify token signature, expiry, active user status, and server-side revocation."""
    if not token:
        return None
    try:
        payload = _get_serializer().loads(
            token, max_age=current_app.config["TOKEN_EXPIRY_SECONDS"]
        )
    except (BadSignature, SignatureExpired):
        return None

    uid = payload.get("uid")
    ver = payload.get("ver")
    if not isinstance(uid, int) or not isinstance(ver, int):
        return None

    db = get_db()
    user = db.fetch_one(
        "SELECT id, username, email, token_version, is_active FROM users WHERE id = %s",
        (uid,),
    )
    if not user or not user["is_active"]:
        return None
    if int(user["token_version"]) != ver:
        return None

    return {
        "id": int(user["id"]),
        "username": user["username"],
        "email": user["email"],
        "token_version": int(user["token_version"]),
    }


def extract_bearer_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        return token or None
    return None


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Require a valid, non-revoked bearer token on an endpoint."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        token = extract_bearer_token()
        user = verify_token(token) if token else None
        if not user:
            return jsonify({"ok": False, "error": "Authentication required."}), 401
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def optional_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Populate g.current_user if a valid token is provided, else None."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        token = extract_bearer_token()
        g.current_user = verify_token(token) if token else None
        return fn(*args, **kwargs)

    return wrapper
