/**
 * Main Dashboard Application Controller.
 */
(function (root) {
  'use strict';

  const DEFAULT_PREFS = {
    adaptation_mode: 'enhanced',
    control_mode: 'auto',
    weather_enabled: true,
    time_enabled: true,
    auto_switch: true,
    dark_mode: 'auto',
    color_temperature: 'neutral',
    theme_intensity: 0.70,
    brightness_offset: 0.00,
    transition_ms: 600,
    reduced_motion: false,
    manual_theme_key: 'sunny',
    preferred_city: null,
  };

  const DEFAULT_SCHEDULES = [
    { period_key: 'sunrise',   label: 'Sunrise',   start_hour: 6,  end_hour: 9,  enabled: true, force_dark: false, color_temperature: 'warm' },
    { period_key: 'morning',   label: 'Morning',   start_hour: 9,  end_hour: 12, enabled: true, force_dark: false, color_temperature: 'neutral' },
    { period_key: 'daylight',  label: 'Daylight',  start_hour: 12, end_hour: 15, enabled: true, force_dark: false, color_temperature: 'neutral' },
    { period_key: 'afternoon', label: 'Afternoon', start_hour: 15, end_hour: 18, enabled: true, force_dark: false, color_temperature: 'warm' },
    { period_key: 'sunset',    label: 'Sunset',    start_hour: 18, end_hour: 20, enabled: true, force_dark: false, color_temperature: 'warm' },
    { period_key: 'night',     label: 'Night',     start_hour: 20, end_hour: 6,  enabled: true, force_dark: true,  color_temperature: 'cool' },
  ];

  const state = {
    user: null,
    demoMode: true,
    demoCondition: 'sunny',
    demoHour: 10,
    weather: null,
    theme: null,
    prefs: Object.assign({}, DEFAULT_PREFS),
    schedules: DEFAULT_SCHEDULES.map((s) => Object.assign({}, s)),
    exclusions: [],
    localHistory: [],
    extensionDetected: false,
  };

  const toastRegion = document.getElementById('toastRegion');
  function toast(message) {
    const el = document.createElement('div');
    el.className = 'wate-toast';
    el.textContent = message;
    toastRegion.appendChild(el);
    setTimeout(() => el.remove(), 3400);
  }

  function formatTimeFromHour(h) {
    return `${String(h).padStart(2, '0')}:00`;
  }

  function resolveCurrentContextAndTheme() {
    const core = root.WateCore;
    let weather = state.weather;
    if (state.demoMode || !weather) {
      const preset = core.DEMO_PRESETS[state.demoCondition] || core.DEMO_PRESETS.sunny;
      weather = Object.assign({}, preset, {
        source: 'demo',
        is_demo: true,
        is_cached: false,
        is_fallback: false,
        fetched_at: Math.floor(Date.now() / 1000),
      });
      state.weather = weather;
    }

    const hour = state.demoMode ? state.demoHour : new Date().getHours();
    const timePeriod = core.classifyHourPeriod(hour);
    const activeSched = state.schedules.find((s) => s.period_key === timePeriod);

    let effectiveCondition = weather.weather_condition || 'partly_cloudy';
    let isDark = false;
    let decisionSource = 'weather';
    let explanation = `Weather condition '${effectiveCondition}' at ${Number(weather.temperature_c).toFixed(1)}°C.`;

    if (state.prefs.control_mode === 'manual' && state.prefs.manual_theme_key) {
      effectiveCondition = state.prefs.manual_theme_key;
      decisionSource = 'manual_override';
      explanation = `Manual override selected '${effectiveCondition}'.`;
    } else if (state.prefs.time_enabled && timePeriod === 'night') {
      isDark = true;
      effectiveCondition = ['rainy', 'thunderstorm', 'snow', 'fog'].includes(weather.weather_condition)
        ? weather.weather_condition
        : 'night';
      decisionSource = 'nighttime';
      explanation = `Automatic nighttime mode applied (${formatTimeFromHour(hour)}).`;
    } else if (!state.prefs.weather_enabled) {
      effectiveCondition = 'partly_cloudy';
      decisionSource = 'default';
      explanation = 'Weather adaptation paused; showing balanced default theme.';
    }

    if (state.prefs.dark_mode === 'dark') {
      isDark = true;
      explanation += ' User dark mode enforced.';
    } else if (state.prefs.dark_mode === 'light') {
      isDark = false;
      explanation += ' User light mode enforced.';
    } else if (state.prefs.time_enabled && activeSched && activeSched.force_dark) {
      isDark = true;
    }
    if (effectiveCondition === 'night' && state.prefs.dark_mode !== 'light') isDark = true;

    const theme = core.generateTheme({
      effective_condition: effectiveCondition,
      time_period: timePeriod,
      temperature_c: weather.temperature_c,
      is_dark: isDark,
      adaptation_mode: state.prefs.adaptation_mode,
      color_temperature: state.prefs.color_temperature,
      theme_intensity: state.prefs.theme_intensity,
      brightness_offset: state.prefs.brightness_offset,
      decision_source: decisionSource,
      explanation,
    });
    state.theme = theme;

    renderAll(weather, theme, hour, timePeriod);
    recordLocalHistory(theme, weather);
    broadcastThemeToExtension(theme, weather);
  }

  function renderAll(weather, theme, hour, timePeriod) {
    // Apply theme live
    root.WatePreview.applyCssVariables(theme, state.prefs.transition_ms, state.prefs.reduced_motion);
    root.WatePreview.updatePreviewSandbox(theme);
    root.WatePreview.renderSwatches(document.getElementById('paletteSwatches'), theme, toast);
    root.WatePreview.renderWcagReport(document.getElementById('wcagReportContainer'), theme.wcag_report);

    // Weather overview
    document.getElementById('weatherLocationLine').textContent =
      `${weather.city}${weather.country ? `, ${weather.country}` : ''}`;
    document.getElementById('weatherTemp').textContent = `${Number(weather.temperature_c).toFixed(1)}°C`;
    document.getElementById('weatherDesc').textContent = weather.description || weather.weather_condition;
    document.getElementById('weatherCondPill').textContent = weather.weather_condition.replace(/_/g, ' ');
    document.getElementById('localTimeDisplay').textContent = `Local: ${formatTimeFromHour(hour)} · ${timePeriod}`;
    document.getElementById('metricHumidity').textContent = `${weather.humidity ?? '--'}%`;
    document.getElementById('metricClouds').textContent = `${weather.cloud_coverage ?? '--'}%`;
    document.getElementById('metricWind').textContent = `${weather.wind_speed_ms ?? '--'} m/s`;
    document.getElementById('metricHue').textContent = `${theme.base_hue_deg}°`;

    const srcPill = document.getElementById('weatherSourcePill');
    if (weather.is_demo) srcPill.textContent = 'Demo Data (Simulated)';
    else if (weather.is_fallback) srcPill.textContent = 'Fallback (Offline)';
    else if (weather.is_cached) srcPill.textContent = 'OpenWeather · Cached';
    else srcPill.textContent = 'OpenWeather · Live';

    document.getElementById('lastUpdatedPill').textContent =
      `Updated ${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;

    // Theme summary
    document.getElementById('activeThemeName').textContent = theme.name;
    document.getElementById('activeModeReadout').textContent = theme.adaptation_mode;
    document.getElementById('activeSourceReadout').textContent = theme.decision_source;
    document.getElementById('wcagMinRatio').textContent = `${theme.wcag_report.min_normal_text_ratio}:1`;
    document.getElementById('wcagFixedCount').textContent = String(theme.wcag_report.auto_adjustments_count);
    document.getElementById('decisionExplanation').textContent = theme.explanation;

    const badge = document.getElementById('wcagBadge');
    badge.className = `wate-pill ${theme.wcag_report.passed ? 'wate-pill--ok' : 'wate-pill--warn'}`;
    badge.textContent = theme.wcag_report.passed ? 'WCAG AA · Pass' : 'WCAG Check Warning';

    // Demo bar state
    document.getElementById('demoToggleBtn').textContent = `Demo Mode: ${state.demoMode ? 'ON' : 'OFF'}`;
    document.getElementById('demoBar').style.display = state.demoMode ? 'flex' : 'none';
    document.getElementById('demoHourReadout').textContent = `${formatTimeFromHour(state.demoHour)} · ${root.WateCore.classifyHourPeriod(state.demoHour)}`;
  }

  function recordLocalHistory(theme, weather) {
    const first = state.localHistory[0];
    if (first && first.theme_name === theme.name && first.adaptation_mode === theme.adaptation_mode) return;
    state.localHistory.unshift({
      theme_name: theme.name,
      weather_condition: weather.weather_condition,
      time_period: theme.time_period,
      adaptation_mode: theme.adaptation_mode,
      palette: theme.palette,
      wcag_passed: theme.wcag_report.passed,
      min_contrast_ratio: theme.wcag_report.min_normal_text_ratio,
      decision_source: theme.decision_source,
    });
    if (state.localHistory.length > 15) state.localHistory.pop();
    if (!state.user) renderHistoryTable(state.localHistory);
  }

  function renderHistoryTable(items) {
    const tbody = document.getElementById('historyTableBody');
    if (!items || !items.length) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--wate-text-muted);">No theme changes recorded yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = items.map((item) => {
      const p = item.palette || {};
      const dots = [p.primary, p.secondary, p.accent, p.bg].filter(Boolean)
        .map((c) => `<span style="background:${c}"></span>`).join('');
      return `
        <tr>
          <td><strong>${item.theme_name}</strong></td>
          <td>${item.weather_condition}</td>
          <td>${item.time_period}</td>
          <td style="text-transform:capitalize;">${item.adaptation_mode}</td>
          <td><span class="wate-mini-swatches">${dots}</span></td>
          <td class="${item.wcag_passed ? 'wate-pass' : 'wate-fail'}">${item.wcag_passed ? 'AA' : 'Check'} (${item.min_contrast_ratio}:1)</td>
          <td>${item.decision_source}</td>
        </tr>
      `;
    }).join('');
  }

  function renderDemoChips() {
    const container = document.getElementById('demoChips');
    container.innerHTML = '';
    for (const [key, preset] of Object.entries(root.WateCore.DEMO_PRESETS)) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `wate-chip ${state.demoCondition === key ? 'active' : ''}`;
      btn.textContent = `${key.replace(/_/g, ' ')} (${preset.temperature_c}°C)`;
      btn.addEventListener('click', () => {
        state.demoCondition = key;
        state.demoMode = true;
        renderDemoChips();
        resolveCurrentContextAndTheme();
      });
      container.appendChild(btn);
    }
  }

  function syncControlsFromPrefs() {
    document.querySelectorAll('#modeSegmented button').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.mode === state.prefs.adaptation_mode);
    });
    document.getElementById('controlModeSelect').value = state.prefs.control_mode;
    document.getElementById('manualThemeSelect').value = state.prefs.manual_theme_key || 'sunny';
    document.getElementById('darkModeSelect').value = state.prefs.dark_mode;
    document.getElementById('colorTempSelect').value = state.prefs.color_temperature;
    const pct = Math.round(state.prefs.theme_intensity * 100);
    document.getElementById('intensitySlider').value = pct;
    document.getElementById('intensityValue').textContent = `${pct}%`;
    const bpct = Math.round(state.prefs.brightness_offset * 100);
    document.getElementById('brightnessSlider').value = bpct;
    document.getElementById('brightnessValue').textContent = `${bpct > 0 ? '+' : ''}${bpct}%`;
    document.getElementById('transitionSlider').value = state.prefs.transition_ms;
    document.getElementById('transitionValue').textContent = `${state.prefs.transition_ms}ms`;
    document.getElementById('weatherEnabledToggle').checked = Boolean(state.prefs.weather_enabled);
    document.getElementById('timeEnabledToggle').checked = Boolean(state.prefs.time_enabled);
    document.getElementById('reducedMotionToggle').checked = Boolean(state.prefs.reduced_motion);
  }

  function renderSchedules() {
    const tbody = document.getElementById('schedulesTableBody');
    tbody.innerHTML = state.schedules.map((s, idx) => `
      <tr data-idx="${idx}">
        <td><strong>${s.label}</strong></td>
        <td><input type="number" class="wate-input" style="width:72px;" min="0" max="23" data-field="start_hour" value="${s.start_hour}" /></td>
        <td><input type="number" class="wate-input" style="width:72px;" min="0" max="24" data-field="end_hour" value="${s.end_hour}" /></td>
        <td>
          <select class="wate-select" style="width:105px;" data-field="color_temperature">
            <option value="warm" ${s.color_temperature === 'warm' ? 'selected' : ''}>Warm</option>
            <option value="neutral" ${s.color_temperature === 'neutral' ? 'selected' : ''}>Neutral</option>
            <option value="cool" ${s.color_temperature === 'cool' ? 'selected' : ''}>Cool</option>
          </select>
        </td>
        <td><input type="checkbox" data-field="force_dark" ${s.force_dark ? 'checked' : ''} /></td>
        <td><input type="checkbox" data-field="enabled" ${s.enabled ? 'checked' : ''} /></td>
      </tr>
    `).join('');
  }

  function renderExclusions() {
    const box = document.getElementById('exclusionsList');
    if (!state.exclusions.length) {
      box.className = 'wate-empty';
      box.innerHTML = 'No excluded websites yet.';
      return;
    }
    box.className = '';
    box.innerHTML = `
      <div class="wate-table-wrap">
        <table class="wate-table">
          <thead><tr><th>Domain</th><th>Reason</th><th>Action</th></tr></thead>
          <tbody>
            ${state.exclusions.map((ex, i) => `
              <tr>
                <td><code>${ex.domain}</code></td>
                <td>${ex.reason || '—'}</td>
                <td><button type="button" class="wate-btn wate-btn--ghost wate-btn--sm" data-del-excl="${ex.id ?? i}">Remove</button></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    `;
    box.querySelectorAll('[data-del-excl]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const id = btn.dataset.delExcl;
        if (state.user && id) {
          try {
            await root.WateApi.deleteExclusion(id);
            state.exclusions = state.exclusions.filter((x) => String(x.id) !== String(id));
            toast('Exclusion removed.');
          } catch (err) {
            toast(err.message);
          }
        } else {
          state.exclusions.splice(Number(id), 1);
        }
        renderExclusions();
        broadcastThemeToExtension(state.theme, state.weather);
      });
    });
  }

  function renderSavedThemes(items) {
    const box = document.getElementById('savedThemesList');
    if (!state.user) {
      box.className = 'wate-empty';
      box.textContent = 'Sign in to save and manage reusable theme presets.';
      return;
    }
    if (!items.length) {
      box.className = 'wate-empty';
      box.textContent = 'No saved theme configurations yet. Click "Save Theme Preset" above.';
      return;
    }
    box.className = '';
    box.innerHTML = items.map((t) => {
      const p = t.palette || {};
      const dots = [p.primary, p.secondary, p.accent, p.bg].filter(Boolean)
        .map((c) => `<span style="background:${c}"></span>`).join('');
      return `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:0.55rem;border:1px solid var(--wate-border);border-radius:var(--wate-radius-sm);margin-bottom:0.5rem;">
          <div>
            <strong style="font-size:0.84rem;">${t.name}</strong>
            <div style="font-size:0.74rem;color:var(--wate-text-muted);">${t.weather_condition} · ${t.time_period} · ${t.adaptation_mode}</div>
          </div>
          <div style="display:flex;gap:0.45rem;align-items:center;">
            <span class="wate-mini-swatches">${dots}</span>
            <button type="button" class="wate-btn wate-btn--ghost wate-btn--sm" data-del-theme="${t.id}">Delete</button>
          </div>
        </div>
      `;
    }).join('');
    box.querySelectorAll('[data-del-theme]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        try {
          await root.WateApi.deleteTheme(btn.dataset.delTheme);
          toast('Theme deleted.');
          loadUserData();
        } catch (err) {
          toast(err.message);
        }
      });
    });
  }

  function renderSavedLocations(items) {
    const box = document.getElementById('savedLocationsList');
    if (!state.user) {
      box.className = 'wate-empty';
      box.textContent = 'Sign in to persist favorite cities.';
      return;
    }
    if (!items.length) {
      box.className = 'wate-empty';
      box.textContent = 'No saved locations yet.';
      return;
    }
    box.className = '';
    box.innerHTML = items.map((l) => `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:0.55rem;border:1px solid var(--wate-border);border-radius:var(--wate-radius-sm);margin-bottom:0.5rem;">
        <div>
          <strong style="font-size:0.84rem;">${l.city_name}</strong>
          <div style="font-size:0.74rem;color:var(--wate-text-muted);">${l.latitude}, ${l.longitude}</div>
        </div>
        <div style="display:flex;gap:0.35rem;">
          <button type="button" class="wate-btn wate-btn--secondary wate-btn--sm" data-use-loc="${l.city_name}">Load</button>
          <button type="button" class="wate-btn wate-btn--ghost wate-btn--sm" data-del-loc="${l.id}">✕</button>
        </div>
      </div>
    `).join('');
    box.querySelectorAll('[data-use-loc]').forEach((btn) => {
      btn.addEventListener('click', () => fetchLiveWeather({ city: btn.dataset.useLoc }));
    });
    box.querySelectorAll('[data-del-loc]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        try {
          await root.WateApi.deleteLocation(btn.dataset.delLoc);
          loadUserData();
        } catch (err) {
          toast(err.message);
        }
      });
    });
  }

  // Extension bridge via window.postMessage (content script listens on dashboard origin)
  function broadcastThemeToExtension(theme, weather) {
    if (!theme) return;
    window.postMessage(
      {
        source: 'WATE_DASHBOARD',
        type: 'WATE_SYNC_THEME',
        payload: {
          theme,
          weather,
          preferences: state.prefs,
          exclusions: state.exclusions,
        },
      },
      window.location.origin
    );
  }

  window.addEventListener('message', (event) => {
    if (event.origin !== window.location.origin) return;
    if (event.data && event.data.source === 'WATE_EXTENSION' && event.data.type === 'WATE_EXTENSION_PONG') {
      state.extensionDetected = true;
      const pill = document.getElementById('extStatusPill');
      pill.className = 'wate-pill wate-pill--ok';
      pill.textContent = 'Extension: Connected';
    }
  });

  async function checkApiHealth() {
    const pill = document.getElementById('apiStatusPill');
    try {
      const h = await root.WateApi.health();
      pill.className = 'wate-pill wate-pill--ok';
      pill.textContent = `API: ${h.database.engine.toUpperCase()} Ready`;
    } catch {
      pill.className = 'wate-pill wate-pill--warn';
      pill.textContent = 'API: Offline (Local Core)';
    }
  }

  async function fetchLiveWeather(params) {
    try {
      const res = await root.WateApi.getWeather(params);
      state.demoMode = false;
      state.weather = res.weather;
      if (res.weather.is_fallback) {
        toast(`Live API unavailable: ${res.weather.fallback_reason || 'using fallback'}`);
      } else {
        toast(`Loaded weather for ${res.weather.city}.`);
      }
      resolveCurrentContextAndTheme();
    } catch (err) {
      toast(`Weather fetch failed: ${err.message}`);
    }
  }

  async function loadUserData() {
    if (!state.user) {
      renderSavedThemes([]);
      renderSavedLocations([]);
      renderHistoryTable(state.localHistory);
      return;
    }
    try {
      const [prefRes, schedRes, themeRes, locRes, histRes] = await Promise.all([
        root.WateApi.getPreferences(),
        root.WateApi.getSchedules(),
        root.WateApi.getThemes(),
        root.WateApi.getLocations(),
        root.WateApi.getHistory(25),
      ]);
      state.prefs = Object.assign({}, DEFAULT_PREFS, prefRes.preferences);
      state.exclusions = prefRes.exclusions || [];
      state.schedules = schedRes.schedules || DEFAULT_SCHEDULES;
      syncControlsFromPrefs();
      renderSchedules();
      renderExclusions();
      renderSavedThemes(themeRes.themes || []);
      renderSavedLocations(locRes.locations || []);
      renderHistoryTable(histRes.history || []);
      resolveCurrentContextAndTheme();
    } catch (err) {
      toast(`Could not load user data: ${err.message}`);
    }
  }

  function wireEvents(auth) {
    // Tabs
    document.querySelectorAll('.wate-tabs .wate-tab[data-tab]').forEach((tab) => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.wate-tabs .wate-tab[data-tab]').forEach((t) => t.classList.remove('active'));
        document.querySelectorAll('.wate-tab-panel').forEach((p) => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
      });
    });

    // Demo toggle & hour slider
    document.getElementById('demoToggleBtn').addEventListener('click', () => {
      state.demoMode = !state.demoMode;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('useLiveWeatherBtn').addEventListener('click', () => {
      const city = document.getElementById('cityInput').value.trim() || state.prefs.preferred_city || 'London';
      fetchLiveWeather({ city });
    });
    document.getElementById('demoHourSlider').addEventListener('input', (e) => {
      state.demoHour = Number(e.target.value);
      resolveCurrentContextAndTheme();
    });

    // City search
    document.getElementById('citySearchForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const city = document.getElementById('cityInput').value.trim();
      if (!city) return;
      fetchLiveWeather({ city });
    });

    // Explicit geolocation permission UX
    document.getElementById('geoBtn').addEventListener('click', () => {
      const hint = document.getElementById('geoHint');
      if (!navigator.geolocation) {
        hint.textContent = 'Geolocation is not supported by this browser. Use city search or Demo Mode.';
        return;
      }
      hint.textContent = 'Requesting browser location permission…';
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          hint.textContent = `Using coordinates (${pos.coords.latitude.toFixed(2)}, ${pos.coords.longitude.toFixed(2)}).`;
          fetchLiveWeather({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        },
        (err) => {
          hint.textContent = err.code === 1
            ? 'Location permission denied. No problem — search any city above or use Demo Mode.'
            : 'Could not determine location. Try searching by city name.';
        },
        { timeout: 8000 }
      );
    });

    // Adaptation mode segmented buttons
    document.querySelectorAll('#modeSegmented button').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.prefs.adaptation_mode = btn.dataset.mode;
        syncControlsFromPrefs();
        resolveCurrentContextAndTheme();
      });
    });

    // Controls
    document.getElementById('controlModeSelect').addEventListener('change', (e) => {
      state.prefs.control_mode = e.target.value;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('manualThemeSelect').addEventListener('change', (e) => {
      state.prefs.manual_theme_key = e.target.value;
      state.prefs.control_mode = 'manual';
      syncControlsFromPrefs();
      resolveCurrentContextAndTheme();
    });
    document.getElementById('darkModeSelect').addEventListener('change', (e) => {
      state.prefs.dark_mode = e.target.value;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('colorTempSelect').addEventListener('change', (e) => {
      state.prefs.color_temperature = e.target.value;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('intensitySlider').addEventListener('input', (e) => {
      state.prefs.theme_intensity = Number(e.target.value) / 100;
      document.getElementById('intensityValue').textContent = `${e.target.value}%`;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('brightnessSlider').addEventListener('input', (e) => {
      const val = Number(e.target.value);
      state.prefs.brightness_offset = val / 100;
      document.getElementById('brightnessValue').textContent = `${val > 0 ? '+' : ''}${val}%`;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('transitionSlider').addEventListener('input', (e) => {
      state.prefs.transition_ms = Number(e.target.value);
      document.getElementById('transitionValue').textContent = `${e.target.value}ms`;
      root.WatePreview.applyCssVariables(state.theme, state.prefs.transition_ms, state.prefs.reduced_motion);
    });
    document.getElementById('weatherEnabledToggle').addEventListener('change', (e) => {
      state.prefs.weather_enabled = e.target.checked;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('timeEnabledToggle').addEventListener('change', (e) => {
      state.prefs.time_enabled = e.target.checked;
      resolveCurrentContextAndTheme();
    });
    document.getElementById('reducedMotionToggle').addEventListener('change', (e) => {
      state.prefs.reduced_motion = e.target.checked;
      root.WatePreview.applyCssVariables(state.theme, state.prefs.transition_ms, state.prefs.reduced_motion);
    });

    document.getElementById('restoreDefaultsBtn').addEventListener('click', () => {
      state.prefs = Object.assign({}, DEFAULT_PREFS);
      syncControlsFromPrefs();
      resolveCurrentContextAndTheme();
      toast('Default personalization settings restored.');
    });

    document.getElementById('savePreferencesBtn').addEventListener('click', async () => {
      if (!state.user) {
        auth.open('login');
        toast('Sign in to persist your preferences in MySQL.');
        return;
      }
      try {
        await root.WateApi.updatePreferences(state.prefs);
        toast('Preferences saved to database.');
      } catch (err) {
        toast(`Save failed: ${err.message}`);
      }
    });

    document.getElementById('saveThemePresetBtn').addEventListener('click', async () => {
      if (!state.user) {
        auth.open('login');
        toast('Sign in to save reusable theme presets.');
        return;
      }
      try {
        await root.WateApi.createTheme({
          name: state.theme.name,
          weather_condition: state.theme.condition,
          time_period: state.theme.time_period,
          temperature_c: state.theme.temperature_c,
          adaptation_mode: state.theme.adaptation_mode,
          color_temperature: state.theme.color_temperature,
          theme_intensity: state.theme.theme_intensity,
          brightness_offset: state.theme.brightness_offset,
          is_dark: state.theme.is_dark,
        });
        toast('Theme preset saved & logged to history.');
        loadUserData();
      } catch (err) {
        toast(err.message);
      }
    });

    document.getElementById('copyCssVarsBtn').addEventListener('click', () => {
      if (!state.theme) return;
      const css = `:root {\n${Object.entries(state.theme.css_variables).map(([k, v]) => `  ${k}: ${v};`).join('\n')}\n}`;
      if (navigator.clipboard) navigator.clipboard.writeText(css).catch(() => {});
      toast('Copied scoped --wate-* CSS variables.');
    });

    document.getElementById('pushToExtBtn').addEventListener('click', () => {
      broadcastThemeToExtension(state.theme, state.weather);
      toast(state.extensionDetected ? 'Theme synced to Chrome extension.' : 'Broadcast sent (load extension to connect).');
    });

    document.getElementById('toggleWcagTableBtn').addEventListener('click', () => {
      const box = document.getElementById('wcagReportContainer');
      box.style.display = box.style.display === 'none' ? 'block' : 'none';
    });

    document.getElementById('saveSchedulesBtn').addEventListener('click', async () => {
      const rows = Array.from(document.querySelectorAll('#schedulesTableBody tr'));
      state.schedules = rows.map((tr) => {
        const idx = Number(tr.dataset.idx);
        const base = state.schedules[idx];
        return {
          period_key: base.period_key,
          label: base.label,
          start_hour: Number(tr.querySelector('[data-field="start_hour"]').value),
          end_hour: Number(tr.querySelector('[data-field="end_hour"]').value),
          color_temperature: tr.querySelector('[data-field="color_temperature"]').value,
          force_dark: tr.querySelector('[data-field="force_dark"]').checked,
          enabled: tr.querySelector('[data-field="enabled"]').checked,
        };
      });
      if (!state.user) {
        toast('Schedules updated for this session. Sign in to save permanently.');
        resolveCurrentContextAndTheme();
        return;
      }
      try {
        await root.WateApi.updateSchedules(state.schedules);
        toast('Daily schedules saved.');
        resolveCurrentContextAndTheme();
      } catch (err) {
        toast(err.message);
      }
    });

    document.getElementById('addExclusionForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const domain = document.getElementById('exclDomainInput').value.trim();
      const reason = document.getElementById('exclReasonInput').value.trim();
      if (!domain) return;
      if (state.user) {
        try {
          const res = await root.WateApi.addExclusion({ domain, reason });
          state.exclusions.push(res.exclusion);
          toast(`Excluded ${res.exclusion.domain}.`);
        } catch (err) {
          toast(err.message);
          return;
        }
      } else {
        state.exclusions.push({ domain: domain.toLowerCase().replace(/^https?:\/\//, '').split('/')[0], reason });
        toast(`Excluded ${domain} (session).`);
      }
      e.target.reset();
      renderExclusions();
      broadcastThemeToExtension(state.theme, state.weather);
    });

    document.getElementById('addLocationForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!state.user) {
        auth.open('login');
        toast('Sign in to save locations.');
        return;
      }
      try {
        await root.WateApi.addLocation({
          city_name: document.getElementById('locCityInput').value.trim(),
          latitude: Number(document.getElementById('locLatInput').value),
          longitude: Number(document.getElementById('locLonInput').value),
        });
        e.target.reset();
        toast('Location saved.');
        loadUserData();
      } catch (err) {
        toast(err.message);
      }
    });
  }

  async function bootstrap() {
    renderDemoChips();
    syncControlsFromPrefs();
    renderSchedules();
    renderExclusions();
    resolveCurrentContextAndTheme();

    const auth = root.WateAuth.initAuth({
      toast,
      onAuthChange: (user) => {
        state.user = user;
        loadUserData();
      },
    });
    wireEvents(auth);
    checkApiHealth();

    // Ping extension if installed
    window.postMessage({ source: 'WATE_DASHBOARD', type: 'WATE_EXTENSION_PING' }, window.location.origin);

    // Restore active session if a valid token exists
    if (root.WateApi.getToken()) {
      try {
        const res = await root.WateApi.me();
        state.user = res.user;
        auth.renderHeaderUser(res.user);
        loadUserData();
      } catch {
        root.WateApi.setToken('');
      }
    }
  }

  document.addEventListener('DOMContentLoaded', bootstrap);
})(window);
