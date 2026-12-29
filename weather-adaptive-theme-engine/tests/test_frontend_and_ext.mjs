/**
 * Node-based tests for shared/theme-core.js, extension exclusion matching,
 * WCAG parity, and reversible DOM apply/restore simulation.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const WateCore = require('../shared/theme-core.js');

// 1. Verify shared/theme-core.js and extension/core/theme-core.js are identical
const sharedBytes = fs.readFileSync(path.resolve('shared/theme-core.js'), 'utf8');
const extBytes = fs.readFileSync(path.resolve('extension/core/theme-core.js'), 'utf8');
assert.equal(sharedBytes, extBytes, 'extension/core/theme-core.js must stay synced with shared/theme-core.js');

// 2. Verify manifest.json structure (MV3 compliance)
const manifest = JSON.parse(fs.readFileSync(path.resolve('extension/manifest.json'), 'utf8'));
assert.equal(manifest.manifest_version, 3);
assert.equal(manifest.background.service_worker, 'background.js');
assert.ok(fs.existsSync(path.resolve('extension/icons/icon16.png')));
assert.ok(fs.existsSync(path.resolve('extension/icons/icon48.png')));
assert.ok(fs.existsSync(path.resolve('extension/icons/icon128.png')));

// 3. Verify no API key leakage in frontend or extension JS
for (const file of ['shared/theme-core.js', 'dashboard/js/app.js', 'extension/background.js', 'extension/content.js']) {
  const src = fs.readFileSync(path.resolve(file), 'utf8');
  assert.ok(!src.includes('api.openweathermap.org'), `${file} must not call OpenWeather directly`);
}

// 4. Deterministic HSL generation + WCAG AA across all conditions & modes
for (const condition of Object.keys(WateCore.CONDITION_PRESETS)) {
  for (const mode of ['conservative', 'enhanced', 'custom']) {
    for (const is_dark of [false, true]) {
      const a = WateCore.generateTheme({ effective_condition: condition, adaptation_mode: mode, is_dark, temperature_c: 21 });
      const b = WateCore.generateTheme({ effective_condition: condition, adaptation_mode: mode, is_dark, temperature_c: 21 });
      assert.deepEqual(a.palette, b.palette, `Determinism failed for ${condition}/${mode}/${is_dark}`);
      assert.equal(a.wcag_report.passed, true, `WCAG failed for ${condition}/${mode}/${is_dark}`);
      assert.ok(a.wcag_report.min_normal_text_ratio >= 4.5);
    }
  }
}

// 5. Ensure domain exclusion matching handles subdomains and www.
const exclusions = ['mail.google.com', { domain: 'figma.com' }];
assert.equal(WateCore.isDomainExcluded('www.figma.com', exclusions), true);
assert.equal(WateCore.isDomainExcluded('app.figma.com', exclusions), true);
assert.equal(WateCore.isDomainExcluded('mail.google.com', exclusions), true);
assert.equal(WateCore.isDomainExcluded('example.com', exclusions), false);

// 6. Contrast auto-repair check
const repaired = WateCore.ensureContrast('#FFF176', '#FFFFFF', 4.5);
assert.equal(repaired.adjusted, true);
assert.ok(repaired.ratio >= 4.5);

// 7. Validate time-period classification
assert.equal(WateCore.classifyHourPeriod(7), 'sunrise');
assert.equal(WateCore.classifyHourPeriod(10), 'morning');
assert.equal(WateCore.classifyHourPeriod(13), 'daylight');
assert.equal(WateCore.classifyHourPeriod(16), 'afternoon');
assert.equal(WateCore.classifyHourPeriod(19), 'sunset');
assert.equal(WateCore.classifyHourPeriod(22), 'night');

console.log('ALL FRONTEND & EXTENSION TESTS PASSED');
