import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { BANDS } from '../src/experience/presentation-policy-v0.1.ts';
import { CATEGORY_LIMITATION, GUIDANCE_VERSION, selectGuidance } from '../src/experience/guidance-v1.ts';
import type { GuidanceScope } from '../src/experience/guidance-v1.ts';

const missing: GuidanceScope = { band: null, available: false, confidence: 'LOW' };
const scope = (band: GuidanceScope['band']): GuidanceScope => ({ band, available: true, confidence: 'MEDIUM' });
const input = (overall = scope('MODERATE'), theft = missing, robbery = missing) => ({ overall, theft, robbery });

test('all bands, nulls and independent support select deterministic bounded guidance without changing inputs', () => {
  const scopes = [missing, ...BANDS.map(b => scope(b.code)), { ...scope('HIGH'), confidence: 'LOW' as const }, { ...scope('HIGH'), available: false }];
  for (const overall of scopes) for (const theft of scopes) for (const robbery of scopes) {
    const value = input(overall, theft, robbery), before = structuredClone(value);
    const result = selectGuidance(value);
    assert.deepEqual(value, before);
    assert.deepEqual(result, selectGuidance(value));
    assert.equal(result.version, GUIDANCE_VERSION);
    assert.ok(result.recommendations.length >= 2 && result.recommendations.length <= 3);
    assert.equal(new Set(result.recommendations.map(r => r.code)).size, result.recommendations.length);
    const text = JSON.stringify(result);
    assert.ok(!/você será roubado|há .*%|esta região é segura|esta região é perigosa|não passe aqui|chance|probabilidade|à noite|horário.*perigoso/i.test(text));
  }
});

test('theft and robbery guidance require their own support; combined recommendations stay coherent', () => {
  const theft = selectGuidance(input(scope('HIGH'), scope('HIGH')));
  assert.deepEqual(theft.recommendations.map(r => r.code), ['THEFT_EXPOSURE', 'BELONGINGS']);
  assert.match(theft.basis.join(' '), /furtos/);
  const robbery = selectGuidance(input(scope('HIGH'), missing, scope('VERY_HIGH')));
  assert.deepEqual(robbery.recommendations.map(r => r.code), ['ROBBERY_AWARENESS', 'MOVEMENT']);
  assert.match(robbery.basis.join(' '), /roubos/);
  const combined = selectGuidance(input(scope('HIGH'), scope('HIGH'), scope('HIGH')));
  assert.equal(combined.basis.length, 2);
  assert.deepEqual(combined.recommendations.map(r => r.code), ['THEFT_EXPOSURE', 'ROBBERY_AWARENESS', 'MOVEMENT']);
  for (const unavailable of [missing, { ...scope('HIGH'), confidence: 'LOW' as const }, { ...scope('HIGH'), available: false }]) {
    const result = selectGuidance(input(scope('HIGH'), unavailable, unavailable));
    assert.deepEqual(result.basis, []);
    assert.equal(result.limitation, CATEGORY_LIMITATION);
  }
});

test('low overall is not safety; missing overall never becomes a low band', () => {
  for (const band of ['LOW', 'VERY_LOW'] as const) {
    const result = selectGuidance(input(scope(band)));
    assert.match(result.explanation, /não significa ausência de ocorrências ou garantia de segurança/);
    assert.ok(!result.recommendations.some(r => /Redobre/.test(r.text)));
  }
  const empty = selectGuidance(input(missing));
  assert.match(empty.explanation, /suficientes ou regulares/);
  assert.ok(!empty.explanation.includes('baixa'));
  assert.deepEqual(empty.basis, []);
});

test('guidance component has headings, visible spoken recommendations and scalable text', () => {
  const code = readFileSync('src/components/guidance-panel.tsx', 'utf8');
  assert.ok(code.includes('accessibilityRole="header"'));
  assert.ok(!code.includes('accessibilityLabel={`${item.title}. ${item.text}`}'), 'collapsed guidance must not announce hidden full text');
  assert.ok(code.includes('quickGuidance[item.code].text'));
  assert.ok(!code.includes('allowFontScaling={false}'));
  const panel = readFileSync('src/components/risk-panel.tsx', 'utf8');
  assert.ok(panel.indexOf('<GuidancePanel') < panel.indexOf('<Category title='));
  assert.ok(panel.indexOf('{details &&') < panel.indexOf('Índice histórico:'));
  const source = readFileSync('src/experience/guidance-v1.ts', 'utf8');
  for (const forbidden of ['fetch(', 'Date(', 'latitude:', 'longitude:', 'index:', 'h3_cell', 'risk/contract']) assert.ok(!source.includes(forbidden));
});
