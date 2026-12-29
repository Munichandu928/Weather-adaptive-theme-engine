'use strict';

function setStatus(msg) {
  const el = document.getElementById('statusMsg');
  el.textContent = msg;
  setTimeout(() => { if (el.textContent === msg) el.textContent = ''; }, 3500);
}

function populate(config) {
  document.getElementById('backendUrl').value = config.backendUrl || 'http://127.0.0.1:5000';
  document.getElementById('city').value = config.city || 'Bengaluru';
  document.getElementById('adaptationMode').value = config.adaptationMode || 'enhanced';
  document.getElementById('darkMode').value = config.darkMode || 'auto';
  document.getElementById('colorTemperature').value = config.colorTemperature || 'neutral';
  document.getElementById('demoCondition').value = config.demoCondition || 'sunny';
  const iPct = Math.round((config.themeIntensity ?? 0.7) * 100);
  document.getElementById('themeIntensity').value = iPct;
  document.getElementById('intensityLbl').textContent = `${iPct}%`;
  const bPct = Math.round((config.brightnessOffset ?? 0) * 100);
  document.getElementById('brightnessOffset').value = bPct;
  document.getElementById('brightnessLbl').textContent = `${bPct > 0 ? '+' : ''}${bPct}%`;
  document.getElementById('transitionMs').value = config.transitionMs ?? 600;
  document.getElementById('transitionLbl').textContent = `${config.transitionMs ?? 600}ms`;
  document.getElementById('demoMode').checked = Boolean(config.demoMode);
  document.getElementById('weatherEnabled').checked = Boolean(config.weatherEnabled);
  document.getElementById('timeEnabled').checked = Boolean(config.timeEnabled);
  document.getElementById('reducedMotion').checked = Boolean(config.reducedMotion);
  document.getElementById('exclusionsText').value = (config.exclusions || []).join('\n');
}

document.addEventListener('DOMContentLoaded', () => {
  chrome.runtime.sendMessage({ type: 'WATE_GET_STATE' }, (resp) => {
    if (resp && resp.ok && resp.state) populate(resp.state.config);
  });

  document.getElementById('themeIntensity').addEventListener('input', (e) => {
    document.getElementById('intensityLbl').textContent = `${e.target.value}%`;
  });
  document.getElementById('brightnessOffset').addEventListener('input', (e) => {
    const v = Number(e.target.value);
    document.getElementById('brightnessLbl').textContent = `${v > 0 ? '+' : ''}${v}%`;
  });
  document.getElementById('transitionMs').addEventListener('input', (e) => {
    document.getElementById('transitionLbl').textContent = `${e.target.value}ms`;
  });

  document.getElementById('settingsForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const exclusions = document.getElementById('exclusionsText').value
      .split(/\r?\n/)
      .map((s) => s.trim().toLowerCase().replace(/^https?:\/\//, '').split('/')[0].replace(/^www\./, ''))
      .filter(Boolean);

    const config = {
      backendUrl: document.getElementById('backendUrl').value.trim(),
      city: document.getElementById('city').value.trim(),
      adaptationMode: document.getElementById('adaptationMode').value,
      darkMode: document.getElementById('darkMode').value,
      colorTemperature: document.getElementById('colorTemperature').value,
      demoCondition: document.getElementById('demoCondition').value,
      themeIntensity: Number(document.getElementById('themeIntensity').value) / 100,
      brightnessOffset: Number(document.getElementById('brightnessOffset').value) / 100,
      transitionMs: Number(document.getElementById('transitionMs').value),
      demoMode: document.getElementById('demoMode').checked,
      weatherEnabled: document.getElementById('weatherEnabled').checked,
      timeEnabled: document.getElementById('timeEnabled').checked,
      reducedMotion: document.getElementById('reducedMotion').checked,
      exclusions,
    };

    chrome.runtime.sendMessage({ type: 'WATE_SET_CONFIG', config, refreshWeather: true }, (resp) => {
      if (resp && resp.ok) {
        populate(resp.state.config);
        setStatus('Settings saved and synced to open tabs.');
      } else {
        setStatus('Could not save settings.');
      }
    });
  });

  document.getElementById('resetBtn').addEventListener('click', () => {
    chrome.runtime.sendMessage({ type: 'WATE_RESET_DEFAULTS' }, (resp) => {
      if (resp && resp.ok) {
        populate(resp.state.config);
        setStatus('Defaults restored.');
      }
    });
  });
});
