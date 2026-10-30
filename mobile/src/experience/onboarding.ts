export const ONBOARDING_KEY = 'alpha.onboarding.v1';
export type PreferenceStore = { getItem: (key: string) => Promise<string | null>; setItem: (key: string, value: string) => Promise<void> };
export async function onboardingSeen(store: PreferenceStore): Promise<boolean> {
  try { return await store.getItem(ONBOARDING_KEY) === 'seen'; } catch { return false; }
}
export async function dismissOnboarding(store: PreferenceStore): Promise<void> {
  await store.setItem(ONBOARDING_KEY, 'seen');
}
