/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { DISCLAIMER, parseAssessment } from '../src/risk/contract.ts';
import type { Assessment } from '../src/risk/contract.ts';
import { apiBaseUrl, devCoordinates, fetchAssessment, RiskClientError, validCoordinates } from '../src/risk/client.ts';
import { assessmentState, createQueryController } from '../src/risk/controller.ts';
import type { QueryState } from '../src/risk/controller.ts';
import { locateDevice } from '../src/risk/device-location.ts';
import { dateLabel, indexLabel } from '../src/risk/presentation.ts';

function available(): Assessment {
  return { contract_version: '1.0.0', status: 'ASSESSMENT_AVAILABLE', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index: 0, confidence: 'MEDIUM' }, theft: { index: 37, confidence: 'MEDIUM' },
    robbery: { index: 100, confidence: 'MEDIUM' }, disclaimer: DISCLAIMER };
}
function partial(): Assessment {
  return { ...available(), status: 'ASSESSMENT_PARTIAL', theft: { index: null, confidence: 'LOW' } };
}
function absent(status: 'CELL_NOT_OBSERVED' | 'NO_ACTIVE_SNAPSHOT' | 'INVALID_LOCATION'): Assessment {
  return { ...available(), status, reference: status === 'CELL_NOT_OBSERVED' ? available().reference : { start: null, end: null },
    overall: null, theft: null, robbery: null };
}
const response = (body: unknown, status = 200): typeof fetch => async () => new Response(JSON.stringify(body), { status });
const point = { latitude: -23.559, longitude: -46.615 }; // Synthetic point, never SSP data.

test('parses available, partial and all-null while preserving zero and null distinctly', () => {
  assert.deepEqual(parseAssessment(available()), available());
  const parsed = parseAssessment(partial());
  assert.equal(parsed.theft?.index, null);
  assert.equal(parsed.overall?.index, 0);
  assert.equal(assessmentState(parsed).kind, 'success');
  const allNull = parseAssessment({ ...partial(), overall: { index: null, confidence: 'LOW' }, robbery: { index: null, confidence: 'LOW' } });
  assert.equal(assessmentState(allNull).kind, 'unavailable');
  assert.equal(indexLabel(allNull.overall), 'Dados insuficientes nesta categoria');
  assert.equal(indexLabel(parsed.overall), '0');
});

test('all missing-data domain states are explicit, never a safety claim', () => {
  for (const status of ['CELL_NOT_OBSERVED', 'NO_ACTIVE_SNAPSHOT', 'INVALID_LOCATION'] as const) {
    const state = assessmentState(parseAssessment(absent(status)));
    assert.equal(state.kind, status === 'INVALID_LOCATION' ? 'error' : 'unavailable');
  }
  const state = assessmentState(absent('CELL_NOT_OBSERVED'));
  assert.ok('message' in state);
  assert.equal(state.message, 'Ainda não temos dados suficientes para avaliar esta região.');
});

test('rejects malformed responses, metadata leaks and inconsistent confidence/status/date pairs', () => {
  const bad: unknown[] = [null, {}, [], { ...available(), overall: { index: null, confidence: 'MEDIUM' } },
    { ...available(), overall: { index: 40, confidence: 'HIGH' } }, { ...available(), status: 'ASSESSMENT_PARTIAL' },
    { ...available(), reference: { start: '2026-02-30', end: '2026-08-31' } },
    { ...available(), reference: { start: '2027-01-01', end: '2026-08-31' } },
    { ...available(), contract_version: '2.0.0' }, { ...available(), disclaimer: '' }];
  for (const index of [NaN, Infinity, -1, 101, false, '40']) bad.push({ ...available(), overall: { index, confidence: 'MEDIUM' } });
  for (const key of ['h3_cell', 'h3_resolution', 'snapshot_id', 'model_version', 'data_version', 'latitude']) {
    bad.push({ ...available(), [key]: 'private' });
  }
  bad.push({ ...available(), theft: { ...available().theft, reasons: ['PRIVATE_REASON'] } });
  for (const value of bad) assert.throws(() => parseAssessment(value));
});

