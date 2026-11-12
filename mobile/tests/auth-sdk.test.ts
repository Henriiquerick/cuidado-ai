import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { createClient } from '@supabase/supabase-js';
import { AUTH_REDIRECT, callbackFlowId } from '../src/account/domain.ts';

test('installed Supabase SDK sends PKCE S256 and flow-aware redirect; no live Auth request', async () => {
  const storage = new Map<string,string>();
  const requests: { url:string; body:Record<string,unknown> }[] = [];
  const client = createClient('https://artificial-project.supabase.co','sb_publishable_artificial_test_only', {
    auth: { flowType:'pkce',persistSession:true,autoRefreshToken:false,detectSessionInUrl:false,
      storage:{getItem:key=>storage.get(key)??null,setItem:(key,value)=>{storage.set(key,value);},removeItem:key=>{storage.delete(key);}} },
    global: { fetch: async (input,init) => {
      requests.push({url:String(input),body:JSON.parse(String(init?.body??'{}'))});
      return new Response(JSON.stringify({user:{id:'11111111-1111-4111-8111-111111111111',email:'test@example.test',email_confirmed_at:null}}),{status:200,headers:{'Content-Type':'application/json'}});
    } },
  });
  try {
    const signup=await client.auth.signUp({email:'test@example.test',password:'artificial-password',options:{emailRedirectTo:AUTH_REDIRECT}});
    assert.equal(signup.error,null);assert.equal(signup.data.session,null);
    assert.equal(requests[0].body.code_challenge_method,'s256');
    assert.equal(String(requests[0].body.code_challenge).length,43);
    const resent = await client.auth.resend({type:'signup',email:'test@example.test',options:{emailRedirectTo:AUTH_REDIRECT}});
    assert.equal(resent.error,null);
    const resendRequest=requests.at(-1)!;
    assert.equal(new URL(resendRequest.url).pathname,'/auth/v1/resend');
    assert.equal(new URL(resendRequest.url).searchParams.get('redirect_to'),AUTH_REDIRECT);
    assert.equal(resendRequest.body.code_challenge_method,'s256');
    assert.ok([...storage.keys()].some(key=>key.includes('code-verifier')));
    const oauth=await client.auth.signInWithOAuth({provider:'google',options:{redirectTo:AUTH_REDIRECT,skipBrowserRedirect:true}});
    assert.equal(oauth.error,null);
    const url=new URL(oauth.data.url!);assert.equal(url.searchParams.get('code_challenge_method'),'s256');
    const redirect=new URL(url.searchParams.get('redirect_to')!);
    assert.equal(`${redirect.protocol}//${redirect.host}${redirect.pathname}`,AUTH_REDIRECT);
    // Flow IDs in redirect URLs are opt-in/experimental in this SDK. Preserve
    // them when supplied, but do not enable experimental provider behavior.
    const flow=redirect.searchParams.get('sb_flow_id');assert.equal(flow,null);
    assert.equal(callbackFlowId(`${AUTH_REDIRECT}?code=artificial-code-123`),undefined);
    await client.auth.resetPasswordForEmail('test@example.test',{redirectTo:AUTH_REDIRECT});
    assert.equal(requests.at(-1)?.body.code_challenge_method,'s256');
  } finally {client.auth.stopAutoRefresh();}
});
test('native route redirect strips authentication parameters rather than exposing route state', () => {
  const source=readFileSync('src/app/+native-intent.tsx','utf8');
  assert.ok(source.includes("return '/auth/callback'"));
  assert.ok(!source.includes('console.')); assert.ok(!source.includes('return path;'));
});
