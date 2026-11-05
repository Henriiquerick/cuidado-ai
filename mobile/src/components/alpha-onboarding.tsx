import { useEffect, useState, type ReactNode } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import ActionButton from './action-button';
import { onboardingSeen, dismissOnboarding } from '@/experience/onboarding';
import { color, radius, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';

const PAGES = [
  ['Entenda sua região', 'O Cuidado Aí usa registros históricos para mostrar onde houve maior ou menor concentração de ocorrências.'],
  ['Não é uma previsão', 'Uma concentração baixa não significa que um local é seguro. Uma concentração alta não significa que um crime acontecerá com você.'],
  ['Sua localização, sob seu controle', 'Consulte quando quiser. Alertas de deslocamento são opcionais e pedem permissão separada. Não criamos histórico da sua localização.'],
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
  if (loading) return <SafeAreaView style={styles.screen}><View style={styles.content}><ActivityIndicator color={color.brand} /><Text style={styles.body}>Carregando…</Text></View></SafeAreaView>;
  return <SafeAreaView style={styles.screen}><ScrollView contentContainerStyle={styles.content}>
    <View style={styles.card}>
      <BrandIcon name={(['compass', 'info', 'privacy'] as const)[page]} size={40} tint={color.teal} />
      <Text style={styles.label}>CUIDADO AÍ · {page + 1} DE 3</Text>
      <Text accessibilityRole="header" style={styles.title}>{PAGES[page][0]}</Text>
      <Text style={styles.body}>{PAGES[page][1]}</Text>
      <ActionButton label={page < 2 ? 'Continuar' : 'Entendi, continuar'} onPress={() => {
        if (page < 2) { setPage(page + 1); return; }
        void import('@react-native-async-storage/async-storage').then(({ default: storage }) => dismissOnboarding(storage))
          .catch(() => undefined).finally(() => setReady(true));
      }} />
    </View>
  </ScrollView></SafeAreaView>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.canvas },
  content: { flexGrow: 1, justifyContent: 'center', padding: space.xl, gap: space.lg },
  card: { padding: space.xl, gap: space.xl, borderRadius: radius.xl, backgroundColor: color.tealSoft },
  title: { ...type.h1, color: color.brand }, body: { ...type.body, color: color.textSecondary }, label: { ...type.label, color: color.teal },
});
