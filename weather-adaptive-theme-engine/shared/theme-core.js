/**
 * Weather-Adaptive Theme Engine — Shared Deterministic Core (Browser + Extension + Node)
 *
 * Mirrors backend/services/{theme_engine,accessibility_engine,context_engine}.py
 * using zero external dependencies. Always uses --wate-* namespaced CSS tokens.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  }
  root.WateCore = api;
})(typeof globalThis !== 'undefined' ? globalThis : window, function () {
  'use strict';

  const CONDITION_PRESETS = {
    sunny:         { displayName: 'Sunlit Amber',   baseHue: 38,  secondaryShift: 148, accentShift: -16,  sat: 68, bgSat: 36, bgLight: 96.5, darkBgLight: 11.0, tempBlend: 0.30 },
    partly_cloudy: { displayName: 'Breezy Sky',     baseHue: 196, secondaryShift: -36, accentShift: -162, sat: 54, bgSat: 24, bgLight: 96.5, darkBgLight: 11.5, tempBlend: 0.35 },
    cloudy:        { displayName: 'Overcast Slate', baseHue: 214, secondaryShift: -28, accentShift: 26,   sat: 26, bgSat: 14, bgLight: 95.0, darkBgLight: 12.0, tempBlend: 0.25 },
    rainy:         { displayName: 'Monsoon Indigo', baseHue: 212, secondaryShift: -24, accentShift: -32,  sat: 58, bgSat: 26, bgLight: 94.5, darkBgLight: 10.5, tempBlend: 0.20 },
    thunderstorm:  { displayName: 'Storm Electric', baseHue: 252, secondaryShift: -42, accentShift: -198, sat: 62, bgSat: 22, bgLight: 94.0, darkBgLight: 9.5,  tempBlend: 0.15 },
    snow:          { displayName: 'Alpine Frost',   baseHue: 202, secondaryShift: 22,  accentShift: 145,  sat: 50, bgSat: 32, bgLight: 97.5, darkBgLight: 11.0, tempBlend: 0.25 },
    fog:           { displayName: 'Silver Fog',     baseHue: 190, secondaryShift: 24,  accentShift: -140, sat: 18, bgSat: 10, bgLight: 95.2, darkBgLight: 12.5, tempBlend: 0.20 },
    mist:          { displayName: 'Coastal Mist',   baseHue: 176, secondaryShift: 28,  accentShift: 18,   sat: 34, bgSat: 18, bgLight: 95.8, darkBgLight: 11.5, tempBlend: 0.25 },
    night:         { displayName: 'Starlit Night',  baseHue: 232, secondaryShift: -28, accentShift: -186, sat: 54, bgSat: 26, bgLight: 94.5, darkBgLight: 9.5,  tempBlend: 0.20 },
  };

  const TIME_PERIOD_MODIFIERS = {
    sunrise:   { hueShift: -14, satMult: 1.04, lightShift: 0.5 },
    morning:   { hueShift: 0,   satMult: 1.00, lightShift: 1.0 },
    daylight:  { hueShift: 4,   satMult: 0.96, lightShift: 1.2 },
    afternoon: { hueShift: -8,  satMult: 1.02, lightShift: 0.0 },
    sunset:    { hueShift: -24, satMult: 1.12, lightShift: -1.0 },
    night:     { hueShift: 14,  satMult: 0.94, lightShift: -2.0 },
  };

  const COLOR_TEMP_OFFSETS = { warm: -16, neutral: 0, cool: 18 };
  const MODE_SAT_MULT = { conservative: 0.52, enhanced: 1.0, custom: 1.08 };

  const DEMO_PRESETS = {
    sunny:         { city: 'Bengaluru (Demo)',     country: 'IN', temperature_c: 29.5, humidity: 42, cloud_coverage: 8,   wind_speed_ms: 2.9, description: 'clear sky',       weather_condition: 'sunny' },
    partly_cloudy: { city: 'Lisbon (Demo)',        country: 'PT', temperature_c: 21.0, humidity: 56, cloud_coverage: 38,  wind_speed_ms: 4.2, description: 'scattered clouds',weather_condition: 'partly_cloudy' },
    cloudy:        { city: 'London (Demo)',        country: 'GB', temperature_c: 14.2, humidity: 71, cloud_coverage: 90,  wind_speed_ms: 5.1, description: 'overcast clouds', weather_condition: 'cloudy' },
    rainy:         { city: 'Mumbai (Demo)',        country: 'IN', temperature_c: 24.4, humidity: 88, cloud_coverage: 96,  wind_speed_ms: 6.4, description: 'moderate rain',   weather_condition: 'rainy' },
    thunderstorm:  { city: 'Singapore (Demo)',     country: 'SG', temperature_c: 26.8, humidity: 92, cloud_coverage: 100, wind_speed_ms: 9.8, description: 'thunderstorm',    weather_condition: 'thunderstorm' },
    snow:          { city: 'Reykjavik (Demo)',     country: 'IS', temperature_c: -3.5, humidity: 80, cloud_coverage: 92,  wind_speed_ms: 7.5, description: 'snow',            weather_condition: 'snow' },
    fog:           { city: 'San Francisco (Demo)', country: 'US', temperature_c: 12.6, humidity: 94, cloud_coverage: 85,  wind_speed_ms: 3.1, description: 'dense fog',       weather_condition: 'fog' },
    mist:          { city: 'Darjeeling (Demo)',    country: 'IN', temperature_c: 11.4, humidity: 86, cloud_coverage: 72,  wind_speed_ms: 2.4, description: 'light mist',      weather_condition: 'mist' },
  };

  function clamp(v, min, max) {
    return Math.max(min, Math.min(max, v));
  }

  function hslToHex(h, s, l) {
    const hn = (((h % 360) + 360) % 360) / 360;
    const sn = clamp(s, 0, 100) / 100;
    const ln = clamp(l, 0, 100) / 100;
    const hue2rgb = (p, q, t) => {
      let tt = t;
      if (tt < 0) tt += 1;
      if (tt > 1) tt -= 1;
      if (tt < 1 / 6) return p + (q - p) * 6 * tt;
      if (tt < 1 / 2) return q;
      if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
      return p;
    };
    let r, g, b;
    if (sn === 0) {
      r = g = b = ln;
    } else {
      const q = ln < 0.5 ? ln * (1 + sn) : ln + sn - ln * sn;
      const p = 2 * ln - q;
      r = hue2rgb(p, q, hn + 1 / 3);
      g = hue2rgb(p, q, hn);
      b = hue2rgb(p, q, hn - 1 / 3);
    }
    const toHex = (x) => Math.round(x * 255).toString(16).padStart(2, '0').toUpperCase();
    return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
  }

  function hexToRgb(hex) {
    let clean = String(hex).trim().replace(/^#/, '');
    if (clean.length === 3) clean = clean.split('').map((c) => c + c).join('');
    if (clean.length !== 6) throw new Error(`Invalid hex color: ${hex}`);
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  }

  function hexToHsl(hex) {
    const [r, g, b] = hexToRgb(hex).map((v) => v / 255);
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    let h = 0;
    let s = 0;
    const l = (max + min) / 2;
    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === r) h = (g - b) / d + (g < b ? 6 : 0);
      else if (max === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
      h /= 6;
    }
    return [h * 360, s * 100, l * 100];
  }

  function relativeLuminance(hex) {
    const [r, g, b] = hexToRgb(hex);
    const ch = (c) => {
      const srgb = c / 255;
      return srgb <= 0.03928 ? srgb / 12.92 : Math.pow((srgb + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b);
  }

  function contrastRatio(colorA, colorB) {
    const la = relativeLuminance(colorA);
    const lb = relativeLuminance(colorB);
    const hi = Math.max(la, lb);
    const lo = Math.min(la, lb);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
  }

  function ensureContrast(fgHex, bgHex, minRatio = 4.5) {
    const current = contrastRatio(fgHex, bgHex);
    if (current >= minRatio) {
      return { color: fgHex.toUpperCase(), ratio: current, adjusted: false };
    }
    const [h, s, l] = hexToHsl(fgHex);
    const directions = relativeLuminance(bgHex) > 0.36 ? [-1, 1] : [1, -1];
    let bestHex = fgHex.toUpperCase();
    let bestRatio = current;
    for (const dir of directions) {
      let testL = l;
      for (let i = 0; i < 100; i++) {
        testL = clamp(testL + dir * 1.5, 0, 100);
        const candidate = hslToHex(h, s, testL);
        const ratio = contrastRatio(candidate, bgHex);
        if (ratio > bestRatio) {
          bestHex = candidate;
          bestRatio = ratio;
        }
        if (ratio >= minRatio) {
          return { color: candidate, ratio, adjusted: true };
        }
        if (testL === 0 || testL === 100) break;
      }
    }
    const darkR = contrastRatio('#0A0D12', bgHex);
    const lightR = contrastRatio('#FFFFFF', bgHex);
    const fb = darkR >= lightR ? '#0A0D12' : '#FFFFFF';
    return { color: fb, ratio: Math.max(darkR, lightR), adjusted: true };
  }

  function pickReadableTextOn(bgHex) {
    const dark = '#111827';
    const light = '#F9FAFB';
    const chosen = contrastRatio(dark, bgHex) >= contrastRatio(light, bgHex) ? dark : light;
    return ensureContrast(chosen, bgHex, 4.5).color;
  }

  function validateAndFixPalette(rawPalette) {
    const fixed = {};
    for (const [k, v] of Object.entries(rawPalette)) fixed[k] = String(v).toUpperCase();
    const checks = [];
    const adjustments = [];

    const checkPair = (fgKey, bgKey, minRatio, label) => {
      const beforeHex = fixed[fgKey];
      const bgHex = fixed[bgKey];
      const beforeRatio = contrastRatio(beforeHex, bgHex);
      let finalHex = beforeHex;
      let finalRatio = beforeRatio;
      let adjusted = false;
      if (beforeRatio < minRatio) {
        const res = ensureContrast(beforeHex, bgHex, minRatio);
        finalHex = res.color;
        finalRatio = res.ratio;
        adjusted = res.adjusted;
        fixed[fgKey] = finalHex;
        if (adjusted) {
          adjustments.push({ token: fgKey, against: bgKey, beforeHex, afterHex: finalHex, beforeRatio, afterRatio: finalRatio, required: minRatio });
        }
      }
      checks.push({ label, fgToken: fgKey, bgToken: bgKey, fg: finalHex, bg: bgHex, ratio: finalRatio, required: minRatio, passed: finalRatio >= minRatio, autoAdjusted: adjusted });
    };

    for (const bgKey of ['bg', 'surface', 'card_bg']) {
      checkPair('text_primary', bgKey, 4.5, `Primary text on ${bgKey}`);
      checkPair('text_secondary', bgKey, 4.5, `Secondary text on ${bgKey}`);
      checkPair('text_muted', bgKey, 4.5, `Muted text on ${bgKey}`);
      checkPair('link', bgKey, 4.5, `Link on ${bgKey}`);
    }
    checkPair('button_text', 'button_bg', 4.5, 'Button text on button_bg');
    checkPair('button_text', 'button_hover', 4.5, 'Button text on button_hover');
    checkPair('accent_text', 'accent', 4.5, 'Accent text on accent');
    checkPair('focus_ring', 'bg', 3.0, 'Focus ring on bg');
    checkPair('focus_ring', 'card_bg', 3.0, 'Focus ring on card_bg');
    checkPair('primary', 'bg', 3.0, 'Primary large/UI on bg');

    const minRatio = checks.reduce((m, c) => Math.min(m, c.ratio), 21);
    const minNormal = checks.filter((c) => c.required >= 4.5).reduce((m, c) => Math.min(m, c.ratio), 21);
    return {
      palette: fixed,
      wcagReport: {
        standard: 'WCAG 2.1 AA',
        passed: checks.every((c) => c.passed),
        min_contrast_ratio: Math.round(minRatio * 100) / 100,
        min_normal_text_ratio: Math.round(minNormal * 100) / 100,
        auto_adjustments_count: adjustments.length,
        adjustments,
        checks,
      },
    };
  }

  function temperatureToHue(tempC) {
    const t = clamp(Number(tempC), -15, 45);
    return 240 - ((t + 15) / 60) * 240;
  }

  function blendHues(baseH, targetH, weight) {
    const diff = (((targetH - baseH + 180) % 360) + 360) % 360 - 180;
    return (((baseH + diff * clamp(weight, 0, 1)) % 360) + 360) % 360;
  }

  function classifyHourPeriod(hour) {
    const h = ((Math.floor(hour) % 24) + 24) % 24;
    if (h >= 6 && h < 9) return 'sunrise';
    if (h >= 9 && h < 12) return 'morning';
    if (h >= 12 && h < 15) return 'daylight';
    if (h >= 15 && h < 18) return 'afternoon';
    if (h >= 18 && h < 20) return 'sunset';
    return 'night';
  }

  function generateTheme(input = {}) {
    const condition = CONDITION_PRESETS[input.effective_condition] ? input.effective_condition : (CONDITION_PRESETS[input.condition] ? input.condition : 'partly_cloudy');
    const timePeriod = TIME_PERIOD_MODIFIERS[input.time_period] ? input.time_period : 'morning';
    const tempC = Number.isFinite(Number(input.temperature_c)) ? Number(input.temperature_c) : 20;
    const isDark = Boolean(input.is_dark);
    const mode = MODE_SAT_MULT[input.adaptation_mode] ? input.adaptation_mode : 'enhanced';
    const colorTemp = COLOR_TEMP_OFFSETS[input.color_temperature] !== undefined ? input.color_temperature : 'neutral';
    const intensity = clamp(input.theme_intensity !== undefined ? Number(input.theme_intensity) : 0.70, 0, 1);
    const brightnessOffset = clamp(input.brightness_offset !== undefined ? Number(input.brightness_offset) : 0, -0.30, 0.30);

    const preset = CONDITION_PRESETS[condition];
    const timeMod = TIME_PERIOD_MODIFIERS[timePeriod];
    const modeMult = MODE_SAT_MULT[mode];
    const satScale = (0.35 + 0.85 * intensity) * modeMult * timeMod.satMult;

    const blendedHue = blendHues(preset.baseHue, temperatureToHue(tempC), preset.tempBlend);
    const primaryHue = (((blendedHue + timeMod.hueShift + COLOR_TEMP_OFFSETS[colorTemp]) % 360) + 360) % 360;
    const secondaryHue = (((primaryHue + preset.secondaryShift) % 360) + 360) % 360;
    const accentHue = (((primaryHue + preset.accentShift) % 360) + 360) % 360;

    const primarySat = clamp(preset.sat * satScale, 10, 88);
    const bgSat = clamp(preset.bgSat * (0.25 + 0.75 * intensity) * modeMult, 4, 42);
    const bShift = brightnessOffset * 16;

    let raw;
    if (isDark) {
      const bgL = clamp(preset.darkBgLight + timeMod.lightShift * 0.4 + bShift, 6, 18);
      const buttonBg = hslToHex(primaryHue, clamp(primarySat + 10, 38, 88), 58);
      const accent = hslToHex(accentHue, clamp(primarySat + 12, 40, 90), 60);
      raw = {
        primary: hslToHex(primaryHue, clamp(primarySat + 8, 30, 86), 64),
        secondary: hslToHex(secondaryHue, clamp(primarySat * 0.85, 22, 76), 62),
        accent,
        accent_text: pickReadableTextOn(accent),
        bg: hslToHex(primaryHue, bgSat, bgL),
        surface: hslToHex(primaryHue, clamp(bgSat + 4, 6, 40), clamp(bgL + 4.5, 10, 23)),
        card_bg: hslToHex(primaryHue, clamp(bgSat + 6, 8, 44), clamp(bgL + 8.0, 13, 27)),
        border: hslToHex(primaryHue, clamp(bgSat * 0.9, 8, 36), clamp(bgL + 18.0, 22, 38)),
        text_primary: hslToHex(primaryHue, 18, 94),
        text_secondary: hslToHex(primaryHue, 14, 80),
        text_muted: hslToHex(primaryHue, 12, 68),
        link: hslToHex(primaryHue, clamp(primarySat + 14, 45, 92), 72),
        button_bg: buttonBg,
        button_text: pickReadableTextOn(buttonBg),
        button_hover: hslToHex(primaryHue, clamp(primarySat + 12, 42, 90), 66),
        focus_ring: hslToHex(accentHue, 90, 68),
      };
    } else {
      const bgL = clamp(preset.bgLight + timeMod.lightShift * 0.4 + bShift, 89, 98.5);
      const buttonBg = hslToHex(primaryHue, clamp(primarySat + 10, 34, 86), 38);
      const accent = hslToHex(accentHue, clamp(primarySat + 10, 36, 88), 44);
      raw = {
        primary: hslToHex(primaryHue, clamp(primarySat + 6, 26, 84), 40),
        secondary: hslToHex(secondaryHue, clamp(primarySat * 0.85, 22, 76), 42),
        accent,
        accent_text: pickReadableTextOn(accent),
        bg: hslToHex(primaryHue, bgSat, bgL),
        surface: hslToHex(primaryHue, clamp(bgSat + 4, 6, 42), clamp(bgL - 3.0, 85, 96)),
        card_bg: hslToHex(primaryHue, clamp(bgSat * 0.45, 2, 20), mode === 'conservative' ? 100 : clamp(bgL + 2.0, 94, 99.5)),
        border: hslToHex(primaryHue, clamp(bgSat * 0.9, 6, 34), clamp(bgL - 13.0, 74, 88)),
        text_primary: hslToHex(primaryHue, 26, 12),
        text_secondary: hslToHex(primaryHue, 20, 26),
        text_muted: hslToHex(primaryHue, 14, 38),
        link: hslToHex(primaryHue, clamp(primarySat + 12, 38, 86), 34),
        button_bg: buttonBg,
        button_text: pickReadableTextOn(buttonBg),
        button_hover: hslToHex(primaryHue, clamp(primarySat + 12, 36, 88), 31),
        focus_ring: hslToHex(accentHue, 88, 40),
      };
    }

    const { palette, wcagReport } = validateAndFixPalette(raw);
    const css_variables = {};
    for (const [k, v] of Object.entries(palette)) {
      css_variables[`--wate-${k.replace(/_/g, '-')}`] = v;
    }

    const periodLabel = timePeriod.charAt(0).toUpperCase() + timePeriod.slice(1);
    const tone = isDark ? 'Dark' : 'Light';
    const name = mode === 'conservative'
      ? `${preset.displayName} Subtle (${tone})`
      : `${preset.displayName} · ${periodLabel} (${tone})`;

    return {
      name,
      condition,
      time_period: timePeriod,
      temperature_c: Math.round(tempC * 10) / 10,
      base_hue_deg: Math.round(primaryHue * 10) / 10,
      is_dark: isDark,
      adaptation_mode: mode,
      color_temperature: colorTemp,
      theme_intensity: Math.round(intensity * 100) / 100,
      brightness_offset: Math.round(brightnessOffset * 100) / 100,
      decision_source: input.decision_source || 'local_preview',
      explanation: input.explanation || '',
      palette,
      css_variables,
      wcag_report: wcagReport,
    };
  }

  function isDomainExcluded(hostname, exclusions) {
    if (!hostname || !Array.isArray(exclusions)) return false;
    const host = String(hostname).toLowerCase().replace(/^www\./, '');
    return exclusions.some((entry) => {
      const domain = (typeof entry === 'string' ? entry : entry && entry.domain ? entry.domain : '')
        .toLowerCase()
        .trim()
        .replace(/^www\./, '');
      if (!domain) return false;
      return host === domain || host.endsWith('.' + domain);
    });
  }

  return {
    CONDITION_PRESETS,
    DEMO_PRESETS,
    hslToHex,
    hexToRgb,
    hexToHsl,
    relativeLuminance,
    contrastRatio,
    ensureContrast,
    validateAndFixPalette,
    temperatureToHue,
    classifyHourPeriod,
    generateTheme,
    isDomainExcluded,
  };
});
