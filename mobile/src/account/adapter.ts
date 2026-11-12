import * as WebBrowser from 'expo-web-browser';
import type { User } from '@supabase/supabase-js';
import { accountClient } from './supabase';
import { AUTH_REDIRECT, callbackCode, callbackFlowId } from './domain';
import { requirePkceCrypto } from './pkce-crypto';
import type { AccountPort } from './controller';
import type { AccountUser } from './domain';

WebBrowser.maybeCompleteAuthSession();
function user(value: User | null): AccountUser {
  if (!value) throw new Error('ACCOUNT_UNAVAILABLE');
  return { id: value.id, email: value.email ?? '', verified: Boolean(value.email_confirmed_at) };
}
function check(error: unknown) { if (error) throw error; }
export function accountAdapter(): AccountPort {
  const client = () => accountClient();
  return {
    async restore() { const { data, error } = await client().auth.getSession(); check(error); if (!data.session) return null;
      const verified = await client().auth.getUser(); check(verified.error); return user(verified.data.user); },
    async signup(email, password) { requirePkceCrypto(); const { error } = await client().auth.signUp({ email, password, options: { emailRedirectTo: AUTH_REDIRECT } }); check(error); },
    async login(email, password) { const { data, error } = await client().auth.signInWithPassword({ email, password }); check(error); return user(data.user); },
    async resend(email) { requirePkceCrypto(); check((await client().auth.resend({ type: 'signup', email, options: { emailRedirectTo: AUTH_REDIRECT } })).error); },
    async recover(email) { requirePkceCrypto(); check((await client().auth.resetPasswordForEmail(email, { redirectTo: AUTH_REDIRECT })).error); },
    async exchange(code, flowId) { const { data, error } = await client().auth.exchangeCodeForSession(code, flowId ? { flowId } : undefined); check(error); return user(data.user); },
    async google() {
      requirePkceCrypto();
      const { data, error } = await client().auth.signInWithOAuth({ provider: 'google', options: { redirectTo: AUTH_REDIRECT, skipBrowserRedirect: true, scopes: 'email profile' } });
      check(error); if (!data.url) throw new Error('OAUTH_UNAVAILABLE');
      const result = await WebBrowser.openAuthSessionAsync(data.url, AUTH_REDIRECT);
      if (result.type !== 'success') return null;
      const code = callbackCode(result.url); if (!code) throw new Error('CALLBACK_INVALID');
      const flowId = callbackFlowId(result.url);
      const response = await client().auth.exchangeCodeForSession(code, flowId ? { flowId } : undefined); check(response.error); return user(response.data.user);
    },
    async password(password) { check((await client().auth.updateUser({ password })).error); },
    async logout() { check((await client().auth.signOut({ scope: 'local' })).error); },
    async profile(account) { const { data, error } = await client().from('profiles').select('age_range,cep_prefix').eq('user_id', account.id).maybeSingle(); check(error); return data; },
    async saveProfile(account, value) {
      // Separate INSERT/UPDATE avoids granting UPDATE on the immutable user_id.
      const { data, error } = await client().from('profiles').select('user_id').eq('user_id', account.id).maybeSingle(); check(error);
      const operation = data ? client().from('profiles').update(value).eq('user_id', account.id) : client().from('profiles').insert({ user_id: account.id, ...value });
      check((await operation).error);
    },
    async deleteAccount(confirmation) { check((await client().rpc('delete_my_alpha_account', { confirmation })).error); },
  };
}
