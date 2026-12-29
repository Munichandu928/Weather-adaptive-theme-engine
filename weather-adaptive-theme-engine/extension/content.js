/**
 * Weather-Adaptive Theme Engine — Content Script (Reversible Scoped Adaptation)
 *
 * Known limitations (documented honestly):
 * - Cannot penetrate closed Shadow DOM roots or cross-origin iframes.
 * - Websites with strict inline styles or !important rules may resist partial adaptation.
 * - Uses a reversible <style id="wate-adaptive-style"> tag and --wate-* variables.
 */
(function () {
  'use strict';

  const STYLE_TAG_ID = 'wate-adaptive-style';
  const ATTR_ACTIVE = 'data-wate-active';
  const ATTR_MODE = 'data-wate-mode';

  let currentState = null;
  let observer = null;
  let rafScheduled = false;
  let isApplying = false;

  const PROTECTED_SELECTOR = 'img, video, picture, canvas, svg, pre, code, kbd, samp, [role="img"], .wate-ignore';

  function buildScopedCss(theme, config) {
    const mode = (config && config.adaptationMode) || (theme && theme.adaptation_mode) || 'enhanced';
    const ms = config && config.reducedMotion ? 0 : Math.max(0, Math.min(5000, Number((config && config.transitionMs) ?? 600)));
    const p = (theme && theme.palette) || {};
    const vars = Object.entries(p)
      .map(([k, v]) => `  --wate-${k.replace(/_/g, '-')}: ${v};`)
      .join('\n');

    const rootVars = `
:root {
${vars}
  --wate-transition-ms: ${ms}ms;
}
html[${ATTR_ACTIVE}="true"],
html[${ATTR_ACTIVE}="true"] body {
  background-color: var(--wate-bg) !important;
  color: var(--wate-text-primary) !important;
  transition: background-color var(--wate-transition-ms) ease, color var(--wate-transition-ms) ease;
}
html[${ATTR_ACTIVE}="true"] :focus-visible {
  outline: 2px solid var(--wate-focus-ring) !important;
  outline-offset: 2px !important;
}
`;

    if (mode === 'conservative') {
      return rootVars + `
html[${ATTR_ACTIVE}="true"] main,
html[${ATTR_ACTIVE}="true"] article,
html[${ATTR_ACTIVE}="true"] section[data-wate-surface="true"] {
  background-color: var(--wate-card-bg);
  color: var(--wate-text-primary);
}
html[${ATTR_ACTIVE}="true"] a:not(.wate-ignore) {
  color: var(--wate-link);
}
`;
    }

    // Enhanced and Custom adaptation modes — target semantic containers while protecting media/code
    return rootVars + `
html[${ATTR_ACTIVE}="true"] header,
html[${ATTR_ACTIVE}="true"] nav,
html[${ATTR_ACTIVE}="true"] aside,
html[${ATTR_ACTIVE}="true"] footer {
  background-color: var(--wate-surface);
  border-color: var(--wate-border);
  color: var(--wate-text-primary);
}
html[${ATTR_ACTIVE}="true"] main,
html[${ATTR_ACTIVE}="true"] article,
html[${ATTR_ACTIVE}="true"] [data-wate-surface="true"] {
  background-color: var(--wate-card-bg);
  border-color: var(--wate-border);
  color: var(--wate-text-primary);
}
html[${ATTR_ACTIVE}="true"] p,
html[${ATTR_ACTIVE}="true"] li,
html[${ATTR_ACTIVE}="true"] h1,
html[${ATTR_ACTIVE}="true"] h2,
html[${ATTR_ACTIVE}="true"] h3,
html[${ATTR_ACTIVE}="true"] h4 {
  color: var(--wate-text-primary);
}
html[${ATTR_ACTIVE}="true"] a:not(.wate-ignore) {
  color: var(--wate-link);
}
html[${ATTR_ACTIVE}="true"] input:not([type="checkbox"]):not([type="radio"]):not([type="color"]),
html[${ATTR_ACTIVE}="true"] textarea,
html[${ATTR_ACTIVE}="true"] select {
  background-color: var(--wate-card-bg);
  color: var(--wate-text-primary);
  border-color: var(--wate-border);
}
html[${ATTR_ACTIVE}="true"] button[type="submit"],
html[${ATTR_ACTIVE}="true"] .wate-primary-btn {
  background-color: var(--wate-button-bg);
  color: var(--wate-button-text);
  border-color: transparent;
}
html[${ATTR_ACTIVE}="true"] button[type="submit"]:hover {
  background-color: var(--wate-button-hover);
}
html[${ATTR_ACTIVE}="true"] ${PROTECTED_SELECTOR} {
  filter: none !important;
}
`;
  }

  function tagDynamicSurfaces(rootNode) {
    if (!rootNode || rootNode.nodeType !== Node.ELEMENT_NODE) return;
    const candidates = rootNode.matches && rootNode.matches('section, article, .card, [role="region"]')
      ? [rootNode]
      : [];
    if (rootNode.querySelectorAll) {
      const found = rootNode.querySelectorAll('article, main > section, [role="region"], .card');
      for (let i = 0; i < found.length && i < 120; i++) {
        candidates.push(found[i]);
      }
    }
    for (const el of candidates) {
      if (el.closest && el.closest(PROTECTED_SELECTOR)) continue;
      if (!el.hasAttribute('data-wate-surface')) {
        el.setAttribute('data-wate-surface', 'true');
      }
    }
  }

  function restoreOriginalTheme() {
    isApplying = true;
    try {
      stopObserver();
      const styleEl = document.getElementById(STYLE_TAG_ID);
      if (styleEl) styleEl.remove();

      const html = document.documentElement;
      html.removeAttribute(ATTR_ACTIVE);
      html.removeAttribute(ATTR_MODE);
      for (const prop of Array.from(html.style)) {
        if (prop.startsWith('--wate-')) {
          html.style.removeProperty(prop);
        }
      }
      document.querySelectorAll('[data-wate-surface]').forEach((el) => {
        el.removeAttribute('data-wate-surface');
      });
    } finally {
      isApplying = false;
    }
  }

  function startObserver() {
    if (observer || !document.body) return;
    observer = new MutationObserver((mutations) => {
      if (isApplying) return;
      const relevant = [];
      for (const m of mutations) {
        if (m.type !== 'childList' || !m.addedNodes.length) continue;
        for (const node of m.addedNodes) {
          if (node.nodeType === Node.ELEMENT_NODE && node.id !== STYLE_TAG_ID) {
            relevant.push(node);
          }
        }
      }
      if (!relevant.length || rafScheduled) return;
      rafScheduled = true;
      requestAnimationFrame(() => {
        rafScheduled = false;
        isApplying = true;
        try {
          relevant.slice(0, 40).forEach(tagDynamicSurfaces);
        } finally {
          isApplying = false;
        }
      });
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  function stopObserver() {
    if (observer) {
      observer.disconnect();
      observer = null;
    }
  }

  function isDashboardOrigin() {
    const h = window.location.hostname;
    const p = window.location.port;
    return (h === '127.0.0.1' || h === 'localhost') && p === '5000';
  }

  function applyState(state) {
    currentState = state;
    if (!state || !state.config || !state.config.enabled || !state.theme) {
      restoreOriginalTheme();
      return;
    }
    if (window.WateCore && window.WateCore.isDomainExcluded(window.location.hostname, state.config.exclusions)) {
      restoreOriginalTheme();
      return;
    }
    // On the dashboard itself, let the dashboard UI manage live preview directly without competing styles
    if (isDashboardOrigin()) {
      return;
    }

    isApplying = true;
    try {
      const html = document.documentElement;
      const css = buildScopedCss(state.theme, state.config);
      let styleEl = document.getElementById(STYLE_TAG_ID);
      if (!styleEl) {
        styleEl = document.createElement('style');
        styleEl.id = STYLE_TAG_ID;
        (document.head || html).appendChild(styleEl);
      }
      if (styleEl.textContent !== css) {
        styleEl.textContent = css;
      }
      html.setAttribute(ATTR_ACTIVE, 'true');
      html.setAttribute(ATTR_MODE, state.config.adaptationMode || 'enhanced');
      if (state.theme.css_variables) {
        for (const [k, v] of Object.entries(state.theme.css_variables)) {
          html.style.setProperty(k, v);
        }
      }
      tagDynamicSurfaces(document.body);
      startObserver();
    } finally {
      isApplying = false;
    }
  }

  // Dashboard <-> Extension bridge (restricted to localhost/127.0.0.1 dashboard origin)
  if (isDashboardOrigin()) {
    window.addEventListener('message', (event) => {
      if (event.origin !== window.location.origin) return;
      const msg = event.data;
      if (!msg || msg.source !== 'WATE_DASHBOARD') return;
      if (msg.type === 'WATE_EXTENSION_PING') {
        window.postMessage({ source: 'WATE_EXTENSION', type: 'WATE_EXTENSION_PONG' }, window.location.origin);
      } else if (msg.type === 'WATE_SYNC_THEME') {
        chrome.runtime.sendMessage({
          type: 'WATE_SYNC_FROM_DASHBOARD',
          payload: msg.payload,
        }).catch(() => {});
        window.postMessage({ source: 'WATE_EXTENSION', type: 'WATE_EXTENSION_PONG' }, window.location.origin);
      }
    });
  }

  // Extension runtime messages
  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (!message) return;
    if (message.type === 'WATE_APPLY_STATE') {
      applyState(message.state);
      sendResponse({ ok: true });
    } else if (message.type === 'WATE_RESTORE_ORIGINAL') {
      restoreOriginalTheme();
      sendResponse({ ok: true });
    } else if (message.type === 'WATE_GET_PAGE_STATUS') {
      sendResponse({
        ok: true,
        active: document.documentElement.getAttribute(ATTR_ACTIVE) === 'true',
        hostname: window.location.hostname,
      });
    }
  });

  // Initial pull on page load
  chrome.runtime.sendMessage({ type: 'WATE_GET_STATE' }, (resp) => {
    if (chrome.runtime.lastError) return;
    if (resp && resp.ok && resp.state) {
      applyState(resp.state);
    }
  });
})();
