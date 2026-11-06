import * as Location from 'expo-location';
import * as TaskManager from 'expo-task-manager';
import * as Notifications from 'expo-notifications';
import { AndroidImportance, AndroidNotificationVisibility } from 'expo-notifications';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { supabase } from '../account/supabase';
import { fetchAssessment } from '../risk/client';
import { createMonitor } from './monitor';
import { ALERT_POLICY, DEFAULT_PREFERENCES, parseLastAlert } from './policy';
import type { AlertPreferences } from './policy';

export const LOCATION_TASK = 'cuidado-ai-movement-v1';
const PREF_KEY = 'cuidado-ai-alert-preferences-v1', LAST_KEY = 'cuidado-ai-last-alert-v1';
const secure = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY };
let lifecycle = 0;
export async function localPreferences(): Promise<AlertPreferences> {
  try {
    const raw = JSON.parse(await SecureStore.getItemAsync(PREF_KEY, secure) ?? '{}');
    return Object.fromEntries(Object.entries(DEFAULT_PREFERENCES).map(([key, fallback]) => [key, typeof raw[key] === 'boolean' ? raw[key] : fallback])) as AlertPreferences;
  } catch { return { ...DEFAULT_PREFERENCES }; }
}
async function saveLocal(value: AlertPreferences) { await SecureStore.setItemAsync(PREF_KEY, JSON.stringify(value), secure); }
export async function permissions() {
  const [foreground, background, notifications, registered, services] = await Promise.all([
    Location.getForegroundPermissionsAsync(), Location.getBackgroundPermissionsAsync(), Notifications.getPermissionsAsync(),
    Location.hasStartedLocationUpdatesAsync(LOCATION_TASK), Location.hasServicesEnabledAsync(),
  ]);
  return { foreground: foreground.granted, background: background.granted, notifications: notifications.granted, registered, services };
}
async function eligible() {
  if (!supabase) return false;
  const preferences = await localPreferences();
  if (!preferences.monitoring_enabled || !preferences.notifications_enabled) return false;
  const { data, error } = await supabase.auth.getSession();
  if (error || !data.session?.user.email_confirmed_at) return false;
  const state = await permissions();
  return state.foreground && state.background && state.notifications && state.services;
}
Notifications.setNotificationHandler({ handleNotification: async () => ({
  shouldShowBanner: true, shouldShowList: true, shouldPlaySound: false, shouldSetBadge: false,
}) });
async function notificationChannel() {
  if (Platform.OS === 'android') await Notifications.setNotificationChannelAsync('historical-guidance', {
    name: 'Orientações históricas', importance: AndroidImportance.DEFAULT, sound: null,
    enableVibrate: false, lockscreenVisibility: AndroidNotificationVisibility.PRIVATE,
  });
}
const monitor = createMonitor({
  enabled: eligible, preferences: localPreferences,
  lastAlert: async () => parseLastAlert(await SecureStore.getItemAsync(LAST_KEY, secure)),
  saveAlert: value => SecureStore.setItemAsync(LAST_KEY, JSON.stringify(value), secure),
  assess: (point, signal) => {
    if (process.env.EXPO_PUBLIC_APP_ENV !== 'preview') throw new Error('BACKGROUND_REQUIRES_PREVIEW');
    return fetchAssessment(process.env.EXPO_PUBLIC_RISK_API_URL, point, signal);
  },
  async notify(value) {
    await notificationChannel();
    await Notifications.scheduleNotificationAsync({ identifier: 'cuidado-ai-latest-guidance', content: {
      title: value.title, body: value.body, sound: false,
      data: { kind: 'movement-guidance', category: value.category, band: value.band, version: ALERT_POLICY.version },
    }, trigger: Platform.OS === 'android' ? { channelId: 'historical-guidance' } : null });
  },
});
// Global scope: evaluated by the task runtime, outside any screen/component.
TaskManager.defineTask<{ locations: Location.LocationObject[] }>(LOCATION_TASK, async ({ data, error }) => {
  try {
    if (error || !data?.locations?.length) return;
    if (!await eligible()) { await disableMonitoring(); return; }
    // Batches are never replayed as a trajectory; retain only the freshest position in RAM.
    const latest = data.locations.reduce((a, b) => a.timestamp > b.timestamp ? a : b);
    await monitor.observe({ latitude: latest.coords.latitude, longitude: latest.coords.longitude,
      accuracy: latest.coords.accuracy ?? Infinity, timestamp: latest.timestamp });
  } catch { monitor.stop(); } // Never propagate native/provider payloads to task logs.
});
export async function disableMonitoring() {
  lifecycle++;
  monitor.stop();
  if (await Location.hasStartedLocationUpdatesAsync(LOCATION_TASK)) await Location.stopLocationUpdatesAsync(LOCATION_TASK);
  await saveLocal({ ...await localPreferences(), monitoring_enabled: false });
  await Notifications.dismissAllNotificationsAsync();
}
export async function clearMonitoring() {
  await disableMonitoring();
  await SecureStore.deleteItemAsync(PREF_KEY, secure);
  await SecureStore.deleteItemAsync(LAST_KEY, secure);
}
export async function reconcileMonitoring() {
  const prefs = await localPreferences(), state = await permissions();
  if ((prefs.monitoring_enabled || state.registered) && (!prefs.monitoring_enabled || !state.registered || !await eligible())) await disableMonitoring();
  return { preferences: await localPreferences(), permissions: await permissions() };
}
export async function enableMonitoring() {
  const version = ++lifecycle;
  const checkpoint = () => { if (version !== lifecycle) throw new Error('ACTIVATION_CANCELLED'); };
  if (!supabase || process.env.EXPO_PUBLIC_APP_ENV !== 'preview') throw new Error('ALERTS_NOT_CONFIGURED');
  const { data, error } = await supabase.auth.getUser();
  if (error || !data.user?.email_confirmed_at) throw new Error('ACCOUNT_REQUIRED');
  const profile = await supabase.from('profiles').select('age_range').eq('user_id', data.user.id).maybeSingle();
  if (profile.error || !profile.data) throw new Error('PROFILE_REQUIRED');
  checkpoint();
  await notificationChannel();
  if (!(await Notifications.requestPermissionsAsync({ ios: { allowAlert: true, allowBadge: false, allowSound: false } })).granted) throw new Error('NOTIFICATIONS_DENIED');
  checkpoint();
  if (!(await Location.requestForegroundPermissionsAsync()).granted) throw new Error('FOREGROUND_DENIED');
  checkpoint();
  if (!(await Location.requestBackgroundPermissionsAsync()).granted) throw new Error('BACKGROUND_DENIED');
  checkpoint();
  await saveLocal({ ...await localPreferences(), notifications_enabled: true, monitoring_enabled: true });
  try {
    checkpoint();
    await Location.startLocationUpdatesAsync(LOCATION_TASK, {
      accuracy: Location.Accuracy.Balanced, distanceInterval: ALERT_POLICY.distanceMeters, timeInterval: ALERT_POLICY.queryIntervalMs,
      deferredUpdatesDistance: ALERT_POLICY.distanceMeters, deferredUpdatesInterval: ALERT_POLICY.queryIntervalMs,
      pausesUpdatesAutomatically: true, showsBackgroundLocationIndicator: true,
      foregroundService: { notificationTitle: 'Alertas de deslocamento ativos',
        notificationBody: 'O Cuidado Aí verifica sua região. Desative em Conta → Alertas.', notificationColor: '#173F4F', killServiceOnDestroy: true },
    });
    checkpoint();
  } catch { await disableMonitoring(); throw new Error('MONITORING_UNAVAILABLE'); }
}
export async function updatePreferences(value: Partial<AlertPreferences>) {
  const next = { ...await localPreferences(), ...value };
  if (!next.notifications_enabled || !next.monitoring_enabled) await disableMonitoring();
  // Updating settings never starts the native service or restores consent from another device.
  await saveLocal({ ...next, monitoring_enabled: next.notifications_enabled && (await localPreferences()).monitoring_enabled });
}
export async function syncPreferences() {
  if (!supabase) return;
  const { data } = await supabase.auth.getUser(); if (!data.user?.email_confirmed_at) return;
  const value = await localPreferences();
  const existing = await supabase.from('notification_preferences').select('user_id').eq('user_id', data.user.id).maybeSingle();
  if (existing.error) throw existing.error;
  const response = existing.data ? await supabase.from('notification_preferences').update(value).eq('user_id', data.user.id)
    : await supabase.from('notification_preferences').insert({ user_id: data.user.id, ...value });
  if (response.error) throw response.error;
}
