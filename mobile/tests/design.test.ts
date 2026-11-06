import assert from 'node:assert/strict';
import { test } from 'node:test';
import { color, semantic } from '../src/design/tokens.ts';
import { periodLabel } from '../src/design/period-label.ts';

function luminance(hex: string) {
  const [r, g, b] = hex.slice(1).match(/../g)!.map(c => Number.parseInt(c, 16) / 255)
    .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return r * 0.2126 + g * 0.7152 + b * 0.0722;
}
test('identity text combinations meet 4.5:1 and band shapes are distinct without using action-success green', () => {
  const pairs: [string, string][] = Object.values(semantic).map(s => [s.ink, s.surface]);
  pairs.push([color.onBrand, color.brand], [color.success, color.successSoft], [color.error, color.errorSoft],
    [color.textSecondary, color.tealSoft], [color.textMuted, color.canvas], [color.textMuted, color.surface],
    [color.textMuted, color.tealSoft], [color.brand, color.brandSoft],
    [color.onBrand, color.brandPressed], [color.textSecondary, color.surface], [color.brand, color.tealSoft]);
  for (const [ink, background] of pairs) {
    const a = luminance(ink), b = luminance(background);
    assert.ok((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5, `${ink} on ${background}`);
  }
  assert.equal(new Set(Object.values(semantic).map(s => s.level)).size, 6);
  for (const band of Object.values(semantic)) assert.notEqual(band.ink, color.success);
});
test('interactive field borders retain non-text contrast on their surfaces', () => {
  for (const background of [color.surface, color.brandSoft]) {
    const a = luminance(color.controlBorder), b = luminance(background);
    assert.ok((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 3);
  }
});
test('compact period is deterministic, keeps years across boundaries and does not replace exact dates', () => {
  assert.equal(periodLabel('2026-01-01', '2026-08-31'), 'Jan–Ago/2026');
  assert.equal(periodLabel('2026-01-10', '2026-01-31'), 'Jan/2026');
  assert.equal(periodLabel('2025-12-10', '2026-01-31'), 'Dez/2025 – Jan/2026');
});
