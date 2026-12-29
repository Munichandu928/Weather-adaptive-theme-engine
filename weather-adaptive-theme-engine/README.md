# Weather-Adaptive Theme Engine

A full-stack, privacy-first, WCAG 2.1 AA validated system that adapts website interfaces based on real-time weather conditions, temperature, local time (including sunrise/sunset), and user preferences.

Built as a complete final-year MCA software engineering project integrating a **Chrome Extension (Manifest V3)**, **Responsive Web Dashboard**, **Flask REST API**, **MySQL Database**, **OpenWeather Proxy Service**, **Deterministic HSL Theme Generator**, and **WCAG Contrast Validation Engine**.

---

## Problem Statement

Static light/dark website themes ignore real-world environmental context, while naive weather-theming scripts introduce serious engineering issues:
1. Exposing weather API keys in client-side JavaScript.
2. Breaking when users deny geolocation permission.
3. Clashing with host website CSS variables (`--primary-color`, etc.).
4. Collecting intrusive demographic data (age/gender) instead of explicit preferences.
5. Hammering external APIs on every page load without caching.
6. Producing unreadable foreground/background color combinations.
7. Overriding user preferences without manual control or reversibility.

## Objectives

- Deliver a secure, modular weather-adaptive theming platform with **zero client-side secret exposure**.
- Generate deterministic, continuous **HSL-based** palettes tailored to weather, temperature, time of day, and user preference.
- Enforce **WCAG 2.1 AA** contrast automatically (≥ 4.5:1 normal text, ≥ 3.0:1 large text/focus indicators).
- Provide **reversible, scoped** browser adaptation via a Manifest V3 Chrome extension using `--wate-*` CSS variables.
- Support graceful fallbacks, 15-minute caching, and a zero-API-call **Demo Mode**.

## Key Features

- **Weather Integration**: Server-side OpenWeather proxy, condition code classification (`sunny`, `partly_cloudy`, `cloudy`, `rainy`, `thunderstorm`, `snow`, `fog`, `mist`), response validation, 15-minute TTL cache, explicit fallback, and simulated demo mode.
- **Context Detection Engine**: Evaluates sunrise/sunset timestamps, local schedules (`sunrise`, `morning`, `daylight`, `afternoon`, `sunset`, `night`), and configurable priority rules (`manual_override` > `schedule` > `nighttime` > `weather` > `default`).
- **Deterministic HSL Theme Engine**: Generates 16 semantic CSS tokens (`--wate-primary`, `--wate-bg`, `--wate-surface`, `--wate-card-bg`, `--wate-text-primary`, etc.) with continuous temperature-to-hue mapping.
- **Three Adaptation Modes**: **Conservative** (minimal, identity-preserving), **Enhanced** (cards, nav, forms, buttons), and **Custom** (warm/cool/neutral tone, intensity, brightness offset).
- **WCAG 2.1 AA Accessibility Engine**: Computes relative luminance and contrast ratio; automatically adjusts failing pairs before applying any palette; honors `prefers-reduced-motion` and keyboard `:focus-visible`.
- **Chrome Extension (MV3)**: Background service worker, reversible content script with protected media/SVG/code blocks, loop-safe throttled `MutationObserver`, popup, settings page, website exclusions, and `Restore Original` button.
- **Responsive Web Dashboard**: Weather overview, live preview sandbox, interactive Demo Mode simulator, 16-token palette viewer with copy-to-clipboard, expandable WCAG audit table, daily schedule editor, saved themes/locations, website exclusions, and theme history.
- **Authentication & Security**: Salted password hashing (Werkzeug), signed expiring bearer tokens with server-side revocation (`token_version`), strict CORS, security headers, and parameterized SQL queries.

## Technology Stack

- **Frontend / Dashboard**: HTML5, CSS3, Vanilla JavaScript
- **Browser Extension**: Chrome Extension Manifest V3 (`chrome.storage`, `chrome.alarms`, `chrome.tabs`, `MutationObserver`)
- **Backend**: Python, Flask, Flask-CORS, Requests, python-dotenv, itsdangerous, Werkzeug
- **Database**: MySQL 8.0+/9.x (`PyMySQL`) — plus SQLite compatibility mode for automated tests
- **External API**: OpenWeather Current Weather API (server-side proxy only)
- **Testing**: `pytest` (Python unit & integration tests) and Node test runner (JS core & extension validation)

## System Architecture

See [docs/architecture.md](docs/architecture.md) for the full Mermaid architecture diagram, security model, and database schema breakdown.

## Project Structure

