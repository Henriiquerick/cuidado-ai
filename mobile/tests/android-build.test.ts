/// <reference types="node" />
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const fixtureKey = 'synthetic-native-maps-test-value';
const require = createRequire(import.meta.url);

test('preview is an internal standalone APK with its own environment', () => {
  const profile = JSON.parse(readFileSync('eas.json', 'utf8')).build.preview;
  assert.equal(Object.hasOwn(profile, 'developmentClient'), false);
  assert.equal(profile.distribution, 'internal');
  assert.equal(profile.environment, 'preview');
  assert.equal(profile.android.buildType, 'apk');
  assert.equal(profile.env.EXPO_PUBLIC_APP_ENV, 'preview');
  assert.deepEqual(Object.keys(profile.env), ['EXPO_PUBLIC_APP_ENV']);
});
function expoConfig(type: 'public' | 'introspect', key: string) {
  return spawnSync(process.execPath, ['node_modules/expo/bin/cli', 'config', '--type', type, '--json'], {
    encoding: 'utf8', maxBuffer: 5 * 1024 * 1024,
    env: { ...process.env, EXPO_NO_DOTENV: '1', GOOGLE_MAPS_ANDROID_API_KEY: key },
  });
}

test('Maps key reaches native manifest through the official plugin, exactly once', () => {
  const result = expoConfig('introspect', fixtureKey);
  assert.equal(result.status, 0, 'Expo native configuration failed');
  const config = JSON.parse(result.stdout);
  const app = config._internal.modResults.android.manifest.manifest.application[0];
  const keys = app['meta-data'].filter((item: { $: Record<string, string> }) =>
    item.$['android:name'] === 'com.google.android.geo.API_KEY');
  assert.equal(keys.length, 1);
  assert.equal(keys[0].$['android:value'], fixtureKey);
});

test('public Expo config exposes neither native credential nor plugin credential options', () => {
  const result = expoConfig('public', fixtureKey);
  assert.equal(result.status, 0);
  assert.ok(!result.stdout.includes(fixtureKey));
  assert.ok(!result.stdout.includes('androidGoogleMapsApiKey'));
  const config = JSON.parse(result.stdout);
  assert.equal(config.android.package, 'com.cuidadoai.app');
  assert.equal(config.sdkVersion, '58.0.0');
});

test('Metro public config works without key but Android generation fails clearly', () => {
  assert.equal(expoConfig('public', '').status, 0);
  const native = expoConfig('introspect', '');
  assert.notEqual(native.status, 0);
  assert.ok(native.stderr.includes('GOOGLE_MAPS_ANDROID_API_KEY is required'));
});

test('development profile produces APK with development client and no embedded credential', () => {
  const profile = JSON.parse(readFileSync('eas.json', 'utf8')).build.development;
  assert.equal(profile.developmentClient, true);
  assert.equal(profile.distribution, 'internal');
  assert.equal(profile.environment, 'development');
  assert.equal(profile.android.buildType, 'apk');
  assert.equal(profile.android.credentialsSource, 'remote');
  assert.equal(profile.env, undefined);
  const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
  assert.match(pkg.dependencies.expo, /58\./);
  assert.match(pkg.dependencies['expo-dev-client'], /58\./);
  assert.equal(pkg.dependencies['react-native-maps'], '1.29.11');
});

test('preflight rejects missing credential without revealing supplied values', () => {
  const run = (key: string) => spawnSync(process.execPath, ['scripts/check-android-build.cjs'], {
    encoding: 'utf8', env: { ...process.env, EXPO_NO_DOTENV: '1', GOOGLE_MAPS_ANDROID_API_KEY: key },
  });
  const missing = run('');
  assert.equal(missing.status, 1);
  assert.ok(missing.stderr.includes('GOOGLE_MAPS_ANDROID_API_KEY is missing'));
  const configured = run(fixtureKey);
  assert.equal(configured.status, 0);
  assert.ok(!configured.stdout.includes(fixtureKey));
  assert.ok(!configured.stderr.includes(fixtureKey));
});

test('EAS archive excludes credentials, native output and data pipeline from the monorepo', () => {
  const ignore = require('ignore')().add(readFileSync('../.easignore', 'utf8'));
  for (const path of ['mobile/.env.local', 'mobile/.env', 'mobile/credentials.json', 'mobile/signing/dev.jks',
    'mobile/android/app/src/main/AndroidManifest.xml', 'mobile/Expo-Go-57.0.9.apk',
    'data-pipeline/data/raw/ssp/2026/source.xlsx', 'data-pipeline/data/processed/events.parquet',
    'data-pipeline/local/database.env', 'mobile/node_modules/package/index.js']) {
    assert.equal(ignore.ignores(path), true, path);
  }
  // EAS fs.cp checks the directory itself before walking its children.
  for (const path of ['mobile', 'mobile/package.json', 'mobile/package-lock.json', 'mobile/app.json', 'mobile/eas.json',
    'mobile/plugins/with-android-maps.cjs', 'mobile/src/app/index.tsx', 'mobile/assets/images/icon.png']) {
    assert.equal(ignore.ignores(path), false, path);
  }
});
