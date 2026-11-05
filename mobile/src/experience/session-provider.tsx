import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import type { ReactNode } from 'react';
import { AppState, Platform } from 'react-native';
import Constants from 'expo-constants';
import { fetchAssessment } from '@/risk/client';
import { createExperienceSession } from './session';
import type { ExperienceSession } from './session';
import { sendFeedback } from './feedback-client';
import { useAccount } from '@/account/provider';

const Context = createContext<ExperienceSession | null>(null);
export function ExperienceProvider({ children }: { children: ReactNode }) {
  const account = useAccount();
  const previousUser = useRef<string | null>(null);
  const [session] = useState(() => createExperienceSession(
    (point, signal) => fetchAssessment(process.env.EXPO_PUBLIC_RISK_API_URL, point, signal),
    (input, status, signal) => sendFeedback(process.env.EXPO_PUBLIC_RISK_API_URL, input, status,
      Constants.expoConfig?.version ?? '1.0.0', Platform.OS, signal)));
  useEffect(() => {
    const user = account.state.user?.id ?? null;
    if (previousUser.current && previousUser.current !== user) session.clear();
    previousUser.current = user;
  }, [account.state.user?.id, session]);
  useEffect(() => {
    const subscription = AppState.addEventListener('change', next => {
      if (next === 'background') session.cancelPending();
    });
    return () => { subscription.remove(); session.cancelPending(); session.getSnapshot().current?.feedback.cancelPending(); };
  }, [session]);
  return <Context.Provider value={session}>{children}</Context.Provider>;
}
export function useExperience() {
  const session = useContext(Context);
  if (!session) throw new Error('ExperienceProvider is required');
  const state = useSyncExternalStore(session.subscribe, session.getSnapshot, session.getSnapshot);
  return { session, state };
}
