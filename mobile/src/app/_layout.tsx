import { Slot } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import AlphaOnboarding from '@/components/alpha-onboarding';

export default function RootLayout() {
  return <SafeAreaProvider><AlphaOnboarding><Slot /></AlphaOnboarding></SafeAreaProvider>;
}
