// Exercise the application link bridge with real controller/domain code and fake
// Linking/AppState. This does not simulate the native navigator or an Android OS.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { createAccountController } from '../src/account/controller.ts';
import type { AccountPort } from '../src/account/controller.ts';
import { callbackCode } from '../src/account/domain.ts';
import { createExperienceSession } from '../src/experience/session.ts';
import { consultationCamera, CAMERA_POLICY } from '../src/experience/map-camera.ts';
import { mapPresentation } from '../src/experience/map-model.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';
import * as tokens from '../src/design/tokens.ts';

const require = createRequire(import.meta.url);
const ts = require('typescript') as typeof import('typescript');
type Controller = ReturnType<typeof createAccountController>;
function evaluate(file: string, dependencies: Record<string, unknown> = {}) {
  const module = { exports: {} as Record<string, unknown> };
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: {
    jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText;
  new Function('module', 'exports', 'require', '__DEV__', code)(module, module.exports, (name: string) => {
    if (!(name in dependencies)) throw new Error(`Unexpected test dependency: ${name}`);
    return dependencies[name];
  }, false);
  return module.exports;
}
const rewrite = evaluate('src/app/+native-intent.tsx').redirectSystemPath as
  (input: { path: string; initial: boolean }) => string;

function linkFixture(initialURL: string | null) {
  const user = { id: 'synthetic-account', email: 'tester@example.test', verified: true };
  const exchanges: string[] = [], calls: string[] = [];
  const effects: (() => (() => void) | void)[] = [];
  let listener: ((event: { url: string }) => void) | undefined;
  let controller!: Controller;
  const port: AccountPort = {
    restore: async () => { calls.push('restore'); return null; },
    signup: async () => {}, login: async () => user, resend: async () => {}, recover: async () => {},
    exchange: async code => { exchanges.push(code); return user; },
    google: async () => null, password: async () => {}, logout: async () => {},
    profile: async () => ({ age_range: '25-34', cep_prefix: null }),
    saveProfile: async () => {}, deleteAccount: async () => {},
  };
  const provider = evaluate('src/account/provider.tsx', {
    react: {
      createContext: () => ({ Provider: 'ContextProvider' }),
      useState: (create: () => Controller) => { controller = create(); return [controller]; },
      useEffect: (effect: () => (() => void) | void) => { effects.push(effect); },
    },
    'react/jsx-runtime': { jsx: (type: unknown, props: unknown) => ({ type, props }) },
    'react-native': { AppState: { currentState: 'active',
      addEventListener: () => ({ remove: () => { calls.push('removeAppState'); } }) } },
    'expo-linking': {
      getInitialURL: async () => { calls.push('getInitialURL'); return initialURL; },
      addEventListener: (_: string, value: typeof listener) => {
        listener = value; return { remove: () => { listener = undefined; calls.push('removeLinking'); } };
      },
    },
    './controller': { createAccountController }, './adapter': { accountAdapter: () => port },
    './supabase': { accountConfigured: true, supabase: { auth: {
      onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => { calls.push('unsubscribeAuth'); } } } }),
      startAutoRefresh: () => { calls.push('startAutoRefresh'); },
      stopAutoRefresh: () => { calls.push('stopAutoRefresh'); },
    } } },
    '../alerts/runtime': { clearMonitoring: async () => {} },
  }).AccountProvider as (props: { children: null }) => unknown;
  provider({ children: null });
  const cleanup = effects[0]();
  return { controller, exchanges, calls, emit: (url: string) => listener?.({ url }), cleanup };
}
async function settle() { await new Promise<void>(resolve => setImmediate(resolve)); }

test('Auth cold and warm links use the original code while native route state contains no credential', async () => {
  const code = 'synthetic_code_0123456789';
  const url = `cuidadoai://auth/callback?code=${code}&sb_flow_id=flow_123456`;
  for (const initial of [true, false]) {
    assert.equal(rewrite({ path: url, initial }), '/auth/callback');
    assert.equal(callbackCode(url), code);
    const f = linkFixture(initial ? url : null);
    try {
      await settle();
      if (!initial) { f.emit(url); await settle(); }
      assert.deepEqual(f.exchanges, [code]);
      assert.equal(f.controller.getSnapshot().stage, 'ready');
      assert.ok(f.calls.indexOf('restore') < f.calls.indexOf('getInitialURL'));
      assert.ok(!JSON.stringify(f.controller.getSnapshot()).includes(code));
    } finally { f.cleanup?.(); }
    assert.ok(f.calls.includes('removeLinking'));
    assert.ok(f.calls.includes('unsubscribeAuth'));
    assert.equal(f.calls.at(-1), 'stopAutoRefresh');
  }
});

