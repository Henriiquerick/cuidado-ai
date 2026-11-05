import 'react-native-url-polyfill/auto';
import './native-crypto';
import { createClient, processLock } from '@supabase/supabase-js';
import * as SecureStore from 'expo-secure-store';
import { chunkedStorage } from './secure-storage';

const secureOptions = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY };
const storage = chunkedStorage({
  getItem: key => SecureStore.getItemAsync(key, secureOptions),
  setItem: (key, value) => SecureStore.setItemAsync(key, value, secureOptions),
  removeItem: key => SecureStore.deleteItemAsync(key, secureOptions),
});
const url = process.env.EXPO_PUBLIC_SUPABASE_URL;
const key = process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
// Only the public publishable key format is accepted. No privileged key fallback.
export const accountConfigured = Boolean(url && /^https:\/\/[a-z0-9]+\.supabase\.co$/.test(url) && key?.startsWith('sb_publishable_'));
export const supabase = accountConfigured ? createClient(url!, key!, { auth: {
  storage, persistSession: true, autoRefreshToken: true, detectSessionInUrl: false,
  flowType: 'pkce', lock: processLock, debug: false,
} }) : null;
export function accountClient() { if (!supabase) throw new Error('ACCOUNT_NOT_CONFIGURED'); return supabase; }
