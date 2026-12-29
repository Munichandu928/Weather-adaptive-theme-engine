-- =============================================================================
-- Weather-Adaptive Theme Engine — Development Seed Data
-- Run AFTER schema.sql. Replace the placeholder password hash before use!
-- Generate a real hash using:
--   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('YOUR_STRONG_PASSWORD'))"
-- =============================================================================

USE weather_theme_engine;

-- Development-only sample user (password_hash is intentionally locked/non-loginable
-- until replaced with a real hash generated locally or registered via /api/auth/register).
INSERT IGNORE INTO users (id, username, email, password_hash, is_active)
VALUES (
  1,
  'demo_dev',
  'demo_dev@example.local',
  '!LOCKED_REPLACE_WITH_WERKZEUG_HASH!',
  1
);

INSERT IGNORE INTO user_preferences (
  user_id, adaptation_mode, control_mode, weather_enabled, time_enabled,
  auto_switch, dark_mode, color_temperature, theme_intensity, brightness_offset,
  transition_ms, reduced_motion, preferred_city, preferred_lat, preferred_lon,
  priority_order_json
)
VALUES (
  1, 'enhanced', 'auto', 1, 1,
  1, 'auto', 'neutral', 0.70, 0.00,
  600, 0, 'Bengaluru', 12.971600, 77.594600,
  JSON_ARRAY('manual_override', 'schedule', 'nighttime', 'weather', 'default')
);

INSERT IGNORE INTO saved_locations (user_id, label, city_name, country_code, latitude, longitude, is_default)
VALUES
  (1, 'Home', 'Bengaluru', 'IN', 12.971600, 77.594600, 1),
  (1, 'Study Abroad Ref', 'London', 'GB', 51.507200, -0.127600, 0),
  (1, 'Winter Ref', 'Reykjavik', 'IS', 64.146600, -21.942600, 0);

INSERT IGNORE INTO theme_schedules (
  user_id, period_key, label, start_hour, end_hour, enabled, force_dark, color_temperature
)
VALUES
  (1, 'sunrise',   'Sunrise',   6,  9,  1, 0, 'warm'),
  (1, 'morning',   'Morning',   9,  12, 1, 0, 'neutral'),
  (1, 'daylight',  'Daylight',  12, 15, 1, 0, 'neutral'),
  (1, 'afternoon', 'Afternoon', 15, 18, 1, 0, 'warm'),
  (1, 'sunset',    'Sunset',    18, 20, 1, 0, 'warm'),
  (1, 'night',     'Night',     20, 6,  1, 1, 'cool');

INSERT IGNORE INTO website_exclusions (user_id, domain, reason)
VALUES
  (1, 'mail.google.com', 'Preserve custom inbox readability'),
  (1, 'figma.com', 'Design tool requires exact color fidelity');
