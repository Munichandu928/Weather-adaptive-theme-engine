# REST API Documentation

Base URL (local development): `http://127.0.0.1:5000`

All responses are JSON containing `"ok": true` or `"ok": false`. Protected endpoints expect:
```http
Authorization: Bearer <signed_token>
```

---

## Health

### `GET /api/health`
Returns service status, database connectivity, and whether `OPENWEATHER_API_KEY` is configured (without exposing its value).

---

## Authentication

### `POST /api/auth/register`
Creates a user, seeds default preferences and daily schedules, and returns a signed bearer token (`201 Created`).
```json
{ "username": "alice_dev", "email": "alice@example.com", "password": "StrongPassword123!" }
```

### `POST /api/auth/login`
Authenticates by `identifier` (email or username) and `password`. Returns a signed token (`200 OK`).

### `POST /api/auth/logout` *(Auth required)*
Increments `users.token_version` so all previously issued tokens for that account are immediately revoked server-side.

### `GET /api/auth/me` *(Auth required)*
Returns the authenticated user's profile (`id`, `username`, `email`).

### `PUT /api/auth/password` *(Auth required)*
Updates password, increments `token_version` (invalidating old sessions), and returns a fresh token.

---

## Weather & Locations

### `GET /api/weather/current` *(Optional Auth)*
Query parameters (choose one):
- `city=London`
- `lat=12.97&lon=77.59`
- `demo=snow&hour=22` *(simulated — zero external API requests)*
- `refresh=1` *(bypass 15-minute cache)*

Returns `{ ok, weather, context, theme }`. When live API is unavailable or unconfigured, returns an explicit fallback record with `"is_fallback": true`.

### `GET /api/weather/demo`
Lists demo weather presets, or returns a simulated weather+theme payload when `?condition=<key>&hour=<0..23>` is provided.

### `GET /api/weather/locations` *(Auth required)*
### `POST /api/weather/locations` *(Auth required)*
```json
{ "label": "Home", "city_name": "Bengaluru", "country_code": "IN", "latitude": 12.9716, "longitude": 77.5946, "is_default": true }
```
### `DELETE /api/weather/locations/<id>` *(Auth required)*

---

## Preferences & Exclusions

### `GET /api/preferences` *(Auth required)*
Returns `{ ok, preferences, exclusions }`.

### `PUT /api/preferences` *(Auth required)*
Updates any subset of `adaptation_mode`, `control_mode`, `weather_enabled`, `time_enabled`, `auto_switch`, `dark_mode`, `color_temperature`, `theme_intensity`, `brightness_offset`, `transition_ms`, `reduced_motion`, `manual_theme_key`, `preferred_city`, `preferred_lat`, `preferred_lon`, `priority_order`.

### `GET /api/exclusions` *(Auth required)*
### `POST /api/exclusions` *(Auth required)*
```json
{ "domain": "figma.com", "reason": "Design color fidelity" }
```
### `DELETE /api/exclusions/<id>` *(Auth required)*

---

## Themes & History

### `GET /api/themes` *(Auth required)*
Lists saved theme configurations.

### `POST /api/themes` *(Auth required)*
Deterministically generates, WCAG-validates, stores a reusable theme configuration, and records a history entry (`201 Created`).

### `DELETE /api/themes/<id>` *(Auth required)*

### `POST /api/themes/generate` *(Optional Auth)*
Stateless deterministic HSL theme generation endpoint. If authenticated and `"record_history": true`, logs the generated theme to `theme_history`.

### `GET /api/themes/history?limit=25` *(Auth required)*
Returns chronological theme history with palette swatches and WCAG pass status.

---

## Schedules

### `GET /api/schedules` *(Auth required)*
Lists the user's 6 daily schedule periods (`sunrise`, `morning`, `daylight`, `afternoon`, `sunset`, `night`).

### `PUT /api/schedules` *(Auth required)*
```json
{
  "schedules": [
    {
      "period_key": "night",
      "label": "Night",
      "start_hour": 20,
      "end_hour": 6,
      "enabled": true,
      "force_dark": true,
      "color_temperature": "cool"
    }
  ]
}
```
