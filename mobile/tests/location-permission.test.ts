import assert from 'node:assert/strict';
import test from 'node:test';
import { locateDevice } from '../src/risk/device-location.ts';

test('granted foreground permission reads position without requesting permission again', async () => {
  let requests = 0;
  const point = { latitude: -23.55, longitude: -46.63 };
  assert.deepEqual(await locateDevice({
    hasPermission: async () => true,
    requestPermission: async () => { requests++; return true; },
    currentPosition: async () => point,
  }), point);
  assert.equal(requests, 0);
});

test('missing permission is requested before position; cancellation during check stops both', async () => {
  const calls: string[] = [];
  const abort = new AbortController();
  const provider = {
    hasPermission: async () => false,
    requestPermission: async () => { calls.push('permission'); return true; },
    currentPosition: async () => { calls.push('position'); return { latitude: 0, longitude: 0 }; },
  };
  await locateDevice(provider);
  assert.deepEqual(calls, ['permission', 'position']);
  calls.length = 0;
  await assert.rejects(locateDevice({ ...provider,
    hasPermission: async () => { abort.abort(); return true; },
  }, abort.signal));
  assert.deepEqual(calls, []);
});
