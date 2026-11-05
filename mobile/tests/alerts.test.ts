import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ALERT_POLICY, DEFAULT_PREFERENCES, alertCandidate, shouldNotify, parseLastAlert } from '../src/alerts/policy.ts';
import { createMonitor } from '../src/alerts/monitor.ts';
import type { Assessment } from '../src/risk/contract.ts';
import { DISCLAIMER } from '../src/risk/contract.ts';
import type { LastAlert } from '../src/alerts/policy.ts';
const on = { ...DEFAULT_PREFERENCES, monitoring_enabled: true, notifications_enabled: true };
function assessment(overall = 70, theft: number|null = null, robbery: number|null = null): Assessment {
  const scope = (index: number|null) => index === null ? { index: null, confidence: 'LOW' as const } : { index, confidence: 'MEDIUM' as const };
  return { contract_version: '1.0.0', status: 'ASSESSMENT_PARTIAL', reference: { start: '2026-01-01', end: '2026-08-31' },
    overall: scope(overall), theft: scope(theft), robbery: scope(robbery), disclaimer: DISCLAIMER };
}
test('OFF default; high/very high supported categories only, never infer NULL categories', () => {
  assert.equal(alertCandidate(assessment(), DEFAULT_PREFERENCES), null);
  for (const low of [0,20,40,59.99]) assert.equal(alertCandidate(assessment(low),on),null);
  assert.equal(alertCandidate(assessment(), on)?.category,'overall');
  assert.equal(alertCandidate(assessment(70,80),on)?.category,'theft');
  assert.equal(alertCandidate(assessment(70,null,70),on)?.category,'robbery');
  assert.equal(alertCandidate(assessment(70,80,70),on)?.category,'both');
  assert.equal(alertCandidate(assessment(80),{...on, very_high_enabled:false}),null);
  const unavailable = { ...assessment(), status: 'CELL_NOT_OBSERVED' as const, overall: null, theft: null, robbery: null };
  assert.equal(alertCandidate(unavailable,on),null);
});
test('cooldown 30 minutes; same-category escalation only; clock reversal fails closed', () => {
  const high = alertCandidate(assessment(),on)!, very = alertCandidate(assessment(80),on)!;
  const last: LastAlert = { band:'HIGH', category:'overall', timestamp:100000, version:ALERT_POLICY.version };
  assert.equal(shouldNotify(high,last,100001),false);
  assert.equal(shouldNotify(high,last,100000+ALERT_POLICY.cooldownMs),true);
  assert.equal(shouldNotify(very,last,100001),true);
  assert.equal(shouldNotify({...very,category:'robbery'},last,100001),false);
  assert.equal(shouldNotify(very,last,90000),false);
  assert.equal(parseLastAlert(JSON.stringify({...last,latitude:-23,longitude:-46}))?.timestamp,100000);
  assert.ok(!JSON.stringify(parseLastAlert(JSON.stringify({...last,latitude:-23}))).includes('latitude'));
});
function fixture() {
  let time = 100000, enabled = true, calls = 0, notices = 0, last: LastAlert|null = null;
  let response = async (_signal: AbortSignal) => assessment();
  const monitor = createMonitor({ enabled: async () => enabled, preferences: async () => on,
    lastAlert:async()=>last, saveAlert:async value=>{last=value;},
    assess:async (_,signal)=>{calls++;return response(signal);}, notify:async()=>{notices++;} },()=>time);
  return { monitor, advance(ms=60000){time+=ms;}, point(lat=-23.5){return {latitude:lat,longitude:-46.6,accuracy:50,timestamp:time};},
    set enabled(value:boolean){enabled=value;}, set response(value:typeof response){response=value;},
    get calls(){return calls;},get notices(){return notices;},get last(){return last;} };
}
test('cold start throttle, 300 m displacement, batching frequency and cooldown', async()=>{
  const f=fixture(); assert.equal(await f.monitor.observe(f.point()),'THROTTLED');
  f.advance(); assert.equal(await f.monitor.observe(f.point()),'NOTIFIED');
  assert.equal(f.calls,1); assert.equal(f.notices,1);
  assert.equal(await f.monitor.observe(f.point(-23.51)),'THROTTLED');
  f.advance(); assert.equal(await f.monitor.observe(f.point(-23.5001)),'DISTANCE');
  assert.equal(await f.monitor.observe(f.point(-23.51)),'SILENT'); assert.equal(f.calls,2); assert.equal(f.notices,1);
  assert.deepEqual(Object.keys(f.last!).sort(),['band','category','timestamp','version']);
});
test('denied/revoked permissions, poor/stale positions and offline never notify', async()=>{
  const f=fixture();f.advance(); f.enabled=false; assert.equal(await f.monitor.observe(f.point()),'DISABLED'); assert.equal(f.calls,0);
  f.enabled=true;
  for(const invalid of [{accuracy:999},{latitude:NaN},{longitude:181},{timestamp:0}]) assert.equal(await f.monitor.observe({...f.point(),...invalid}),'IGNORED');
  f.response=async()=>{throw new Error('sensitive provider body');}; assert.equal(await f.monitor.observe(f.point()),'UNAVAILABLE'); assert.equal(f.notices,0);
});
test('stop/logout while request is in flight aborts and prevents late notification',async()=>{
  const f=fixture();f.advance();let resolve!:(value:Assessment)=>void;let signal:AbortSignal|undefined;
  f.response=async current=>{signal=current;return new Promise(r=>{resolve=r;});};
  const pending=f.monitor.observe(f.point());await new Promise(r=>setTimeout(r,0));
  assert.equal(await f.monitor.observe(f.point(-23.6)),'IGNORED');f.monitor.stop();assert.equal(signal?.aborted,true);
  resolve(assessment());assert.equal(await pending,'DISABLED');assert.equal(f.notices,0);
});
test('no push tokens, coordinate persistence, identity attachment or sensitive logging in feature modules',()=>{
  const runtime=readFileSync('src/alerts/runtime.ts','utf8');
  assert.ok(runtime.includes('TaskManager.defineTask')); assert.ok(runtime.includes('Location.Accuracy.Balanced'));
  assert.ok(runtime.includes('shouldPlaySound: false'));assert.ok(runtime.includes('shouldShowBanner: true'));
  for(const forbidden of ['getExpoPushToken','getDevicePushToken','console.','setInterval','JSON.stringify(point)','user_id: data.user.id, latitude']) assert.ok(!runtime.includes(forbidden));
  const feedback=readFileSync('src/experience/feedback-client.ts','utf8');
  for(const forbidden of ['Authorization','supabase','user_id','latitude','longitude']) assert.ok(!feedback.includes(forbidden));
});
