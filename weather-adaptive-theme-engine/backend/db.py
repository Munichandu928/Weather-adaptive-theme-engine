"""Database abstraction layer supporting MySQL (primary) and SQLite (tests/dev)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from flask import Flask, current_app, g

from backend.schema_compat import SQLITE_SCHEMA_STATEMENTS

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:  # pragma: no cover - optional when running sqlite-only tests
    pymysql = None
    DictCursor = None


def _adapt_sql_for_sqlite(query: str) -> str:
    """Convert MySQL %s positional placeholders to SQLite ? placeholders."""
    return query.replace("%s", "?")


class Database:
    """Thin parameterized query helper bound to the Flask application lifecycle."""

    def __init__(self, app: Flask | None = None) -> None:
        self._shared_sqlite_conn: sqlite3.Connection | None = None
        if app is not None:
            self.init_app(app)

    def init_app(self, app: Flask) -> None:
        app.extensions["wate_db"] = self
        app.teardown_appcontext(self.close_connection)

        if app.config["DB_ENGINE"] == "sqlite":
            conn = self._open_sqlite(app)
            if app.config["SQLITE_PATH"] == ":memory:":
                self._shared_sqlite_conn = conn
            else:
                conn.close()

    def _open_sqlite(self, app: Flask) -> sqlite3.Connection:
        conn = sqlite3.connect(
            app.config["SQLITE_PATH"],
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        cur = conn.cursor()
        for stmt in SQLITE_SCHEMA_STATEMENTS:
            cur.execute(stmt)
        conn.commit()
        return conn

    def get_connection(self) -> Any:
        if "db_conn" not in g:
            engine = current_app.config["DB_ENGINE"]
            if engine == "sqlite":
                if self._shared_sqlite_conn is not None:
                    g.db_conn = self._shared_sqlite_conn
                    g.db_shared = True
                else:
                    g.db_conn = self._open_sqlite(current_app)
                    g.db_shared = False
            elif engine == "mysql":
                if pymysql is None:
                    raise RuntimeError(
                        "PyMySQL is not installed. Run: pip install -r requirements.txt"
                    )
                g.db_conn = pymysql.connect(
                    host=current_app.config["MYSQL_HOST"],
                    port=current_app.config["MYSQL_PORT"],
                    user=current_app.config["MYSQL_USER"],
                    password=current_app.config["MYSQL_PASSWORD"],
                    database=current_app.config["MYSQL_DATABASE"],
                    charset="utf8mb4",
                    cursorclass=DictCursor,
                    autocommit=False,
                    connect_timeout=5,
                )
                g.db_shared = False
            else:
                raise ValueError(f"Unsupported DB_ENGINE: {engine}")
        return g.db_conn

    def close_connection(self, _exc: BaseException | None = None) -> None:
        conn = g.pop("db_conn", None)
        is_shared = g.pop("db_shared", False)
        if conn is not None and not is_shared:
            conn.close()

    def fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        conn = self.get_connection()
        if current_app.config["DB_ENGINE"] == "sqlite":
            cur = conn.execute(_adapt_sql_for_sqlite(query), params)
            row = cur.fetchone()
            return dict(row) if row is not None else None
        with conn.cursor() as cur:
            cur.execute(query, params)
            row = cur.fetchone()
            return dict(row) if row is not None else None

    def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        conn = self.get_connection()
        if current_app.config["DB_ENGINE"] == "sqlite":
            cur = conn.execute(_adapt_sql_for_sqlite(query), params)
            return [dict(row) for row in cur.fetchall()]
        with conn.cursor() as cur:
            cur.execute(query, params)
            return [dict(row) for row in cur.fetchall()]

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        """Execute INSERT/UPDATE/DELETE and return lastrowid (or rowcount for non-insert)."""
        conn = self.get_connection()
        if current_app.config["DB_ENGINE"] == "sqlite":
            cur = conn.execute(_adapt_sql_for_sqlite(query), params)
            conn.commit()
            return cur.lastrowid if query.lstrip().upper().startswith("INSERT") else cur.rowcount
        with conn.cursor() as cur:
            cur.execute(query, params)
            result = cur.lastrowid if query.lstrip().upper().startswith("INSERT") else cur.rowcount
        conn.commit()
        return int(result or 0)

    def ping(self) -> tuple[bool, str]:
        """Health check for database connectivity."""
        try:
            self.fetch_one("SELECT 1 AS ok")
            return True, current_app.config["DB_ENGINE"]
        except Exception as exc:  # pragma: no cover - runtime DB error reporting
            return False, str(exc)


def get_db() -> Database:
    return current_app.extensions["wate_db"]


def parse_json_field(value: Any, fallback: Any) -> Any:
    """Safely normalize JSON columns returned by MySQL (dict/list) or SQLite (str)."""
    if value is None:
        return fallback
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, (str, bytes)):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return fallback
    return fallback


DEFAULT_PRIORITY_ORDER = [
    "manual_override",
    "schedule",
    "nighttime",
    "weather",
    "default",
]

DEFAULT_SCHEDULES = [
    ("sunrise", "Sunrise", 6, 9, 1, 0, "warm"),
    ("morning", "Morning", 9, 12, 1, 0, "neutral"),
    ("daylight", "Daylight", 12, 15, 1, 0, "neutral"),
    ("afternoon", "Afternoon", 15, 18, 1, 0, "warm"),
    ("sunset", "Sunset", 18, 20, 1, 0, "warm"),
    ("night", "Night", 20, 6, 1, 1, "cool"),
]


def seed_defaults_for_user(db: Database, user_id: int) -> None:
    """Initialize default preferences and daily schedules for a newly registered user."""
    db.execute(
        """
        INSERT INTO user_preferences (
          user_id, adaptation_mode, control_mode, weather_enabled, time_enabled,
          auto_switch, dark_mode, color_temperature, theme_intensity, brightness_offset,
          transition_ms, reduced_motion, priority_order_json
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            "enhanced",
            "auto",
            1,
            1,
            1,
            "auto",
            "neutral",
            0.70,
            0.00,
            600,
            0,
            json.dumps(DEFAULT_PRIORITY_ORDER),
        ),
    )

    for period_key, label, start_h, end_h, enabled, force_dark, temp in DEFAULT_SCHEDULES:
        db.execute(
            """
            INSERT INTO theme_schedules (
              user_id, period_key, label, start_hour, end_hour, enabled, force_dark, color_temperature
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, period_key, label, start_h, end_h, enabled, force_dark, temp),
        )
