// Execute the actual native adapter against artificial OS responses, without a device or network.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
const require = createRequire(import.meta.url);
const ts = require('typescript') as typeof import('typescript');
function nativeFixture() {
  const stored = new Map<string,string>(), calls: string[] = [];
  const os = { foreground:false, background:false, notifications:false, registered:false, services:true, allow:true, deny:'' };
  let handler: Record<string,unknown> | undefined;
  let options: Record<string,unknown> | undefined;
  let channel: Record<string,unknown> | undefined;
  const tasks = new Map<string,(event: {data?: {locations: unknown[]}; error?: unknown})=>Promise<void>>();
  const authUser = { id:'artificial-account', email_confirmed_at:'2026-01-01' };
  const stubs: Record<string,unknown> = {
    'react-native': { Platform:{OS:'android'} },
    'expo-location': { Accuracy:{Balanced:3},
      getForegroundPermissionsAsync:async()=>({granted:os.foreground}),getBackgroundPermissionsAsync:async()=>({granted:os.background}),
      hasStartedLocationUpdatesAsync:async()=>os.registered, hasServicesEnabledAsync:async()=>os.services,
      requestForegroundPermissionsAsync:async()=>{calls.push('foreground');os.foreground=os.allow && os.deny!=='foreground';return {granted:os.foreground};},
      requestBackgroundPermissionsAsync:async()=>{calls.push('background');os.background=os.allow && os.deny!=='background';return {granted:os.background};},
      startLocationUpdatesAsync:async (_:string,value:Record<string,unknown>)=>{options=value;os.registered=true;calls.push('start');},
      stopLocationUpdatesAsync:async()=>{os.registered=false;calls.push('stop');},
    },
    'expo-notifications': { AndroidImportance:{DEFAULT:3},AndroidNotificationVisibility:{PRIVATE:0},
      setNotificationHandler:(value:Record<string,unknown>)=>{handler=value;},getPermissionsAsync:async()=>({granted:os.notifications}),
      requestPermissionsAsync:async()=>{calls.push('notifications');os.notifications=os.allow;return {granted:os.notifications};},
      setNotificationChannelAsync:async(_:string,value:Record<string,unknown>)=>{channel=value;},scheduleNotificationAsync:async()=>{calls.push('notify');},dismissAllNotificationsAsync:async()=>{},
    },
    'expo-secure-store': { AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY:1,
      getItemAsync:async(key:string)=>stored.get(key)??null,setItemAsync:async(key:string,value:string)=>{stored.set(key,value);},deleteItemAsync:async(key:string)=>{stored.delete(key);},
    },
    'expo-task-manager': { defineTask:(name:string,task:(event: {data?: {locations: unknown[]}; error?: unknown})=>Promise<void>)=>{tasks.set(name,task);calls.push('defineTask');} },
    '../account/supabase': {supabase:{ auth:{getUser:async()=>({data:{user:authUser},error:null}),getSession:async()=>({data:{session:{user:authUser}},error:null})},
      from:()=>({select:()=>({eq:()=>({maybeSingle:async()=>({data:{age_range:'25-34'},error:null})})})})}},
  };
  const cache=new Map<string,{exports:unknown}>();
  const load=(filename:string):unknown=>{
    const file=[filename,filename+'.ts'].find(existsSync);if(!file)throw new Error('missing fixture module');
    const existing=cache.get(file);if(existing)return existing.exports;
    const module={exports:{}};cache.set(file,module);
    const code=ts.transpileModule(readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
    const localRequire=(id:string)=> id in stubs?stubs[id]:id.startsWith('.')?load(path.resolve(path.dirname(file),id)):require(id);
    new Function('module','exports','require',code)(module,module.exports,localRequire);return module.exports;
  };
  const runtime=load(path.resolve('src/alerts/runtime.ts')) as typeof import('../src/alerts/runtime');
  return {runtime,os,calls,stored,tasks,get options(){return options;},get handler(){return handler;},get channel(){return channel;}};
}

test('SDK58 foreground notification behavior is explicit before activation; task registration is global and inert',async()=>{
  const f=nativeFixture();
  assert.equal(f.tasks.size,1);
  const task=f.tasks.get(f.runtime.LOCATION_TASK);assert.ok(task);
  assert.deepEqual(await (f.handler!.handleNotification as ()=>Promise<Record<string,boolean>>)(),
    {shouldShowBanner:true,shouldShowList:true,shouldPlaySound:false,shouldSetBadge:false});
  await task({});await task({data:{locations:[]}});await task({error:{message:'synthetic native error'}});
  assert.deepEqual(f.calls,['defineTask']);
  assert.equal(f.stored.size,0);assert.equal(f.os.registered,false);
});
test('native adapter does not request permissions at import; activation order and configured battery limits',async()=>{
  const old=process.env.EXPO_PUBLIC_APP_ENV;process.env.EXPO_PUBLIC_APP_ENV='preview';
  try {
    const f=nativeFixture();assert.deepEqual(f.calls,['defineTask']);assert.equal((await f.runtime.localPreferences()).monitoring_enabled,false);
    await f.runtime.enableMonitoring();assert.deepEqual(f.calls,['defineTask','notifications','foreground','background','start']);
    assert.equal(f.options?.distanceInterval,300);assert.equal(f.options?.timeInterval,60000);assert.equal(f.options?.accuracy,3);
    assert.equal((f.options?.foregroundService as Record<string,unknown>).killServiceOnDestroy,true);
    assert.equal(f.channel?.sound,null);assert.equal(f.channel?.enableVibrate,false);
    assert.equal(f.channel?.lockscreenVisibility,0);
    assert.equal((await f.runtime.reconcileMonitoring()).preferences.monitoring_enabled,true);
    f.os.background=false;await f.runtime.reconcileMonitoring();assert.equal(f.os.registered,false);assert.equal((await f.runtime.localPreferences()).monitoring_enabled,false);
  } finally {if(old===undefined)delete process.env.EXPO_PUBLIC_APP_ENV;else process.env.EXPO_PUBLIC_APP_ENV=old;}
});
test('foreground-only approval never starts background service; settings cannot start it implicitly',async()=>{
  const old=process.env.EXPO_PUBLIC_APP_ENV;process.env.EXPO_PUBLIC_APP_ENV='preview';
  try {
    const f=nativeFixture();f.os.deny='background';await assert.rejects(f.runtime.enableMonitoring(),/BACKGROUND_DENIED/);
    assert.equal(f.os.foreground,true);assert.equal(f.os.registered,false);
    await f.runtime.updatePreferences({monitoring_enabled:true,notifications_enabled:true});
    assert.equal(f.os.registered,false);assert.equal((await f.runtime.localPreferences()).monitoring_enabled,false);
    f.os.deny='foreground';await assert.rejects(f.runtime.enableMonitoring(),/FOREGROUND_DENIED/);
    assert.equal(f.os.registered,false);
  } finally {if(old===undefined)delete process.env.EXPO_PUBLIC_APP_ENV;else process.env.EXPO_PUBLIC_APP_ENV=old;}
});
test('denial preserves manual mode; notification revocation stops native task; clear erases preferences',async()=>{
  const old=process.env.EXPO_PUBLIC_APP_ENV;process.env.EXPO_PUBLIC_APP_ENV='preview';
  try {
    const f=nativeFixture();f.os.allow=false;await assert.rejects(f.runtime.enableMonitoring(),/NOTIFICATIONS_DENIED/);
    assert.equal(f.calls.includes('start'),false);assert.equal(f.calls.includes('foreground'),false);
    f.os.allow=true;await f.runtime.enableMonitoring();f.os.notifications=false;
    await f.runtime.reconcileMonitoring();assert.equal(f.os.registered,false);
    await f.runtime.clearMonitoring();assert.equal(f.stored.size,0);
    const behavior=await (f.handler!.handleNotification as ()=>Promise<Record<string,boolean>>)();
    assert.deepEqual(behavior,{shouldShowBanner:true,shouldShowList:true,shouldPlaySound:false,shouldSetBadge:false});
  } finally {if(old===undefined)delete process.env.EXPO_PUBLIC_APP_ENV;else process.env.EXPO_PUBLIC_APP_ENV=old;}
});
