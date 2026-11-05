import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { AppState } from 'react-native';
import { router } from 'expo-router';
import * as Notifications from 'expo-notifications';
import { reconcileMonitoring, enableMonitoring, disableMonitoring, updatePreferences, syncPreferences } from './runtime';
import { DEFAULT_PREFERENCES } from './policy';
import type { AlertPreferences } from './policy';
type PermissionState = { foreground: boolean; background: boolean; notifications: boolean; registered: boolean; services: boolean };
const emptyPermissions: PermissionState = { foreground: false, background: false, notifications: false, registered: false, services: false };
function useMonitoringState() {
  const [preferences, setPreferences] = useState(DEFAULT_PREFERENCES), [permissions, setPermissions] = useState(emptyPermissions);
  const [busy, setBusy] = useState(false), [message, setMessage] = useState('');
  const busyRef = useRef(false);
  const refresh = useCallback(async () => {
    try { const result = await reconcileMonitoring(); setPreferences(result.preferences); setPermissions(result.permissions); }
    catch { setPermissions(emptyPermissions); setMessage('Não foi possível verificar os alertas. Use a consulta manual.'); }
  }, []);
  useEffect(() => {
    void reconcileMonitoring().then(result => { setPreferences(result.preferences); setPermissions(result.permissions); })
      .catch(() => { setPermissions(emptyPermissions); setMessage('Não foi possível verificar os alertas. Use a consulta manual.'); });
    const subscription = AppState.addEventListener('change', state => { if (state === 'active') void refresh(); });
    const handle = (response: Notifications.NotificationResponse | null) => {
      if (response?.notification.request.content.data?.kind === 'movement-guidance') {
        // No location/deep-link parameters from notification payloads. No automatic requery.
        router.push('/alert-context'); void Notifications.clearLastNotificationResponseAsync();
      }
    };
    void Notifications.getLastNotificationResponseAsync().then(handle).catch(() => undefined);
    const notifications = Notifications.addNotificationResponseReceivedListener(handle);
    return () => { subscription.remove(); notifications.remove(); };
  }, [refresh]);
  const act = async (action: () => Promise<void>) => {
    if (busyRef.current) return; busyRef.current = true; setBusy(true); setMessage('');
    try {
      await action();
      try { await syncPreferences(); } catch { setMessage('Preferência aplicada neste aparelho. Sincronização da conta pendente; tente salvar novamente quando houver conexão.'); }
    } catch (error) {
      const code = error instanceof Error ? error.message : '';
      setMessage(code.includes('DENIED') ? 'Permissão não concedida. A consulta manual continua disponível. Você pode revisar as permissões nas configurações do sistema.' :
        code === 'PROFILE_REQUIRED' || code === 'ACCOUNT_REQUIRED' ? 'Confirme sua conta e complete o perfil antes de ativar os alertas.' : 'Não foi possível ativar os alertas. A consulta manual continua disponível.');
    } finally { await refresh(); busyRef.current = false; setBusy(false); }
  };
  return { preferences, permissions, busy, message, refresh,
    active: preferences.monitoring_enabled && preferences.notifications_enabled && permissions.background && permissions.notifications && permissions.registered && permissions.services,
    enable: () => act(enableMonitoring), disable: () => act(disableMonitoring),
    change: (value: Partial<AlertPreferences>) => act(() => updatePreferences(value)),
  };
}
const Context = createContext<ReturnType<typeof useMonitoringState> | null>(null);
export function MonitoringProvider({ children }: { children: ReactNode }) {
  const value = useMonitoringState(); return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useMonitoring() { const context = useContext(Context); if (!context) throw new Error('MonitoringProvider required'); return context; }
