import { createContext, useContext, useEffect, useState, useSyncExternalStore } from 'react';
import type { ReactNode } from 'react';
import { AppState } from 'react-native';
import * as Linking from 'expo-linking';
import { createAccountController } from './controller';
import { accountAdapter } from './adapter';
import { accountConfigured, supabase } from './supabase';
import { clearMonitoring } from '../alerts/runtime';

type Controller = ReturnType<typeof createAccountController>;
const Context = createContext<Controller | null>(null);
export function AccountProvider({ children }: { children: ReactNode }) {
  const [controller] = useState(() => createAccountController(accountAdapter(), clearMonitoring));
  useEffect(() => {
    if (!supabase) return;
    const auth = supabase.auth;
    // Callbacks do not await other Auth operations while its internal lock is held.
    const { data } = auth.onAuthStateChange(event => {
      if (event === 'PASSWORD_RECOVERY') controller.recovery();
      if (event === 'SIGNED_OUT') setTimeout(() => { void controller.signedOut().catch(() => undefined); }, 0);
    });
    const callback = (url: string | null) => {
      if (url?.startsWith('cuidadoai://auth/callback')) void controller.callback(url);
    };
    // Restore first, then handle an email link. OAuth browser results are handled by the adapter.
    void controller.restore().then(async () => callback(await Linking.getInitialURL()));
    const links = Linking.addEventListener('url', event => {
      if (!controller.getSnapshot().busy) callback(event.url);
    });
    if (AppState.currentState === 'active') auth.startAutoRefresh();
    const app = AppState.addEventListener('change', state => {
      if (state === 'active') auth.startAutoRefresh(); else auth.stopAutoRefresh();
    });
    return () => { links.remove(); app.remove(); data.subscription.unsubscribe(); auth.stopAutoRefresh(); };
  }, [controller]);
  return <Context.Provider value={controller}>{children}</Context.Provider>;
}
export function useAccount() {
  const controller = useContext(Context); if (!controller) throw new Error('AccountProvider required');
  const state = useSyncExternalStore(controller.subscribe, controller.getSnapshot, controller.getSnapshot);
  return { controller, state, configured: accountConfigured };
}
