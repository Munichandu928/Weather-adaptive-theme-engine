"""SQLite-compatible schema bootstrap strictly for tests and zero-config local dev.

Production deployments MUST use MySQL with database/schema.sql.
"""

from __future__ import annotations

SQLITE_SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
      id              INTEGER PRIMARY KEY AUTOINCREMENT,
      username        TEXT NOT NULL UNIQUE,
      email           TEXT NOT NULL UNIQUE,
      password_hash   TEXT NOT NULL,
      token_version   INTEGER NOT NULL DEFAULT 1,
      is_active       INTEGER NOT NULL DEFAULT 1,
      created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_preferences (
      id                  INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id             INTEGER NOT NULL UNIQUE,
      adaptation_mode     TEXT NOT NULL DEFAULT 'enhanced',
      control_mode        TEXT NOT NULL DEFAULT 'auto',
      weather_enabled     INTEGER NOT NULL DEFAULT 1,
      time_enabled        INTEGER NOT NULL DEFAULT 1,
      auto_switch         INTEGER NOT NULL DEFAULT 1,
      dark_mode           TEXT NOT NULL DEFAULT 'auto',
      color_temperature   TEXT NOT NULL DEFAULT 'neutral',
      theme_intensity     REAL NOT NULL DEFAULT 0.70,
      brightness_offset   REAL NOT NULL DEFAULT 0.00,
      transition_ms       INTEGER NOT NULL DEFAULT 600,
      reduced_motion      INTEGER NOT NULL DEFAULT 0,
      manual_theme_key    TEXT NULL,
      preferred_city      TEXT NULL,
      preferred_lat       REAL NULL,
      preferred_lon       REAL NULL,
      priority_order_json TEXT NOT NULL,
      created_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS saved_locations (
      id           INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id      INTEGER NOT NULL,
      label        TEXT NOT NULL,
      city_name    TEXT NOT NULL,
      country_code TEXT NULL,
      latitude     REAL NOT NULL,
      longitude    REAL NOT NULL,
      is_default   INTEGER NOT NULL DEFAULT 0,
      created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      UNIQUE (user_id, latitude, longitude),
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS theme_configurations (
      id                 INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id            INTEGER NOT NULL,
      name               TEXT NOT NULL,
      description        TEXT NULL,
      weather_condition  TEXT NOT NULL DEFAULT 'sunny',
      time_period        TEXT NOT NULL DEFAULT 'morning',
      adaptation_mode    TEXT NOT NULL DEFAULT 'custom',
      color_temperature  TEXT NOT NULL DEFAULT 'neutral',
      theme_intensity    REAL NOT NULL DEFAULT 0.70,
      brightness_offset  REAL NOT NULL DEFAULT 0.00,
      is_dark            INTEGER NOT NULL DEFAULT 0,
      palette_json       TEXT NOT NULL,
      wcag_report_json   TEXT NOT NULL,
      is_favorite        INTEGER NOT NULL DEFAULT 0,
      created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS theme_history (
      id                 INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id            INTEGER NOT NULL,
      theme_name         TEXT NOT NULL,
      weather_condition  TEXT NOT NULL,
      temperature_c      REAL NULL,
      time_period        TEXT NOT NULL,
      adaptation_mode    TEXT NOT NULL DEFAULT 'enhanced',
      decision_source    TEXT NOT NULL,
      palette_json       TEXT NOT NULL,
      wcag_passed        INTEGER NOT NULL DEFAULT 1,
      min_contrast_ratio REAL NOT NULL DEFAULT 4.50,
      applied_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS theme_schedules (
      id                 INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id            INTEGER NOT NULL,
      period_key         TEXT NOT NULL,
      label              TEXT NOT NULL,
      start_hour         INTEGER NOT NULL,
      end_hour           INTEGER NOT NULL,
      enabled            INTEGER NOT NULL DEFAULT 1,
      force_dark         INTEGER NOT NULL DEFAULT 0,
      override_theme_key TEXT NULL,
      color_temperature  TEXT NOT NULL DEFAULT 'neutral',
      intensity_override REAL NULL,
      updated_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      UNIQUE (user_id, period_key),
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS website_exclusions (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id     INTEGER NOT NULL,
      domain      TEXT NOT NULL,
      reason      TEXT NULL,
      created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      UNIQUE (user_id, domain),
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
]
