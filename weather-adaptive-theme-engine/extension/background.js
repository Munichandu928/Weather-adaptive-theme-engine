/**
 * Weather-Adaptive Theme Engine — MV3 Background Service Worker.
 *
 * Responsibilities:
 * - Manage persistent settings in chrome.storage.local
 * - Fetch weather exclusively through the Flask backend proxy (no API secrets here)
 * - Cache weather responses for 15 minutes
 * - Schedule periodic refreshes using chrome.alarms
 * - Route messages between popup, options page, dashboard, and content scripts
 */
'use strict';

importScripts('core/theme-core.js');

const STORAGE_KEY = 'wate_ext_state';
const ALARM_NAME = 'wate-refresh-alarm';
const CACHE_TTL_MS = 15 * 60 * 1000;

const DEFAULT_CONFIG = {
  enabled: true,
  backendUrl: 'http://127.0.0.1:5000',
  city: 'Bengaluru',
  demoMode: true,
  demoCondition: 'sunny',
  adaptationMode: 'enhanced', // conservative | enhanced | custom
  darkMode: 'auto',           // auto | light | dark
  colorTemperature: 'neutral',
  themeIntensity: 0.70,
  brightnessOffset: 0.00,
  transitionMs: 600,
  reducedMotion: false,
  weatherEnabled: true,
  timeEnabled: true,
  exclusions: ['mail.google.com', 'figma.com'],
};

async function readState() {
  const result = await chrome.storage.local.get(STORAGE_KEY);
  const stored = result[STORAGE_KEY] || {};
  return {
    config: Object.assign({}, DEFAULT_CONFIG, stored.config || {}),
    weather: stored.weather || null,
    theme: stored.theme || null,
    lastFetchedAt: stored.lastFetchedAt || 0,
    lastError: stored.lastError || null,
  };
}

async function writeState(next) {
  await chrome.storage.local.set({ [STORAGE_KEY]: next });
  updateBadge(next);
}

function updateBadge(state) {
  if (!state.config.enabled) {
    chrome.action.setBadgeText({ text: 'OFF' });
    chrome.action.setBadgeBackgroundColor({ color: '#64748B' });
    return;
  }
  const temp = state.weather && Number.isFinite(Number(state.weather.temperature_c))
    ? `${Math.round(Number(state.weather.temperature_c))}°`
    : 'ON';
  chrome.action.setBadgeText({ text: temp });
  const bg = (state.theme && state.theme.palette && state.theme.palette.primary) || '#1D4ED8';
  chrome.action.setBadgeBackgroundColor({ color: bg });
}

function computeThemeFromWeather(weather, config) {
  const core = self.WateCore;
  const hour = new Date().getHours();
  const timePeriod = core.classifyHourPeriod(hour);
  let effectiveCondition = (weather && weather.weather_condition) || 'partly_cloudy';
  let isDark = false;

  if (config.timeEnabled && timePeriod === 'night') {
    isDark = true;
    effectiveCondition = ['rainy', 'thunderstorm', 'snow', 'fog'].includes(effectiveCondition)
      ? effectiveCondition
      : 'night';
  }
  if (!config.weatherEnabled) {
    effectiveCondition = 'partly_cloudy';
  }
  if (config.darkMode === 'dark') isDark = true;
  if (config.darkMode === 'light') isDark = false;
  if (effectiveCondition === 'night' && config.darkMode !== 'light') isDark = true;

  return core.generateTheme({
    effective_condition: effectiveCondition,
    time_period: timePeriod,
    temperature_c: weather ? weather.temperature_c : 20,
    is_dark: isDark,
    adaptation_mode: config.adaptationMode,
    color_temperature: config.colorTemperature,
    theme_intensity: config.themeIntensity,
    brightness_offset: config.brightnessOffset,
    decision_source: weather && weather.is_demo ? 'demo' : (config.weatherEnabled ? 'weather' : 'default'),
  });
}

