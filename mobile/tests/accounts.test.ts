import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accountError, callbackCode, callbackFlowId, profileInput, AUTH_REDIRECT } from '../src/account/domain.ts';
import { installPkceCrypto } from '../src/account/pkce-crypto.ts';
import { createHash, randomFillSync } from 'node:crypto';
import { createAccountController } from '../src/account/controller.ts';
import type { AccountPort } from '../src/account/controller.ts';
import type { AccountUser, Profile } from '../src/account/domain.ts';
import { chunkedStorage } from '../src/account/secure-storage.ts';

const user: AccountUser = { id: 'artificial-user', email: 'person@example.test', verified: true };

test('existing unconfirmed email can resend explicitly with cooldown and no signup', async () => {
  const f=fixture();
  f.port.login=async()=>{throw {code:'email_not_confirmed'};};
  await f.controller.login(user.email,'artificial-password');
  assert.equal(f.controller.getSnapshot().stage,'confirm');
  assert.equal(f.calls.length,0);
  await f.controller.resend(); await f.controller.resend();
  assert.equal(f.calls.filter(call=>call.startsWith('resend:')).length,1);
  assert.match(f.controller.getSnapshot().message,/60 segundos/);
});
test('failed code exchange offers password login without asserting unverified confirmation', async () => {
  const f=fixture();f.port.exchange=async()=>{throw new Error('private-detail');};
  await f.controller.callback(`${AUTH_REDIRECT}?code=artificial-code-123`);
  assert.equal(f.controller.getSnapshot().stage,'signed_out');
  assert.match(f.controller.getSnapshot().message,/entre com sua senha/);
  assert.ok(!f.controller.getSnapshot().message.includes('private-detail'));
  await f.controller.login(user.email,'artificial-password');
  assert.equal(f.controller.getSnapshot().stage,'profile');
});
function fixture() {
  let profile: Profile | null = null, recovered = '', cleared = 0, signedOut = 0;
  const calls: string[] = [];
  const port: AccountPort = {
    async restore() { return user; }, async signup(email) { calls.push(`signup:${email}`); },
    async login() { return user; }, async resend(email) { calls.push(`resend:${email}`); },
    async recover(email) { recovered = email; }, async exchange() { return user; }, async google() { return user; },
    async password() { calls.push('password'); }, async logout() { signedOut++; },
    async profile() { return profile; }, async saveProfile(_, input) { profile = input; },
    async deleteAccount(confirmation) { calls.push(confirmation); },
  };
  const controller = createAccountController(port, async () => { cleared++; });
  return { port, controller, calls, get profile() { return profile; }, get recovered() { return recovered; }, get cleared() { return cleared; }, get signedOut() { return signedOut; } };
}
test('signup, resend and mistyped email remain unverified until a valid confirmation session', async () => {
  const f = fixture(); await f.controller.signup(' PERSON@example.test ', 'artificial-password');
  assert.equal(f.controller.getSnapshot().stage, 'confirm'); assert.equal(f.controller.getSnapshot().user, null);
  await f.controller.save('18-24', '12345-678'); assert.equal(f.profile, null);
  await f.controller.resend(); assert.ok(f.calls.includes('resend:person@example.test'));
  f.controller.changeEmail(); assert.equal(f.controller.getSnapshot().stage, 'signed_out');
  await f.controller.callback(`${AUTH_REDIRECT}?code=artificial-code-123`);
  assert.equal(f.controller.getSnapshot().stage, 'profile');
  await f.controller.save('25-34', '12345-678'); assert.deepEqual(f.profile, { age_range: '25-34', cep_prefix: '123' });
  assert.equal(f.controller.getSnapshot().stage, 'ready');
});
test('PKCE native bridge requires SHA-256, strong random source and retains provider flow id', async () => {
  const target: Record<string,unknown> = {};
  installPkceCrypto(target, { random: array => randomFillSync(array), sha256: async data => {
    const bytes = ArrayBuffer.isView(data) ? Buffer.from(data.buffer, data.byteOffset, data.byteLength) : Buffer.from(data);
    return Uint8Array.from(createHash('sha256').update(bytes).digest()).buffer;
  } });
  const crypto = target.crypto as Crypto;
  const bytes = new Uint8Array(32); crypto.getRandomValues(bytes); assert.ok(bytes.some(Boolean));
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('abc'));
  assert.equal(Buffer.from(digest).toString('hex'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  await assert.rejects(crypto.subtle.digest('MD5',new Uint8Array()),/UNSUPPORTED_DIGEST/);
  const callback = `${AUTH_REDIRECT}?code=artificial-code-123&sb_flow_id=valid-flow-123`;
  assert.equal(callbackFlowId(callback),'valid-flow-123');
  assert.equal(callbackCode(callback+'&sb_flow_id=another-flow'),null);
  const f=fixture();let received:string|undefined;
  f.port.exchange=async(_,flow)=>{received=flow;return user;};await f.controller.callback(callback);assert.equal(received,'valid-flow-123');
});
test('unconfirmed login, incorrect password, duplicate user and provider errors are safe', async () => {
  const f = fixture(); f.port.login = async () => ({ ...user, verified: false });
  await f.controller.login(user.email, 'password'); assert.equal(f.controller.getSnapshot().stage, 'confirm');
  f.port.login = async () => { throw { code: 'invalid_credentials', message: 'private-token' }; };
  await f.controller.login(user.email, 'wrong'); assert.match(f.controller.getSnapshot().message, /não conferem/);
  f.port.signup = async () => { throw { code: 'user_already_exists' }; };
  await f.controller.signup(user.email, 'artificial-password'); assert.match(f.controller.getSnapshot().message, /já tem conta/);
  assert.ok(!accountError(new Error('secret-or-token')).includes('secret'));
});
test('recovery session, reset password, restore session, logout and delete require confirmation', async () => {
  const f = fixture(); await f.controller.recover(user.email); assert.equal(f.recovered, user.email);
  f.controller.recovery(); await f.controller.callback(`${AUTH_REDIRECT}?code=recovery-code-123`);
  assert.equal(f.controller.getSnapshot().stage, 'recovery');
  await f.controller.password('new-artificial-password'); assert.ok(f.calls.includes('password'));
  await f.controller.save('65+', ''); await f.controller.restore(); assert.equal(f.controller.getSnapshot().stage, 'ready');
  await f.controller.remove('no'); assert.ok(!f.calls.includes('EXCLUIR'));
  await f.controller.remove('EXCLUIR'); assert.equal(f.cleared, 1); assert.equal(f.signedOut, 1); assert.equal(f.controller.getSnapshot().user, null);
  await f.controller.login(user.email, 'password'); await f.controller.logout(); assert.equal(f.cleared, 2);
});
test('Google successful sign-in and cancellation; no made-up auth codes or token fragments accepted', async () => {
  const f = fixture(); f.port.google = async () => null;
  await f.controller.google(); assert.equal(f.controller.getSnapshot().user, null); assert.match(f.controller.getSnapshot().message, /cancelado/);
  f.port.google = async () => user; await f.controller.google(); assert.equal(f.controller.getSnapshot().user?.verified, true);
  for (const url of ['https://evil.test?code=artificial-code', `${AUTH_REDIRECT}evil?code=artificial-code`, `${AUTH_REDIRECT}#access_token=secret`, `${AUTH_REDIRECT}?code=a&code=b`, 'not-a-url']) assert.equal(callbackCode(url), null);
  assert.equal(callbackCode(`${AUTH_REDIRECT}?code=artificial-code-123`), 'artificial-code-123');
});
test('only adult ranges and minimized region; full CEP never reaches profile transport', () => {
  for (const age of ['17', '2000-01-01', 'under18', '']) assert.throws(() => profileInput(age, ''));
  for (const value of ['1234','1234567','123456789','12a45-678','123 45678']) assert.throws(() => profileInput('18-24', value));
  assert.deepEqual(profileInput('18-24','123'), { age_range: '18-24', cep_prefix: '123' });
  assert.equal(profileInput('18-24', '12345678').cep_prefix, '123');
});
test('secure session storage handles large sessions, atomic failed writes and logout erases chunks', async () => {
  const values = new Map<string,string>(); let writes = 0, failAt = Infinity;
  const storage = chunkedStorage({ getItem: async key => values.get(key) ?? null,
    async setItem(key,value) { if (++writes === failAt) throw new Error('storage unavailable'); values.set(key,value); },
    async removeItem(key) { values.delete(key); } });
  const session = 'artificial-session'.repeat(700);
  await storage.setItem('session',session); assert.equal(await storage.getItem('session'),session);
  assert.ok([...values.values()].every(value => value.length <= 400));
  failAt = writes + 2; await assert.rejects(storage.setItem('session','changed'.repeat(500)));
  assert.equal(await storage.getItem('session'),session);
  await storage.removeItem('session'); assert.equal(values.size,0); assert.equal(await storage.getItem('session'),null);
});
