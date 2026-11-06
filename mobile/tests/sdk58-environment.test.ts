import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { isIP } from 'node:net';
import { fetchAssessment } from '../src/risk/client.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';

// Execute the actual build guard with synthetic config; no dotenv, network,
// Maps key or database credential is read from the workstation.
function guard(env: Record<string, string | undefined>) {
  const output: string[] = [];
  const processFixture = { env: { GOOGLE_MAPS_ANDROID_API_KEY: 'synthetic-key-never-print', ...env },
    cwd: () => 'synthetic-project', exitCode: 0 };
  const dependencies: Record<string, unknown> = {
    '@expo/env': { load() {} }, 'expo/config': { getConfig: () => ({ exp: { android: { package: 'com.cuidadoai.app' } } }) },
    'expo/package.json': { version: '58.0.23' }, 'node:net': { isIP },
    '../eas.json': { build: { development: { developmentClient: true } } },
  };
  new Function('require', 'process', 'console', 'URL', readFileSync('scripts/check-android-build.cjs', 'utf8'))(
    (name: string) => { if (!(name in dependencies)) throw new Error('Unexpected guard dependency'); return dependencies[name]; },
    processFixture, { log: (value: string) => output.push(value), error: (value: string) => output.push(value) }, URL);
  assert.ok(!output.join('\n').includes('synthetic-key-never-print'));
  return { exitCode: processFixture.exitCode, output };
}

test('Preview build guard follows its explicit app environment independently of NODE_ENV', () => {
  for (const NODE_ENV of ['development', 'production', 'test', 'preview']) {
    const good = guard({ NODE_ENV, EAS_BUILD_PROFILE: 'preview', EXPO_PUBLIC_APP_ENV: 'preview',
      EXPO_PUBLIC_RISK_API_URL: 'https://alpha.example' });
    assert.equal(good.exitCode, 0);
    assert.equal(guard({ NODE_ENV, EAS_BUILD_PROFILE: 'preview', EXPO_PUBLIC_RISK_API_URL: 'https://alpha.example' }).exitCode, 1);
  }
});

test('Preview guard rejects local endpoints and credential-bearing URLs without reflecting values', () => {
  for (const url of [undefined, 'http://alpha.example', 'https://localhost', 'https://localhost.', 'https://api.localhost',
    'https://host.local', 'https://host.internal', 'https://host.lan', 'https://127.0.0.1', 'https://127.1',
    'https://2130706433', 'https://10.0.0.5', 'https://192.168.1.5', 'https://172.16.1.5', 'https://[::1]',
    'https://[::ffff:127.0.0.1]', 'https://[fd00::1]', 'https://name:secret@alpha.example',
    'https://alpha.example/path', 'https://alpha.example?token=secret', 'https://alpha.example#token=secret']) {
    const result = guard({ EXPO_PUBLIC_APP_ENV: 'preview', EXPO_PUBLIC_RISK_API_URL: url });
    assert.equal(result.exitCode, 1);
    if (url) assert.ok(!result.output.join('\n').includes(url));
  }
});

test('runtime Preview uses POST JSON with no identity regardless of development/test/production NODE_ENV', async () => {
  // Intentionally cover a non-standard NODE_ENV without weakening production types.
  const environment = process.env as Record<string, string | undefined>;
  const oldMode = environment.EXPO_PUBLIC_APP_ENV, oldNode = environment.NODE_ENV;
  try {
    environment.EXPO_PUBLIC_APP_ENV = 'preview';
    for (const nodeMode of ['development', 'production', 'test', 'preview']) {
      environment.NODE_ENV = nodeMode;
      let count = 0;
      const point = { latitude: -23.559, longitude: -46.615 };
      await fetchAssessment('https://alpha.example', point, undefined, async (url, options) => {
        count++;
        assert.equal(url, 'https://alpha.example/v1/risk/location');
        assert.equal(options?.method, 'POST');
        assert.deepEqual(JSON.parse(options?.body as string), point);
        assert.equal(options?.credentials, 'omit');
        assert.deepEqual(options?.headers, { Accept: 'application/json', 'Content-Type': 'application/json' });
        return new Response(JSON.stringify({ contract_version: '1.0.0', status: 'NO_ACTIVE_SNAPSHOT',
          reference: { start: null, end: null }, overall: null, theft: null, robbery: null, disclaimer: DISCLAIMER }), { status: 503 });
      });
      assert.equal(count, 1);
    }
  } finally {
    if (oldMode === undefined) delete environment.EXPO_PUBLIC_APP_ENV; else environment.EXPO_PUBLIC_APP_ENV = oldMode;
    if (oldNode === undefined) delete environment.NODE_ENV; else environment.NODE_ENV = oldNode;
  }
});
