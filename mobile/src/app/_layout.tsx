import { Stack } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import AlphaOnboarding from '@/components/alpha-onboarding';
import { ExperienceProvider } from '@/experience/session-provider';
import { AccountProvider } from '@/account/provider';
import { MonitoringProvider } from '@/alerts/provider';

export default function RootLayout() {
  return <SafeAreaProvider><AlphaOnboarding><AccountProvider><MonitoringProvider><ExperienceProvider>
    <Stack screenOptions={{ headerShown: false }} />
  </ExperienceProvider></MonitoringProvider></AccountProvider></AlphaOnboarding></SafeAreaProvider>;
}
