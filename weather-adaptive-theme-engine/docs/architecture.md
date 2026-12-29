# System Architecture — Weather-Adaptive Theme Engine

## 1. Design Philosophy

The system separates **environmental signal collection**, **user preference arbitration**, **deterministic color mathematics**, **WCAG 2.1 AA accessibility enforcement**, and **reversible DOM adaptation** into independent, testable layers.

Crucially, the engine avoids demographic profiling (age/gender assumptions) in compliance with GDPR/CCPA/India DPDP privacy principles. Personalization is driven by explicit user preferences (warm/cool/neutral tone, intensity, brightness, dark mode, adaptation mode, daily schedule) layered above live weather and local time.

## 2. High-Level Architecture

```mermaid
flowchart LR
  subgraph Client["Client Layer"]
    EXT["Chrome Extension (MV3)\nPopup · Options · Content Script"]
    DASH["Responsive Web Dashboard\nLive Preview · Controls · History"]
  end

  subgraph Backend["Flask REST API (backend/)"]
    AUTH["Auth & Token Versioning"]
    WEATHER["Weather Service\n(OpenWeather Proxy + 15-min Cache)"]
    CTX["Context Detection Engine\n(Priority Rules + Solar Time)"]
    THEME["Deterministic HSL Theme Engine\n(16 Semantic Tokens)"]
    WCAG["WCAG 2.1 AA Engine\n(Luminance + Auto-Repair)"]
  end

  subgraph Data["Persistence & External"]
    DB[("MySQL 8/9 Database\n7 Relational Tables")]
    OW["OpenWeather API\n(Server-side Secret Key)"]
  end

  EXT -->|REST / Cache| WEATHER
  DASH -->|REST / Bearer Token| Backend
  DASH <-->|postMessage Bridge| EXT
  WEATHER -->|Secret API Key| OW
  WEATHER --> CTX --> THEME --> WCAG --> DASH
  WCAG --> EXT
  AUTH --> DB
  Backend --> DB
```

## 3. Core Engineering Safeguards

1. **No Exposed API Keys**: OpenWeather credentials live strictly in the backend `.env` file. Neither the dashboard nor the Chrome extension ever calls OpenWeather directly.
2. **Geolocation Permission UX**: Location is requested only after explicit user interaction. Denying permission falls back cleanly to manual city search, saved locations, or offline demo mode.
3. **CSS Variable Isolation**: Every generated CSS custom property uses the `--wate-*` namespace so host websites' `--primary-color` or brand variables are never overwritten.
4. **15-Minute Caching**: Both backend (`WeatherCache`, default 900s TTL) and Chrome extension (`chrome.storage.local` + `chrome.alarms`) cache weather responses to reduce API cost and latency.
5. **WCAG 2.1 AA Gate**: Before any palette is returned or applied, foreground/background combinations are validated against 4.5:1 (normal text) and 3.0:1 (UI/focus/large text) contrast ratios and automatically adjusted if needed.
6. **User Preference Priority**:
   1. `manual_override`
   2. `schedule`
   3. `nighttime`
   4. `weather`
   5. `default`
   Additionally, explicit `dark_mode` (`dark` or `light`) always overrides automatic nighttime detection.
7. **Reversible Adaptation & Loop-Safe Observer**: The content script injects a single `<style id="wate-adaptive-style">` tag and tracks dynamic elements with `data-wate-surface="true"`. A throttled `MutationObserver` ignores its own DOM mutations and `restoreOriginalTheme()` removes every injected tag, attribute, and CSS variable cleanly.

## 4. Database Schema Overview

All 7 MySQL tables reside in `database/schema.sql`:

| Table | Purpose | Key Constraints |
|---|---|---|
| `users` | Accounts, salted password hashes, `token_version` for server-side logout/revocation | Unique `username`, unique `email` |
| `user_preferences` | 1:1 user adaptation preferences & priority order JSON | FK `user_id` (unique), CHECK bounds |
| `saved_locations` | User's saved cities and coordinates | Unique `(user_id, latitude, longitude)` |
| `theme_configurations` | Reusable saved theme presets with palette + WCAG report JSON | FK `user_id` |
| `theme_history` | Historical log of generated/applied themes and contrast ratios | Indexed `(user_id, applied_at)` |
| `theme_schedules` | Per-user daily time-period overrides (`sunrise`..`night`) | Unique `(user_id, period_key)` |
| `website_exclusions` | Domains excluded from Chrome extension adaptation | Unique `(user_id, domain)` |

## 5. Known Technical Limitations

- Closed Shadow DOM trees and cross-origin `<iframe>` documents cannot be modified by standard MV3 content scripts.
- Sites relying heavily on inline styles or `!important` declarations may resist partial color adaptation in Conservative/Enhanced modes.
- Chrome system pages (`chrome://`, Chrome Web Store, PDF viewer) disallow content script injection by browser security policy.
