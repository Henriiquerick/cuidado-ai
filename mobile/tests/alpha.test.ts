import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fetchAssessment } from '../src/risk/client.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';
import { onboardingSeen, dismissOnboarding, ONBOARDING_KEY } from '../src/experience/onboarding.ts';

test('first open shows onboarding, dismissal survives reopening and only stores the seen flag', async () => {
  const values = new Map<string, string>();
  const store = { getItem: async (key: string) => values.get(key) ?? null,
    setItem: async (key: string, value: string) => { values.set(key, value); } };
  assert.equal(await onboardingSeen(store), false);
  await dismissOnboarding(store);
  assert.equal(await onboardingSeen(store), true);
  assert.deepEqual([...values], [[ONBOARDING_KEY, 'seen']]);
  assert.equal(await onboardingSeen({ ...store, getItem: async () => { throw new Error(); } }), false);
});

test('preview posts coordinates only in JSON and refuses HTTP before transport', async () => {
  const old = process.env.EXPO_PUBLIC_APP_ENV;
  process.env.EXPO_PUBLIC_APP_ENV = 'preview';
  try {
    let requests = 0;
    const transport: typeof fetch = async (url, options) => {
      requests++;
      assert.equal(url, 'https://alpha.example/v1/risk/location');
      assert.equal(options?.method, 'POST');
      assert.deepEqual(JSON.parse(options?.body as string), { latitude: -23.559, longitude: -46.615 });
      return new Response(JSON.stringify({ contract_version: '1.0.0', status: 'NO_ACTIVE_SNAPSHOT',
        reference: { start: null, end: null }, overall: null, theft: null, robbery: null, disclaimer: DISCLAIMER }), { status: 503 });
    };
    const point = { latitude: -23.559, longitude: -46.615 };
    await assert.rejects(fetchAssessment('http://alpha.example', point, undefined, transport));
    assert.equal(requests, 0);
    const result = await fetchAssessment('https://alpha.example', point, undefined, transport);
    assert.equal(result.overall, null);
    assert.equal(requests, 1);
  } finally {
    if (old === undefined) delete process.env.EXPO_PUBLIC_APP_ENV;
    else process.env.EXPO_PUBLIC_APP_ENV = old;
  }
});
