'use strict';

let activeTab = null;
let currentHostname = '';

function setNotice(msg) {
  document.getElementById('popupNotice').textContent = msg;
}

function render(state) {
  const { config, weather, theme, lastError } = state;
  document.getElementById('enabledToggle').checked = Boolean(config.enabled);
  document.getElementById('modeSelect').value = config.adaptationMode || 'enhanced';
  document.getElementById('darkSelect').value = config.darkMode || 'auto';

  const statusSub = document.getElementById('statusSub');
  statusSub.textContent = config.enabled
    ? (weather && weather.is_demo ? 'Active · Demo Mode' : 'Active · Live Sync')
    : 'Paused (Original sites)';

  document.getElementById('popupTemp').textContent = weather ? `${Number(weather.temperature_c).toFixed(1)}°C` : '--°C';
  document.getElementById('popupCity').textContent = weather ? weather.city : 'Unavailable';
  document.getElementById('popupCondition').textContent = weather ? weather.weather_condition.replace(/_/g, ' ') : '--';
  document.getElementById('popupThemeName').textContent = theme ? theme.name : '—';
  document.getElementById('popupWcag').textContent = theme && theme.wcag_report && theme.wcag_report.passed
    ? `WCAG AA (${theme.wcag_report.min_normal_text_ratio}:1)`
    : 'Check';

  const dot = document.getElementById('brandDot');
  if (theme && theme.palette && theme.palette.primary) {
    dot.style.background = theme.palette.primary;
    document.getElementById('popupTemp').style.color = theme.palette.primary;
  }

  const swatches = document.getElementById('popupSwatches');
  swatches.innerHTML = '';
  if (theme && theme.palette) {
    ['primary', 'secondary', 'accent', 'bg', 'surface', 'card_bg'].forEach((k) => {
      if (!theme.palette[k]) return;
      const el = document.createElement('span');
      el.style.background = theme.palette[k];
      el.title = `${k}: ${theme.palette[k]}`;
      swatches.appendChild(el);
    });
  }

  const exclBtn = document.getElementById('excludeSiteBtn');
  if (currentHostname) {
    const excluded = (config.exclusions || []).some((d) => {
      const clean = String(d).toLowerCase().replace(/^www\./, '');
      return currentHostname === clean || currentHostname.endsWith('.' + clean);
    });
    exclBtn.textContent = excluded ? 'Include Site' : 'Exclude Site';
    exclBtn.disabled = false;
  } else {
    exclBtn.textContent = 'Exclude Site';
    exclBtn.disabled = true;
  }

  if (lastError) setNotice(lastError);
}

async function loadPopup() {
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    activeTab = tabs[0] || null;
    if (activeTab && activeTab.url && /^https?:\/\//.test(activeTab.url)) {
      currentHostname = new URL(activeTab.url).hostname.toLowerCase().replace(/^www\./, '');
    }
  } catch {
    currentHostname = '';
  }

  chrome.runtime.sendMessage({ type: 'WATE_GET_STATE' }, (resp) => {
    if (resp && resp.ok && resp.state) render(resp.state);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  loadPopup();

  document.getElementById('enabledToggle').addEventListener('change', (e) => {
    chrome.runtime.sendMessage({ type: 'WATE_SET_CONFIG', config: { enabled: e.target.checked } }, (resp) => {
      if (resp && resp.ok) {
        render(resp.state);
        setNotice(e.target.checked ? 'Adaptation enabled.' : 'Original websites restored.');
      }
    });
  });

  document.getElementById('modeSelect').addEventListener('change', (e) => {
    chrome.runtime.sendMessage({ type: 'WATE_SET_CONFIG', config: { adaptationMode: e.target.value } }, (resp) => {
      if (resp && resp.ok) {
        render(resp.state);
        setNotice(`Mode switched to ${e.target.value}.`);
      }
    });
  });

  document.getElementById('darkSelect').addEventListener('change', (e) => {
    chrome.runtime.sendMessage({ type: 'WATE_SET_CONFIG', config: { darkMode: e.target.value } }, (resp) => {
      if (resp && resp.ok) render(resp.state);
    });
  });

  document.getElementById('refreshBtn').addEventListener('click', () => {
    setNotice('Refreshing…');
    chrome.runtime.sendMessage({ type: 'WATE_REFRESH_THEME', force: true }, (resp) => {
      if (resp && resp.ok) {
        render(resp.state);
        setNotice('Theme refreshed.');
      }
    });
  });

  document.getElementById('excludeSiteBtn').addEventListener('click', () => {
    if (!currentHostname) return;
    chrome.runtime.sendMessage({ type: 'WATE_TOGGLE_SITE_EXCLUSION', hostname: currentHostname }, (resp) => {
      if (resp && resp.ok) {
        render(resp.state);
        setNotice(resp.excluded ? `${currentHostname} excluded.` : `${currentHostname} re-enabled.`);
      }
    });
  });

  document.getElementById('restoreTabBtn').addEventListener('click', () => {
    if (activeTab && activeTab.id) {
      chrome.tabs.sendMessage(activeTab.id, { type: 'WATE_RESTORE_ORIGINAL' }).catch(() => {});
      setNotice('Original appearance restored on this tab.');
    }
  });

  document.getElementById('optionsBtn').addEventListener('click', () => {
    chrome.runtime.openOptionsPage();
  });
});
