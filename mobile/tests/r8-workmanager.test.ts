import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const require = createRequire(import.meta.url);
const rules = [
  '-keep class * extends androidx.room.RoomDatabase { <init>(); }',
  '-keep class * extends androidx.work.InputMerger { <init>(); }',
];

// Keep until the shipped WorkManager/Room constructor rules are verified fixed.
test('release retains reflective constructors through the official Expo plugin', () => {
  const app = JSON.parse(readFileSync('app.json', 'utf8')).expo;
  const plugin = app.plugins.find((entry: unknown) => Array.isArray(entry) && entry[0] === 'expo-build-properties');
  assert.ok(plugin, 'The declarative R8 workaround must remain registered');
  assert.deepEqual(plugin[1].android.extraProguardRules.split('\n'), rules);
  const { updateAndroidProguardRules } = require('../node_modules/expo-build-properties/build/android.js');
  const generated = updateAndroidProguardRules('# Existing rules\n', plugin[1].android.extraProguardRules, 'append');
  for (const rule of rules) assert.ok(generated.includes(rule));
  assert.ok(generated.includes('# Existing rules'));
  assert.equal(generated.split('\n').filter((line: string) => line.startsWith('-keep ')).length, 2);
  assert.ok(!generated.includes('-keep class **'));
});

test('release minification remains enabled by the registered config plugin', async () => {
  const app = JSON.parse(readFileSync('app.json', 'utf8')).expo;
  assert.ok(app.plugins.includes('./plugins/with-release-r8.cjs'));
  const config = require('../plugins/with-release-r8.cjs')({ name: 'fixture', slug: 'fixture' });
  const result = await config.mods.android.gradleProperties({
    modResults: [{ type: 'property', key: 'android.enableMinifyInReleaseBuilds', value: 'false' }],
    modRequest: { nextMod: async (value: unknown) => value },
  });
  assert.deepEqual(result.modResults, [{ type: 'property', key: 'android.enableMinifyInReleaseBuilds', value: 'true' }]);
});