test('public schema matches exact mobile allowlist and contains no spatial/engine metadata', () => {
  const schemaText = readFileSync(resolve('../contracts/mobile-risk-assessment.v1.schema.json'), 'utf8');
  const schema = JSON.parse(schemaText);
  assert.deepEqual(Object.keys(schema.properties).sort(), Object.keys(available()).sort());
  assert.equal(schema.additionalProperties, false);
  assert.equal(schema.properties.disclaimer.const, DISCLAIMER);
  for (const forbidden of ['h3_cell', 'h3_resolution', 'snapshot_id', 'model_version', 'data_version', 'reasons']) assert.ok(!schemaText.includes(forbidden));
});

test('configurable URL; credentials and malformed configuration are rejected', () => {
  assert.equal(apiBaseUrl('http://dev-api.example:8181/'), 'http://dev-api.example:8181');
  for (const url of [undefined, '', 'bad', 'ftp://host', 'http://user:secret@host', 'http://host/path', 'http://host?secret=value']) {
    assert.throws(() => apiBaseUrl(url), RiskClientError);
  }
  assert.deepEqual(devCoordinates('-23.559', '-46.615'), point);
  for (const lat of [undefined, '', ' ', 'NaN', '91']) assert.throws(() => devCoordinates(lat, '0'));
});

test('client requests only coordinates through the configured URL and preserves domain statuses', async () => {
  let called = '';
  let options: RequestInit | undefined;
  const transport: typeof fetch = async (input, init) => { called = String(input); options = init; return new Response(JSON.stringify(available())); };
  assert.deepEqual(await fetchAssessment('http://dev-api.example:8181', point, undefined, transport), available());
  assert.equal(called, 'http://dev-api.example:8181/v1/risk/location?lat=-23.559&lon=-46.615');
  assert.equal(options?.method, 'GET'); assert.equal(options?.credentials, 'omit');
  assert.equal(options?.cache, 'no-store'); assert.equal(options?.redirect, 'error');
  for (const [status, http] of [['CELL_NOT_OBSERVED', 200], ['NO_ACTIVE_SNAPSHOT', 503], ['INVALID_LOCATION', 400]] as const) {
    assert.equal((await fetchAssessment('http://dev-api.example', point, undefined, response(absent(status), http))).status, status);
  }
});

test('offline, malformed JSON, malformed contract, HTTP mismatch and infrastructure errors fail closed', async () => {
  const offline: typeof fetch = async () => { throw new Error('private URL lat=-23.559'); };
  const malformed: typeof fetch = async () => new Response('not-json');
  for (const [transport, code] of [[offline, 'OFFLINE'], [malformed, 'MALFORMED_RESPONSE'],
    [response({}), 'MALFORMED_RESPONSE'], [response(available(), 503), 'MALFORMED_RESPONSE'],
    [response({ error: { code: 'SERVICE_UNAVAILABLE' } }, 503), 'SERVICE_UNAVAILABLE']] as const) {
    await assert.rejects(fetchAssessment('http://dev-api.example', point, undefined, transport),
      (error: unknown) => error instanceof RiskClientError && error.message === code);
  }
});

test('coordinate limits and non-numeric input', () => {
  for (const latitude of [-90, 90]) for (const longitude of [-180, 180]) assert.ok(validCoordinates({ latitude, longitude }));
  for (const latitude of [NaN, Infinity, 90.1, -90.1, true, '0']) assert.ok(!validCoordinates({ latitude, longitude: 0 } as never));
  assert.ok(!validCoordinates({ latitude: 0, longitude: 181 }));
});

test('invalid coordinates never make a network request', async () => {
  let calls = 0;
  await assert.rejects(fetchAssessment('http://dev-api.example', { latitude: NaN, longitude: 0 }, undefined,
    async () => { calls++; return new Response(); }));
  assert.equal(calls, 0);
});

test('loading precedes success; stale results and cancellation cannot repopulate the screen', async () => {
  const states: QueryState[] = [];
  let finish!: (value: Assessment) => void;
  const controller = createQueryController(state => states.push(state), () => new Promise(resolve => { finish = resolve; }));
  assert.equal(states.length, 0); // idle screen performs no automatic request.
  const pending = controller.run(async () => point);
  assert.deepEqual(states, [{ kind: 'loading' }]);
  await Promise.resolve(); finish(available()); await pending;
  assert.equal(states.at(-1)?.kind, 'success');
  const cancelled = controller.run(async () => point);
  await Promise.resolve(); controller.cancel(); finish(available()); await cancelled;
  assert.equal(states.at(-1)?.kind, 'loading'); // UI resets to idle when cancelling.
});

