/**
 * Thin REST API client for the Weather-Adaptive Theme Engine backend.
 * Stores only the signed session token in localStorage — never API secrets.
 */
(function (root) {
  'use strict';

  const TOKEN_KEY = 'wate_auth_token';

  function getToken() {
    try { return localStorage.getItem(TOKEN_KEY) || ''; } catch { return ''; }
  }

  function setToken(token) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch { /* ignore storage errors */ }
  }

  async function request(path, options = {}) {
    const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;

    const resp = await fetch(path, Object.assign({}, options, { headers }));
    let data = null;
    try {
      data = await resp.json();
    } catch {
      data = { ok: false, error: `Unexpected server response (${resp.status}).` };
    }
    if (!resp.ok) {
      const err = new Error(data.error || `Request failed (${resp.status}).`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  root.WateApi = {
    getToken,
    setToken,
    health: () => request('/api/health'),
    register: (payload) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
    login: (payload) => request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
    logout: () => request('/api/auth/logout', { method: 'POST' }),
    me: () => request('/api/auth/me'),
    getWeather: (params) => request(`/api/weather/current?${new URLSearchParams(params).toString()}`),
    getLocations: () => request('/api/weather/locations'),
    addLocation: (payload) => request('/api/weather/locations', { method: 'POST', body: JSON.stringify(payload) }),
    deleteLocation: (id) => request(`/api/weather/locations/${id}`, { method: 'DELETE' }),
    getPreferences: () => request('/api/preferences'),
    updatePreferences: (payload) => request('/api/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
    getExclusions: () => request('/api/exclusions'),
    addExclusion: (payload) => request('/api/exclusions', { method: 'POST', body: JSON.stringify(payload) }),
    deleteExclusion: (id) => request(`/api/exclusions/${id}`, { method: 'DELETE' }),
    getThemes: () => request('/api/themes'),
    createTheme: (payload) => request('/api/themes', { method: 'POST', body: JSON.stringify(payload) }),
    deleteTheme: (id) => request(`/api/themes/${id}`, { method: 'DELETE' }),
    generateTheme: (payload) => request('/api/themes/generate', { method: 'POST', body: JSON.stringify(payload) }),
    getHistory: (limit = 20) => request(`/api/themes/history?limit=${limit}`),
    getSchedules: () => request('/api/schedules'),
    updateSchedules: (schedules) => request('/api/schedules', { method: 'PUT', body: JSON.stringify({ schedules }) }),
  };
})(window);
