/**
 * Live Theme Preview & Palette/WCAG Renderer.
 */
(function (root) {
  'use strict';

  function applyCssVariables(theme, transitionMs = 600, reducedMotion = false) {
    const html = document.documentElement;
    if (theme && theme.css_variables) {
      for (const [k, v] of Object.entries(theme.css_variables)) {
        html.style.setProperty(k, v);
      }
    }
    html.style.setProperty('--wate-transition-ms', reducedMotion ? '0ms' : `${transitionMs}ms`);
    document.body.classList.toggle('wate-reduced-motion', Boolean(reducedMotion));
  }

  function renderSwatches(container, theme, onCopy) {
    if (!container || !theme || !theme.palette) return;
    container.innerHTML = '';
    for (const [key, hex] of Object.entries(theme.palette)) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'wate-swatch';
      btn.title = `Click to copy ${hex} (--wate-${key.replace(/_/g, '-')})`;
      btn.innerHTML = `
        <div class="wate-swatch-color" style="background:${hex};"></div>
        <div class="wate-swatch-meta">
          <span class="wate-swatch-name">${key.replace(/_/g, ' ')}</span>
          <span class="wate-swatch-hex">${hex}</span>
        </div>
      `;
      btn.addEventListener('click', () => {
        if (navigator.clipboard) {
          navigator.clipboard.writeText(hex).catch(() => {});
        }
        onCopy(`Copied ${key}: ${hex}`);
      });
      container.appendChild(btn);
    }
  }

  function renderWcagReport(container, report) {
    if (!container || !report || !Array.isArray(report.checks)) return;
    const rows = report.checks.map((c) => {
      const statusClass = c.passed ? 'wate-pass' : 'wate-fail';
      const statusText = c.passed ? (c.auto_adjusted || c.autoAdjusted ? 'PASS (Auto-fixed)' : 'PASS') : 'FAIL';
      return `
        <tr>
          <td>${c.label}</td>
          <td><code>${c.fg}</code> on <code>${c.bg}</code></td>
          <td><strong>${c.ratio}:1</strong></td>
          <td>${c.required}:1</td>
          <td class="${statusClass}">${statusText}</td>
        </tr>
      `;
    }).join('');
    container.innerHTML = `
      <table class="wate-table">
        <thead>
          <tr>
            <th>Contrast Check</th>
            <th>Pair</th>
            <th>Ratio</th>
            <th>Required</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  function updatePreviewSandbox(theme) {
    const shell = document.getElementById('previewShell');
    const modePill = document.getElementById('previewModePill');
    const contrastTag = document.getElementById('previewContrastTag');
    if (shell) shell.setAttribute('data-preview-mode', theme.adaptation_mode || 'enhanced');
    if (modePill) modePill.textContent = `Mode: ${theme.adaptation_mode}`;
    if (contrastTag && theme.wcag_report) {
      contrastTag.textContent = theme.wcag_report.passed
        ? `AA Verified · min ${theme.wcag_report.min_normal_text_ratio}:1`
        : 'Contrast Warning';
    }
  }

  root.WatePreview = {
    applyCssVariables,
    renderSwatches,
    renderWcagReport,
    updatePreviewSandbox,
  };
})(window);
