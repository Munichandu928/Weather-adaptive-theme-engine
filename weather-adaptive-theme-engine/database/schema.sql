-- =============================================================================
-- Weather-Adaptive Theme Engine — MySQL Database Schema (MySQL 8.0+ / 9.x)
-- =============================================================================

CREATE DATABASE IF NOT EXISTS weather_theme_engine
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE weather_theme_engine;

-- 1. Users
CREATE TABLE IF NOT EXISTS users (
  id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  username        VARCHAR(60)  NOT NULL,
  email           VARCHAR(255) NOT NULL,
  password_hash   VARCHAR(255) NOT NULL,
  token_version   INT UNSIGNED NOT NULL DEFAULT 1,
  is_active       TINYINT(1)   NOT NULL DEFAULT 1,
  created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_users_username UNIQUE (username),
  CONSTRAINT uq_users_email UNIQUE (email),
  INDEX idx_users_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. User Preferences (1:1 with users; privacy-first — no demographic data)
CREATE TABLE IF NOT EXISTS user_preferences (
  id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id             BIGINT UNSIGNED NOT NULL,
  adaptation_mode     ENUM('conservative', 'enhanced', 'custom') NOT NULL DEFAULT 'enhanced',
  control_mode        ENUM('auto', 'manual') NOT NULL DEFAULT 'auto',
  weather_enabled     TINYINT(1)      NOT NULL DEFAULT 1,
  time_enabled        TINYINT(1)      NOT NULL DEFAULT 1,
  auto_switch         TINYINT(1)      NOT NULL DEFAULT 1,
  dark_mode           ENUM('auto', 'light', 'dark') NOT NULL DEFAULT 'auto',
  color_temperature   ENUM('warm', 'neutral', 'cool') NOT NULL DEFAULT 'neutral',
  theme_intensity     DECIMAL(4,2)    NOT NULL DEFAULT 0.70,
  brightness_offset   DECIMAL(4,2)    NOT NULL DEFAULT 0.00,
  transition_ms       INT UNSIGNED    NOT NULL DEFAULT 600,
  reduced_motion      TINYINT(1)      NOT NULL DEFAULT 0,
  manual_theme_key    VARCHAR(40)     NULL,
  preferred_city      VARCHAR(120)    NULL,
  preferred_lat       DECIMAL(9,6)    NULL,
  preferred_lon       DECIMAL(9,6)    NULL,
  priority_order_json JSON            NOT NULL,
  created_at          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_user_preferences_user UNIQUE (user_id),
  CONSTRAINT fk_user_preferences_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_theme_intensity CHECK (theme_intensity >= 0.00 AND theme_intensity <= 1.00),
  CONSTRAINT chk_brightness_offset CHECK (brightness_offset >= -0.30 AND brightness_offset <= 0.30),
  CONSTRAINT chk_transition_ms CHECK (transition_ms <= 5000)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Saved Locations
CREATE TABLE IF NOT EXISTS saved_locations (
  id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id      BIGINT UNSIGNED NOT NULL,
  label        VARCHAR(80)     NOT NULL,
  city_name    VARCHAR(120)    NOT NULL,
  country_code CHAR(2)         NULL,
  latitude     DECIMAL(9,6)    NOT NULL,
  longitude    DECIMAL(9,6)    NOT NULL,
  is_default   TINYINT(1)      NOT NULL DEFAULT 0,
  created_at   TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_saved_locations_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT uq_saved_locations_coords UNIQUE (user_id, latitude, longitude),
  INDEX idx_saved_locations_user_default (user_id, is_default)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Saved Theme Configurations
CREATE TABLE IF NOT EXISTS theme_configurations (
  id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id            BIGINT UNSIGNED NOT NULL,
  name               VARCHAR(100)    NOT NULL,
  description        VARCHAR(255)    NULL,
  weather_condition  VARCHAR(40)     NOT NULL DEFAULT 'sunny',
  time_period        VARCHAR(40)     NOT NULL DEFAULT 'morning',
  adaptation_mode    ENUM('conservative', 'enhanced', 'custom') NOT NULL DEFAULT 'custom',
  color_temperature  ENUM('warm', 'neutral', 'cool') NOT NULL DEFAULT 'neutral',
  theme_intensity    DECIMAL(4,2)    NOT NULL DEFAULT 0.70,
  brightness_offset  DECIMAL(4,2)    NOT NULL DEFAULT 0.00,
  is_dark            TINYINT(1)      NOT NULL DEFAULT 0,
  palette_json       JSON            NOT NULL,
  wcag_report_json   JSON            NOT NULL,
  is_favorite        TINYINT(1)      NOT NULL DEFAULT 0,
  created_at         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_theme_configurations_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_theme_configs_user (user_id, created_at),
  INDEX idx_theme_configs_condition (weather_condition, time_period)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Theme History
CREATE TABLE IF NOT EXISTS theme_history (
  id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id            BIGINT UNSIGNED NOT NULL,
  theme_name         VARCHAR(100)    NOT NULL,
  weather_condition  VARCHAR(40)     NOT NULL,
  temperature_c      DECIMAL(5,2)    NULL,
  time_period        VARCHAR(40)     NOT NULL,
  adaptation_mode    ENUM('conservative', 'enhanced', 'custom') NOT NULL DEFAULT 'enhanced',
  decision_source    VARCHAR(60)     NOT NULL,
  palette_json       JSON            NOT NULL,
  wcag_passed        TINYINT(1)      NOT NULL DEFAULT 1,
  min_contrast_ratio DECIMAL(5,2)    NOT NULL DEFAULT 4.50,
  applied_at         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_theme_history_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_theme_history_user_time (user_id, applied_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Daily Theme Schedules
CREATE TABLE IF NOT EXISTS theme_schedules (
  id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id            BIGINT UNSIGNED NOT NULL,
  period_key         ENUM('sunrise', 'morning', 'daylight', 'afternoon', 'sunset', 'night') NOT NULL,
  label              VARCHAR(60)     NOT NULL,
  start_hour         TINYINT UNSIGNED NOT NULL,
  end_hour           TINYINT UNSIGNED NOT NULL,
  enabled            TINYINT(1)      NOT NULL DEFAULT 1,
  force_dark         TINYINT(1)      NOT NULL DEFAULT 0,
  override_theme_key VARCHAR(40)     NULL,
  color_temperature  ENUM('warm', 'neutral', 'cool') NOT NULL DEFAULT 'neutral',
  intensity_override DECIMAL(4,2)    NULL,
  updated_at         TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_theme_schedules_user_period UNIQUE (user_id, period_key),
  CONSTRAINT fk_theme_schedules_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_start_hour CHECK (start_hour <= 23),
  CONSTRAINT chk_end_hour CHECK (end_hour <= 24),
  CONSTRAINT chk_schedule_intensity CHECK (intensity_override IS NULL OR (intensity_override >= 0.00 AND intensity_override <= 1.00))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Website Exclusions (for Chrome extension)
CREATE TABLE IF NOT EXISTS website_exclusions (
  id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id     BIGINT UNSIGNED NOT NULL,
  domain      VARCHAR(255)    NOT NULL,
  reason      VARCHAR(160)    NULL,
  created_at  TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_website_exclusions_user_domain UNIQUE (user_id, domain),
  CONSTRAINT fk_website_exclusions_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_website_exclusions_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