async function refreshWeatherAndTheme({ force = false } = {}) {
  const state = await readState();
  const now = Date.now();
  const cacheFresh = state.weather && (now - state.lastFetchedAt < CACHE_TTL_MS);

  let weather = state.weather;
  let lastError = null;
  let lastFetchedAt = state.lastFetchedAt;

  if (state.config.demoMode) {
    const preset = self.WateCore.DEMO_PRESETS[state.config.demoCondition] || self.WateCore.DEMO_PRESETS.sunny;
    weather = Object.assign({}, preset, {
      source: 'demo',
      is_demo: true,
      is_fallback: false,
      is_cached: false,
    });
    lastFetchedAt = now;
  } else if (force || !cacheFresh) {
    try {
      const base = state.config.backendUrl.replace(/\/+$/, '');
      const query = new URLSearchParams({ city: state.config.city || 'London' });
      if (force) query.set('refresh', '1');
      const resp = await fetch(`${base}/api/weather/current?${query.toString()}`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      if (!resp.ok) throw new Error(`Backend HTTP ${resp.status}`);
      const data = await resp.json();
      if (data && data.weather) {
        weather = data.weather;
        lastFetchedAt = now;
      } else {
        throw new Error('Malformed backend weather response.');
      }
    } catch (err) {
      lastError = `Backend unreachable (${err.message}). Using local cached/fallback theme.`;
      if (!weather) {
        weather = {
          city: state.config.city || 'Offline Fallback',
          temperature_c: 20,
          weather_condition: 'partly_cloudy',
          description: 'offline fallback',
          source: 'fallback',
          is_fallback: true,
          is_demo: false,
        };
      }
    }
  }

  const theme = computeThemeFromWeather(weather, state.config);
  const next = {
    config: state.config,
    weather,
    theme,
    lastFetchedAt,
    lastError,
  };
  await writeState(next);
  await broadcastToTabs(next);
  return next;
}

async function broadcastToTabs(state) {
  try {
    const tabs = await chrome.tabs.query({ url: ['http://*/*', 'https://*/*'] });
    for (const tab of tabs) {
      if (!tab.id) continue;
      chrome.tabs.sendMessage(tab.id, {
        type: 'WATE_APPLY_STATE',
        state,
      }).catch(() => {
        // Tab may not have content script injected yet (e.g. discarded/system tab)
      });
    }
  } catch {
    // Ignore tab query errors
  }
}

function normalizeHost(raw) {
  if (!raw) return '';
  let value = String(raw).trim().toLowerCase();
  if (value.startsWith('http://') || value.startsWith('https://')) {
    try { value = new URL(value).hostname; } catch { /* noop */ }
  }
  return value.split('/')[0].split(':')[0].replace(/^www\./, '');
}

chrome.runtime.onInstalled.addListener(async () => {
  const existing = await readState();
  await writeState(existing);
  await refreshWeatherAndTheme({ force: false });
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: 15 });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    refreshWeatherAndTheme({ force: false });
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      switch (message && message.type) {
        case 'WATE_GET_STATE': {
          const state = await readState();
          if (!state.theme) {
            const refreshed = await refreshWeatherAndTheme({ force: false });
            sendResponse({ ok: true, state: refreshed });
          } else {
            sendResponse({ ok: true, state });
          }
          break;
        }
        case 'WATE_SET_CONFIG': {
          const state = await readState();
          const merged = Object.assign({}, state.config, message.config || {});
          const next = Object.assign({}, state, { config: merged });
          next.theme = computeThemeFromWeather(next.weather, merged);
          await writeState(next);
          if (message.refreshWeather) {
            const refreshed = await refreshWeatherAndTheme({ force: true });
            sendResponse({ ok: true, state: refreshed });
          } else {
            await broadcastToTabs(next);
            sendResponse({ ok: true, state: next });
          }
          break;
        }
        case 'WATE_REFRESH_THEME': {
          const refreshed = await refreshWeatherAndTheme({ force: Boolean(message.force) });
          sendResponse({ ok: true, state: refreshed });
          break;
        }
        case 'WATE_TOGGLE_SITE_EXCLUSION': {
          const host = normalizeHost(message.hostname);
          const state = await readState();
          const list = Array.isArray(state.config.exclusions) ? [...state.config.exclusions] : [];
          const idx = list.findIndex((d) => normalizeHost(d) === host);
          let excluded = false;
          if (idx >= 0) {
            list.splice(idx, 1);
            excluded = false;
          } else if (host) {
            list.push(host);
            excluded = true;
          }
          const next = Object.assign({}, state, {
            config: Object.assign({}, state.config, { exclusions: list }),
          });
          await writeState(next);
          await broadcastToTabs(next);
          sendResponse({ ok: true, excluded, state: next });
          break;
        }
        case 'WATE_SYNC_FROM_DASHBOARD': {
          const state = await readState();
          const payload = message.payload || {};
          const nextConfig = Object.assign({}, state.config);
          if (payload.preferences) {
            if (payload.preferences.adaptation_mode) nextConfig.adaptationMode = payload.preferences.adaptation_mode;
            if (payload.preferences.dark_mode) nextConfig.darkMode = payload.preferences.dark_mode;
            if (payload.preferences.color_temperature) nextConfig.colorTemperature = payload.preferences.color_temperature;
            if (payload.preferences.theme_intensity !== undefined) nextConfig.themeIntensity = payload.preferences.theme_intensity;
            if (payload.preferences.brightness_offset !== undefined) nextConfig.brightnessOffset = payload.preferences.brightness_offset;
            if (payload.preferences.transition_ms !== undefined) nextConfig.transitionMs = payload.preferences.transition_ms;
            if (payload.preferences.reduced_motion !== undefined) nextConfig.reducedMotion = payload.preferences.reduced_motion;
          }
          if (Array.isArray(payload.exclusions)) {
            nextConfig.exclusions = payload.exclusions
              .map((e) => (typeof e === 'string' ? e : e.domain))
              .filter(Boolean);
          }
          const next = {
            config: nextConfig,
            weather: payload.weather || state.weather,
            theme: payload.theme || state.theme,
            lastFetchedAt: Date.now(),
            lastError: null,
          };
          await writeState(next);
          await broadcastToTabs(next);
          sendResponse({ ok: true, state: next });
          break;
        }
        case 'WATE_RESET_DEFAULTS': {
          const next = {
            config: Object.assign({}, DEFAULT_CONFIG),
            weather: null,
            theme: null,
            lastFetchedAt: 0,
            lastError: null,
          };
          await writeState(next);
          const refreshed = await refreshWeatherAndTheme({ force: true });
          sendResponse({ ok: true, state: refreshed });
          break;
        }
        default:
          sendResponse({ ok: false, error: 'Unknown message type.' });
      }
    } catch (err) {
      sendResponse({ ok: false, error: String(err.message || err) });
    }
  })();
  return true; // keep channel open for async response
});
