import { useEffect, useState, type ReactNode } from 'react';
import { Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import ActionButton from './action-button';
import { onboardingSeen, dismissOnboarding } from '@/experience/onboarding';

const PAGES = [
  ['Entenda sua região', 'O Cuidado Aí usa registros históricos para mostrar onde houve maior ou menor concentração de ocorrências.'],
  ['Não é uma previsão', 'Uma concentração baixa não significa que um local é seguro. Uma concentração alta não significa que um crime acontecerá com você.'],
  ['Sua localização, sob seu controle', 'A localização é usada apenas para consultar a região solicitada. Nesta versão não criamos histórico da sua localização.'],
];

export default function AlphaOnboarding({ children }: { children: ReactNode }) {
  const alpha = process.env.EXPO_PUBLIC_APP_ENV === 'preview';
  const [ready, setReady] = useState(!alpha);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(alpha);
  useEffect(() => {
    if (!alpha) return;
    void import('@react-native-async-storage/async-storage').then(async ({ default: storage }) => {
      setReady(await onboardingSeen(storage));
    }).catch(() => setReady(false)).finally(() => setLoading(false));
  }, [alpha]);
  if (ready) return children;
  if (loading) return <SafeAreaView><Text>Carregando…</Text></SafeAreaView>;
  return <SafeAreaView style={{ flex: 1, padding: 24, justifyContent: 'center', backgroundColor: '#F4F5F0' }}>
    <View style={{ gap: 24 }}>
      <Text accessibilityRole="header" style={{ fontSize: 28, color: '#183B4E' }}>{PAGES[page][0]}</Text>
      <Text style={{ fontSize: 18, lineHeight: 28 }}>{PAGES[page][1]}</Text>
      <ActionButton label={page < 2 ? 'Continuar' : 'Entendi, continuar'} onPress={() => {
        if (page < 2) { setPage(page + 1); return; }
        void import('@react-native-async-storage/async-storage').then(({ default: storage }) => dismissOnboarding(storage))
          .catch(() => undefined).finally(() => setReady(true));
      }} />
    </View>
  </SafeAreaView>;
}
