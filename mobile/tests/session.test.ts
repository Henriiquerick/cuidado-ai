import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { createExperienceSession } from '../src/experience/session.ts';
import { consultationCamera, exploringCamera, CAMERA_POLICY } from '../src/experience/map-camera.ts';
import { mapPresentation } from '../src/experience/map-model.ts';
import { createFeedbackSession } from '../src/experience/feedback-session.ts';
import { sendFeedback } from '../src/experience/feedback-client.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';
import type { Assessment } from '../src/risk/contract.ts';
import { RiskClientError } from '../src/risk/client.ts';

const a = { latitude: -23.559, longitude: -46.615 };
const b = { latitude: -23.56, longitude: -46.62 };
function assessment(index = 70): Assessment {
  return { contract_version: '1.0.0', status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: { index, confidence: 'MEDIUM' }, theft: { index, confidence: 'MEDIUM' },
    robbery: { index: null, confidence: 'LOW' }, disclaimer: DISCLAIMER };
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(finish => { resolve = finish; });
  return { promise, resolve };
}

test('session survives Home unsubscribe/remount around Privacy and Details without new DEVICE/API calls', async t => {
  let device = 0, requests = 0;
  const store = createExperienceSession(async () => { requests++; return assessment(); }, async () => {});
  t.after(() => store.release());
  let unsubscribe = store.subscribe(() => {});
  await store.run('DEVICE', async () => { device++; return a; });
  store.toggleDetails();
  const current = store.getSnapshot().current!;
  current.feedback.choose(true); current.feedback.selectReason('MAP_HELPFUL'); current.feedback.changeComment('Texto fictício');
  const saved = store.getSnapshot();
  for (const route of ['Privacidade', 'Detalhes', 'Privacidade']) {
    unsubscribe(); // Screen can be detached or remounted; the root session stays owned.
    unsubscribe = store.subscribe(() => {});
    assert.equal(store.getSnapshot(), saved, route);
    assert.equal(store.getSnapshot().current!.state, current.state);
    assert.equal(store.getSnapshot().current!.feedback.getSnapshot().comment, 'Texto fictício');
  }
  unsubscribe();
  assert.equal(device, 1); assert.equal(requests, 1); assert.equal(store.getSnapshot().details, true);
});

test('pan/zoom preserve point, assessment, feedback and guidance inputs; recenter restores query camera', async t => {
  let queries = 0;
  const store = createExperienceSession(async () => { queries++; return assessment(); }, async () => {});
  t.after(() => store.release());
  await store.run('DEVICE', async () => a);
  const initial = store.getSnapshot(), current = initial.current!;
  const target = consultationCamera(a, 'DEVICE');
  for (const camera of [{ ...target, center: b }, { ...target, zoom: 13 }]) {
    store.setCamera(camera, current.revision, initial.cameraCommand);
    assert.equal(store.getSnapshot().current, current);
    assert.deepEqual(mapPresentation(current.point, current.mode).marker?.coordinate, a);
    assert.equal(store.getSnapshot().exploring, true);
  }
  const savedCamera = store.getSnapshot().camera;
  const unsubscribe = store.subscribe(() => {}); unsubscribe();
  assert.equal(store.getSnapshot().camera, savedCamera);
  store.recenter();
  assert.deepEqual(store.getSnapshot().camera, target);
  assert.equal(store.getSnapshot().exploring, false);
  assert.equal(queries, 1);
  assert.equal(target.zoom, 17.5);
  assert.equal(store.getSnapshot().current, current);
});

test('new query retains prior visible pair during acquisition/transport then replaces both atomically', async t => {
  const result = deferred<Assessment>();
  let calls = 0;
  const store = createExperienceSession(async () => ++calls === 1 ? assessment(30) : result.promise, async () => {});
  t.after(() => store.release());
  await store.run('DEVICE', async () => a);
  const previous = store.getSnapshot().current;
  const location = deferred<typeof b>();
  const run = store.run('DEVICE', () => location.promise);
  assert.equal(store.getSnapshot().current, previous);
  assert.match(store.getSnapshot().notice!, /anteriores/);
  location.resolve(b); await Promise.resolve();
  assert.equal(store.getSnapshot().current, previous); // New point never labels the previous assessment.
  result.resolve(assessment(90)); await run;
  assert.deepEqual(store.getSnapshot().current!.point, b);
  assert.equal(store.getSnapshot().current!.state.assessment.overall!.index, 90);
  assert.notEqual(store.getSnapshot().current!.feedback, previous!.feedback);
  assert.equal(store.getSnapshot().camera, null);
  assert.equal(store.getSnapshot().notice, null);
});

test('failure and cancellation explicitly label prior result; aborted response cannot replace it', async t => {
  let fail = false;
  const store = createExperienceSession(async () => { if (fail) throw new RiskClientError('OFFLINE'); return assessment(); }, async () => {});
  t.after(() => store.release());
  await store.run('DEVICE', async () => a);
  const current = store.getSnapshot().current;
  fail = true; await store.run('DEVICE', async () => b);
  assert.equal(store.getSnapshot().current, current);
  assert.match(store.getSnapshot().notice!, /Exibindo a consulta anterior/);
  const location = deferred<typeof b>();
  const pending = store.run('DEVICE', () => location.promise);
  store.cancelPending(); location.resolve(b); await pending;
  assert.equal(store.getSnapshot().current, current);
  assert.match(store.getSnapshot().notice!, /cancelada/);
  assert.equal(store.getSnapshot().request.kind, 'idle');
});