test('superseded location acquisition never sends coordinates', async () => {
  const states: QueryState[] = [];
  let oldLocation!: (value: typeof point) => void;
  let calls = 0;
  const controller = createQueryController(state => states.push(state), async () => { calls++; return available(); });
  const older = controller.run(() => new Promise(resolve => { oldLocation = resolve; }));
  await controller.run(async () => point);
  oldLocation(point); await older;
  assert.equal(calls, 1);
  assert.deepEqual(states.map(state => state.kind), ['loading', 'loading', 'success']);
});

test('device permission is requested first; denial never reads location', async () => {
  let positions = 0;
  await assert.rejects(locateDevice({ requestPermission: async () => false,
    currentPosition: async () => { positions++; return point; } }), { message: 'LOCATION_PERMISSION' });
  assert.equal(positions, 0);
  const order: string[] = [];
  assert.deepEqual(await locateDevice({ requestPermission: async () => { order.push('permission'); return true; },
    currentPosition: async () => { order.push('position'); return point; } }), point);
  assert.deepEqual(order, ['permission', 'position']);
});

test('errors never reflect provider messages or coordinates; timeouts abort fetch', async () => {
  const states: QueryState[] = [];
  const controller = createQueryController(state => states.push(state), async () => { throw new Error('secret=-23.559'); });
  await controller.run(async () => point);
  assert.equal(states.at(-1)?.kind, 'error');
  assert.ok(!JSON.stringify(states).includes('-23.559'));
  const waiting: typeof fetch = async (_, init) => new Promise((_, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new Error('aborted')), { once: true });
  });
  await assert.rejects(fetchAssessment('http://dev-api.example', point, undefined, waiting, 5), { message: 'OFFLINE' });
});

test('background cancellation during permission prompt prevents position acquisition', async () => {
  const request = new AbortController();
  let positions = 0;
  await assert.rejects(locateDevice({ requestPermission: async () => { request.abort(); return true; },
    currentPosition: async () => { positions++; return point; } }, request.signal));
  assert.equal(positions, 0);
});

test('dates avoid timezone shifts and disclaimer is shown without percentage formatting', () => {
  assert.equal(dateLabel('2026-08-31'), '31/08/2026');
  assert.equal(indexLabel({ index: 85.496, confidence: 'MEDIUM' }), '85,5');
  assert.ok(!indexLabel(available().robbery).includes('%'));
});

test('runtime source has no database credentials, spatial conversion, logging or location persistence', () => {
  const files = readdirSync(resolve('src/risk')).filter(name => name.endsWith('.ts'));
  const code = files.map(name => readFileSync(resolve('src/risk', name), 'utf8')).join('\n')
    + readFileSync(resolve('src/app/index.tsx'), 'utf8') + readFileSync(resolve('src/experience/session-provider.tsx'), 'utf8');
  for (const forbidden of ['RISK_DATABASE_URL', 'RISK_READER_DATABASE_URL', 'postgresql://', 'service_role',
    'h3_cell', 'latlng_to_cell', 'console.log', 'AsyncStorage', 'localStorage', 'watchPositionAsync', 'requestBackgroundPermissionsAsync']) {
    assert.ok(!code.includes(forbidden), forbidden);
  }
  assert.ok(code.includes('process.env.EXPO_PUBLIC_RISK_API_URL'));
  assert.ok(!code.includes('127.0.0.1'));
  const config = JSON.parse(readFileSync(resolve('app.json'), 'utf8'));
  const location = config.expo.plugins.find((p: unknown) => Array.isArray(p) && p[0] === 'expo-location')[1];
  // Native capability is opt-in in Sprint 2.9; manual query still has no background call.
  assert.equal(location.isIosBackgroundLocationEnabled, true);
  assert.equal(location.isAndroidBackgroundLocationEnabled, true);
});
