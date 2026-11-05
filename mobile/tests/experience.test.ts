/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { BANDS, classifyIndex, COMPARISON_NOTICE, HISTORICAL_NOTICE, INSUFFICIENT,
  PRESENTATION_POLICY, presentScope, SUPPORTED_COPY } from '../src/experience/presentation-policy-v0.1.ts';
import { CITY_OVERVIEW, mapPresentation } from '../src/experience/map-model.ts';
import { assessmentState, createQueryController } from '../src/risk/controller.ts';
import type { QueryState } from '../src/risk/controller.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';
import type { Assessment } from '../src/risk/contract.ts';
import type { Coordinates } from '../src/risk/client.ts';
import { RiskClientError } from '../src/risk/client.ts';
import { locateDevice } from '../src/risk/device-location.ts';
import { layout } from '../src/design/tokens.ts';

function fixture(): Assessment {
  return { contract_version: '1.0.0', status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index: 65, confidence: 'MEDIUM' }, theft: { index: null, confidence: 'LOW' },
    robbery: { index: 45, confidence: 'MEDIUM' }, disclaimer: DISCLAIMER };
}
const point = { latitude: -23.559, longitude: -46.615 };

test('all five bands, exact thresholds, immediately adjacent values, 0 and 100', () => {
  for (const [value, code] of [[0, 'VERY_LOW'], [19.999, 'VERY_LOW'], [20, 'LOW'], [20.001, 'LOW'],
    [39.999, 'LOW'], [40, 'MODERATE'], [40.001, 'MODERATE'], [59.999, 'MODERATE'],
    [60, 'HIGH'], [60.001, 'HIGH'], [79.999, 'HIGH'], [80, 'VERY_HIGH'], [80.001, 'VERY_HIGH'], [100, 'VERY_HIGH']] as const) {
    assert.equal(classifyIndex(value)?.code, code);
  }
  assert.equal(classifyIndex(null), null);
  for (const value of [NaN, Infinity, -0.001, 100.001, true, '20', undefined]) assert.throws(() => classifyIndex(value as never));
});

test('LOW and null never become the lowest band; MEDIUM zero remains available', () => {
  assert.equal(presentScope(null).available, false);
  assert.equal(presentScope({ index: null, confidence: 'LOW' }).band, null);
  assert.equal(presentScope({ index: 0, confidence: 'MEDIUM' }).band?.code, 'VERY_LOW');
  assert.equal(presentScope({ index: 100, confidence: 'MEDIUM' }).band?.code, 'VERY_HIGH');
});

test('partial and all-null keep independent category support and original indices', () => {
  const assessment = fixture();
  const before = structuredClone(assessment);
  assert.equal(presentScope(assessment.overall).band?.code, 'HIGH');
  assert.equal(presentScope(assessment.theft).label, 'Dados insuficientes');
  assert.equal(presentScope(assessment.robbery).band?.code, 'MODERATE');
  assert.deepEqual(assessment, before);
  assessment.overall = assessment.robbery = { index: null, confidence: 'LOW' };
  assert.equal(assessmentState(assessment).kind, 'unavailable');
  for (const scope of [assessment.overall, assessment.theft, assessment.robbery]) assert.equal(presentScope(scope).band, null);
});

test('cell not observed is explicit; offline and denied permission never reuse an assessment', async () => {
  const missing: Assessment = { ...fixture(), status: 'CELL_NOT_OBSERVED', overall: null, theft: null, robbery: null };
  const state = assessmentState(missing);
  assert.ok('message' in state);
  assert.equal(state.message, 'Ainda não temos dados suficientes para avaliar esta região.');
  const states: QueryState[] = [];
  const controller = createQueryController(state => states.push(state), async () => { throw new RiskClientError('OFFLINE'); });
  await controller.run(async () => point);
  assert.deepEqual(states.at(-1), { kind: 'error', message: 'Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.' });
  let reads = 0;
  await controller.run(() => locateDevice({ requestPermission: async () => false, currentPosition: async () => { reads++; return point; } }));
  assert.equal(reads, 0);
  assert.equal(states.at(-1)?.kind, 'error');
  assert.ok(!('assessment' in states.at(-1)!));
});

test('map starts at city overview without marker; DEV never impersonates the user', () => {
  const initial = mapPresentation(null, 'DEVICE');
  assert.equal(initial.marker, null); assert.equal(initial.canRecenter, false);
  assert.deepEqual(initial.region, CITY_OVERVIEW);
  const dev = mapPresentation(point, 'DEV');
  assert.equal(dev.marker?.title, 'Ponto de desenvolvimento');
  assert.equal(dev.canRecenter, true);
  assert.equal(mapPresentation(point, 'DEVICE').marker?.title, 'Você · última consulta');
  assert.throws(() => mapPresentation({ latitude: NaN, longitude: 0 }, 'DEVICE'));
});