test('late API result, old camera callback and invalid camera cannot overwrite a newer result', async t => {
  const pending = deferred<Assessment>();
  let calls = 0;
  const store = createExperienceSession(async () => ++calls === 2 ? pending.promise : assessment(calls * 20), async () => {});
  t.after(() => store.release());
  await store.run('DEVICE', async () => a);
  const old = store.getSnapshot();
  const previousRun = store.run('DEVICE', async () => b);
  await Promise.resolve();
  await store.run('DEV', async () => a);
  const latest = store.getSnapshot();
  pending.resolve(assessment(100)); await previousRun;
  assert.equal(store.getSnapshot(), latest);
  store.setCamera(consultationCamera(b, 'DEVICE'), old.current!.revision, old.cameraCommand);
  assert.equal(store.getSnapshot(), latest);
  store.setCamera({ ...consultationCamera(a, 'DEVICE'), zoom: NaN }, latest.current!.revision, latest.cameraCommand);
  assert.equal(store.getSnapshot(), latest);
  store.recenter();
  const centered = store.getSnapshot();
  store.setCamera(consultationCamera(b, 'DEVICE'), latest.current!.revision, latest.cameraCommand);
  assert.equal(store.getSnapshot(), centered);
});

test('new unobserved result replaces old data rather than implying the old index applies there', async t => {
  let first = true;
  const store = createExperienceSession(async () => {
    if (first) { first = false; return assessment(); }
    return { ...assessment(), status: 'CELL_NOT_OBSERVED', overall: null, theft: null, robbery: null };
  }, async () => {});
  t.after(() => store.release());
  await store.run('DEVICE', async () => a);
  await store.run('DEVICE', async () => b);
  assert.deepEqual(store.getSnapshot().current!.point, b);
  assert.equal(store.getSnapshot().current!.state.assessment.overall, null);
  assert.equal(store.getSnapshot().current!.state.kind, 'unavailable');
});

test('a fresh session has no previous point and navigation ownership never uses persistence', async t => {
  const first = createExperienceSession(async () => assessment(), async () => {});
  const fresh = createExperienceSession(async () => assessment(), async () => {});
  t.after(() => { first.release(); fresh.release(); });
  await first.run('DEVICE', async () => a);
  assert.equal(fresh.getSnapshot().current, null);
  assert.equal(fresh.getSnapshot().camera, null);
  const source = ['session.ts', 'session-provider.tsx', 'feedback-session.ts', 'map-camera.ts']
    .map(file => readFileSync(`src/experience/${file}`, 'utf8')).join('\n');
  for (const forbidden of ['AsyncStorage', 'localStorage', 'SQLite', 'setItem(', 'console.', 'watchPosition', 'startLocationUpdates']) assert.ok(!source.includes(forbidden));
  const root = readFileSync('src/app/_layout.tsx', 'utf8');
  assert.ok(root.indexOf('<ExperienceProvider>') < root.indexOf('<Stack'));
  assert.ok(!readFileSync('src/app/index.tsx', 'utf8').includes('session.release()'));
});

test('camera exploration ignores tiny drift but flags distance/zoom, without changing marker', () => {
  const target = consultationCamera(a, 'DEVICE');
  assert.equal(exploringCamera({ ...target, center: { ...a, latitude: a.latitude + 0.00001 } }, a, 'DEVICE'), false);
  assert.equal(exploringCamera({ ...target, center: { ...a, latitude: a.latitude + 0.01 } }, a, 'DEVICE'), true);
  assert.equal(exploringCamera({ ...target, zoom: target.zoom - CAMERA_POLICY.explorationZoomDelta - 0.01 }, a, 'DEVICE'), true);
  assert.deepEqual(target.center, a);
});

test('feedback survives unsubscribe/remount including sending/sent; duplicate taps remain blocked', async t => {
  const transport = deferred<void>(); let count = 0;
  const feedback = createFeedbackSession(async () => { count++; await transport.promise; });
  t.after(() => feedback.cancelPending());
  feedback.choose(true); feedback.selectReason('GUIDANCE_USEFUL'); feedback.changeComment('  Texto fictício  '); feedback.toggleComment();
  let unsubscribe = feedback.subscribe(() => {}); unsubscribe();
  assert.equal(feedback.getSnapshot().reason, 'GUIDANCE_USEFUL');
  const pending = feedback.send(); await feedback.send();
  unsubscribe = feedback.subscribe(() => {}); unsubscribe();
  assert.equal(feedback.getSnapshot().state, 'sending');
  transport.resolve(); await pending;
  assert.equal(feedback.getSnapshot().state, 'sent');
  await feedback.send(); assert.equal(count, 1);
});

test('feedback transport payload remains v2, sends no location/session metadata and preserves null', async t => {
  const payloads: unknown[] = [];
  const feedback = createFeedbackSession((input, signal) => sendFeedback('https://alpha.example', input, 'ASSESSMENT_PARTIAL', '1.0.0', 'android', signal,
    async (_url, options) => { payloads.push(JSON.parse(options!.body as string)); return new Response('{"status":"RECEIVED"}', { status: 201 }); }));
  t.after(() => feedback.cancelPending());
  feedback.choose(false); await feedback.send();
  assert.deepEqual(payloads, [{ helpful: false, reason_code: null, taxonomy_version: 2, comment: null,
    app_version: '1.0.0', platform: 'android', assessment_status: 'ASSESSMENT_PARTIAL' }]);
});