```text
weather-adaptive-theme-engine/
├── backend/
│   ├── app.py                   # Flask app factory, CORS, static dashboard serving
│   ├── config.py                # Env-driven configuration
│   ├── db.py                    # Parameterized MySQL/SQLite DB layer
│   ├── auth.py                  # Password hashing & revocable signed tokens
│   ├── validators.py            # Input validation & normalization
│   ├── schema_compat.py         # SQLite test schema helper
│   ├── routes/                  # REST API blueprints
│   └── services/                # weather, context, theme & WCAG engines
├── database/
│   ├── schema.sql               # MySQL DDL (7 tables, FKs, indexes, constraints)
│   └── seed.sql                 # Development seed data (no plaintext passwords)
├── shared/
│   └── theme-core.js            # Zero-dependency JS core engine
├── dashboard/
│   ├── index.html               # Responsive web dashboard
│   ├── css/                     # base.css & dashboard.css (--wate-* namespaced)
│   └── js/                      # api.js, auth.js, preview.js, app.js
├── extension/
│   ├── manifest.json            # Chrome Extension Manifest V3
│   ├── background.js            # Service worker (cache, alarms, messaging)
│   ├── content.js / content.css # Reversible scoped adaptation + MutationObserver
│   ├── popup.html / css / js    # Compact toolbar popup
│   ├── options.html / css / js  # Full settings page
│   ├── core/theme-core.js       # Synced copy of shared/theme-core.js
│   └── icons/                   # 16, 48, 128px PNG icons
├── tests/                       # pytest + Node test suites + HTML test page
├── docs/                        # architecture.md & api-documentation.md
├── .env.example
├── .gitignore
├── LICENSE
├── requirements.txt
└── run.py
```

## Installation & Configuration

### 1. Create a virtual environment and install dependencies

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Initialize MySQL Database

```bash
mysql -u root -p < database/schema.sql
mysql -u root -p < database/seed.sql
```

*(Optional)* For a quick local demo without MySQL, set `DB_ENGINE=sqlite` in `.env`.

### 3. Configure environment variables

Copy `.env.example` to `.env` and set your secrets (never commit `.env`):

```env
SECRET_KEY=<generate-a-long-random-string>
DB_ENGINE=mysql
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=wate_user
MYSQL_PASSWORD=<your-mysql-password>
MYSQL_DATABASE=weather_theme_engine
OPENWEATHER_API_KEY=<your-openweather-api-key>
```

### 4. Run the backend & dashboard

```bash
python run.py
```

Open `http://127.0.0.1:5000` in your browser. Demo Mode works immediately without an OpenWeather API key.

## Chrome Extension Installation

1. Open Google Chrome and navigate to `chrome://extensions/`.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked**.
4. Select the `extension/` folder inside this repository.
5. Click the extension icon in your toolbar to toggle adaptation, switch modes (`Conservative` / `Enhanced` / `Custom`), exclude a domain, or click **Restore Original**.
6. You can test adaptation safely on `tests/test_page.html` (static articles, protected media/SVG/code blocks, and dynamically injected cards).

## API Documentation

Full endpoint specifications and request/response examples are available in [docs/api-documentation.md](docs/api-documentation.md).

Key endpoints:
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/password`
- `GET /api/weather/current`, `GET /api/weather/demo`, `GET/POST/DELETE /api/weather/locations`
- `GET/PUT /api/preferences`, `GET/POST/DELETE /api/exclusions`
- `GET/POST/DELETE /api/themes`, `POST /api/themes/generate`, `GET /api/themes/history`
- `GET/PUT /api/schedules`
- `GET /api/health`

## Testing Instructions

Run Python unit & API integration tests:

```bash
pytest -v
```

Run JavaScript core & Chrome extension validation tests:

```bash
node tests/test_frontend_and_ext.mjs
```

## Screenshots

*(Add screenshots of the dashboard in Sunny/Rainy/Night modes, WCAG report table, and Chrome extension popup before publishing to GitHub.)*

## Known Limitations

- Closed Shadow DOM roots and cross-origin `<iframe>` elements cannot be accessed by MV3 content scripts.
- Chrome restricts content scripts on internal pages (`chrome://`, Chrome Web Store).
- Websites using aggressive inline styles or `!important` declarations may resist partial theming.
- Live weather requires a valid `OPENWEATHER_API_KEY` on the backend; otherwise explicit fallback/demo data is served.

## Future Enhancements

- Redis-backed distributed weather caching for multi-worker deployments.
- Per-website adaptation profiles (e.g. Conservative on news sites, Enhanced on docs).
- Browser sync across devices via Chrome Sync storage + authenticated backend polling.
- Automated Playwright end-to-end visual regression tests across diverse real websites.

## Contribution Guidelines

1. Fork the repository and create a feature branch.
2. Keep frontend and extension `theme-core.js` copies in sync.
3. Never commit `.env` files, API keys, or real user credentials.
4. Run `pytest -v` and `node tests/test_frontend_and_ext.mjs` before opening a pull request.

## License

Licensed under the [MIT License](LICENSE).