test('map point and assessment share one request; cancellation clears transient location', async () => {
  const points: (Coordinates | null)[] = [];
  const seen: Coordinates[] = [];
  const states: QueryState[] = [];
  const controller = createQueryController(state => states.push(state), async value => { seen.push(value); return fixture(); }, value => points.push(value));
  assert.deepEqual(points, []); // No acquisition on opening the screen.
  await controller.run(async () => point);
  assert.deepEqual(points, [null, point]); assert.deepEqual(seen, [point]);
  controller.cancel(); assert.equal(points.at(-1), null);
});

test('cancelled/superseded position cannot reappear as a map marker', async () => {
  const points: (Coordinates | null)[] = [];
  let finish!: (value: Coordinates) => void;
  let requests = 0;
  const controller = createQueryController(() => {}, async () => { requests++; return fixture(); }, p => points.push(p));
  const pending = controller.run(() => new Promise(resolve => { finish = resolve; }));
  controller.cancel(); finish(point); await pending;
  assert.equal(requests, 0);
  assert.ok(points.every(p => p === null));
});

function luminance(hex: string) {
  const channels = hex.slice(1).match(/../g)!.map(part => parseInt(part, 16) / 255)
    .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
}
test('each band combines text, distinct symbol and color with normal-text contrast >= 4.5', () => {
  assert.equal(new Set(BANDS.map(b => b.symbol)).size, 5);
  for (const band of [...BANDS, INSUFFICIENT]) {
    assert.ok(band.label && band.symbol);
    const a = luminance(band.color), b = luminance(band.background);
    assert.ok((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5, band.label);
  }
});

test('public presentation language makes no safety or probability claim', () => {
  const labels = [...BANDS.flatMap(b => [b.label, b.shortLabel]), INSUFFICIENT.description,
    SUPPORTED_COPY, HISTORICAL_NOTICE, COMPARISON_NOTICE, ...[0, 20, 40, 60, 80].map(index => presentScope({ index, confidence: 'MEDIUM' }).description)].join(' ');
  assert.ok(!/segur[oa]|perigos[oa]|probabilidade|chance|%/i.test(labels));
  assert.ok(HISTORICAL_NOTICE.includes('Não estima'));
});

test('policy is versioned, immutable, isolated from engine and not auto-fitted', () => {
  assert.equal(PRESENTATION_POLICY.version, '0.1.0');
  assert.ok(Object.isFrozen(PRESENTATION_POLICY.thresholds));
  const code = readFileSync('src/experience/presentation-policy-v0.1.ts', 'utf8');
  for (const forbidden of ['h3', 'parquet', 'data-pipeline/src', 'fetch(', 'recency', 'volume_rank']) assert.ok(!code.includes(forbidden));
});

test('native UI disables map GPS/tracking, exposes accessible controls, hides numbers behind details', () => {
  const map = readFileSync('src/components/region-map.tsx', 'utf8');
  for (const prop of ['showsUserLocation={false}', 'showsMyLocationButton={false}', 'followsUserLocation={false}']) assert.ok(map.includes(prop));
  assert.ok(!map.includes('onUserLocationChange'));
  assert.ok(map.includes('onRegionChangeComplete')); // Viewport-only, tested in session.test.ts.
  const button = readFileSync('src/components/action-button.tsx', 'utf8');
  assert.ok(button.includes('accessibilityRole="button"')); assert.ok(button.includes('accessibilityState='));
  assert.ok(layout.touch >= 50);
  const panel = readFileSync('src/components/risk-panel.tsx', 'utf8');
  assert.ok(panel.includes('accessibilityLiveRegion="polite"'));
  assert.ok(panel.indexOf('{details &&') < panel.indexOf('Índice histórico:'));
  assert.ok(!panel.includes('allowFontScaling={false}'));
  const screen = readFileSync('src/app/index.tsx', 'utf8');
  const all = [map, panel, screen, readFileSync('src/experience/map-model.ts', 'utf8')].join('\n');
  for (const forbidden of ['AsyncStorage', 'localStorage', 'console.log', 'console.warn', 'watchPositionAsync', 'startLocationUpdatesAsync']) assert.ok(!all.includes(forbidden));
  const provider = readFileSync('src/experience/session-provider.tsx', 'utf8');
  assert.ok(provider.includes("next === 'background'"));
  assert.ok(provider.includes('session.cancelPending()'));
});