test('malformed links never exchange a code in either app launch mode', async () => {
  const invalid = [
    'cuidadoai://auth/callback?code=short',
    'cuidadoai://auth/callback?code=synthetic_code_123&code=second_code_123',
    'cuidadoai://auth/callback?code=synthetic_code_123#access_token=not-a-token',
    'cuidadoai://auth/callback?code=%E0%A4%A',
    'cuidadoai://auth/callback?code=' + 'a'.repeat(2049),
    'cuidadoai://auth/callback-other?code=synthetic_code_123',
    'cuidadoai://auth/callback?code=synthetic_code_123&sb_flow_id=bad',
    'https://untrusted.example/auth/callback?code=synthetic_code_123',
  ];
  for (const url of invalid) for (const initial of [true, false]) {
    const route = rewrite({ path: url, initial });
    assert.ok(route === '/' || route === '/auth/callback');
    assert.ok(!route.includes('?') && !route.includes('#'));
    const f = linkFixture(initial ? url : null);
    try {
      await settle();
      if (!initial) { f.emit(url); await settle(); }
      assert.deepEqual(f.exchanges, []);
      assert.equal(f.controller.getSnapshot().user, null);
    } finally { f.cleanup?.(); }
  }
});

test('native intent fails closed on arbitrary input and keeps approved local routes', () => {
  for (const initial of [true, false]) {
    for (const path of ['/', '/account', '/alerts', '/privacy', '/alert-context']) {
      assert.equal(rewrite({ path, initial }), path);
    }
    for (const path of ['//untrusted.example', 'javascript:alert(1)', '/privacy?code=secret', '\\account', '\u0000']) {
      assert.equal(rewrite({ path, initial }), '/');
    }
    assert.equal(rewrite({ path: undefined as unknown as string, initial }), '/');
  }
});

test('callback route reuses Account without passing URL parameters into the screen', () => {
  const account = () => 'synthetic-account-screen';
  const route = evaluate('src/app/auth/callback.tsx', { '../account': { __esModule: true, default: account } });
  assert.equal(route.default, account);
});

test('Map component remount restores the session viewport and marker without querying again', async t => {
  type Element = { type: unknown; props: Record<string, unknown> };
  const jsx = (type: unknown, props: Record<string, unknown>): Element => ({ type, props });
  const mapType = Symbol('native-map'), markerType = Symbol('native-marker');
  const Map = evaluate('src/components/region-map.tsx', {
    react: { useRef: (value: unknown) => ({ current: value }), useState: (value: unknown) => [value, () => {}], useEffect: () => {} },
    'react/jsx-runtime': { jsx, jsxs: jsx },
    'expo-constants': { __esModule: true, default: {} },
    'react-native': { View: 'View', Text: 'Text', Platform: { OS: 'android' },
      useWindowDimensions: () => ({ width: 400, height: 800 }),
      StyleSheet: { create: (value: unknown) => value, absoluteFill: {} } },
    'react-native-maps': { __esModule: true, default: mapType, Marker: markerType },
    '@/experience/map-model': { mapPresentation }, '@/experience/map-camera': { consultationCamera, CAMERA_POLICY },
    '@/design/tokens': tokens, './action-button': { __esModule: true, default: 'Button' },
    './map-controls': { ExplorationNotice: 'Notice', RecenterButton: 'Recenter' },
  }).default as (props: Record<string, unknown>) => Element;
  const find = (node: unknown, type: unknown): Element | undefined => {
    if (!node || typeof node !== 'object') return undefined;
    if (Array.isArray(node)) return node.map(child => find(child, type)).find(Boolean);
    const element = node as Element;
    return element.type === type ? element : find(element.props?.children, type);
  };
  let requests = 0;
  const session = createExperienceSession(async () => {
    requests++;
    return { contract_version: '1.0.0', status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
      overall: { index: 70, confidence: 'MEDIUM' }, theft: { index: 70, confidence: 'MEDIUM' },
      robbery: { index: null, confidence: 'LOW' }, disclaimer: DISCLAIMER };
  }, async () => {});
  t.after(() => session.release());
  const point = { latitude: -23.559, longitude: -46.615 };
  await session.run('DEVICE', async () => point);
  const initial = session.getSnapshot();
  const viewport = { ...consultationCamera(point, 'DEVICE'), zoom: 14, heading: 45 };
  session.setCamera(viewport, initial.current!.revision, initial.cameraCommand);
  const saved = session.getSnapshot();
  // Render two separate screen instances, as navigation may remount Home. Native
  // view is stubbed; this verifies application props/state, not Google tile loading.
  for (const route of ['privacy', 'details']) {
    const screen = Map({ point, mode: 'DEVICE', camera: saved.camera, revision: saved.current!.revision,
      command: saved.cameraCommand, exploring: saved.exploring, onRecenter: session.recenter,
      onCameraChange: session.setCamera, onInteractionChange() {} });
    const map = find(screen, mapType)!, marker = find(screen, markerType)!;
    assert.deepEqual(map.props.initialCamera, viewport, route);
    assert.equal(map.props.initialRegion, undefined);
    assert.deepEqual(marker.props.coordinate, point);
    for (const prop of ['scrollEnabled', 'zoomEnabled', 'zoomControlEnabled', 'zoomTapEnabled', 'rotateEnabled']) {
      assert.equal(map.props[prop], true);
    }
    for (const prop of ['showsUserLocation', 'showsMyLocationButton', 'followsUserLocation']) assert.equal(map.props[prop], false);
    assert.equal(session.getSnapshot(), saved);
  }
  assert.equal(requests, 1);
  session.recenter();
  assert.deepEqual(session.getSnapshot().camera, consultationCamera(point, 'DEVICE'));
  assert.equal(session.getSnapshot().current, saved.current);
});
