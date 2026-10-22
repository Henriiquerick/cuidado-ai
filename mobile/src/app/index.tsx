import * as Location from 'expo-location';
import { useEffect, useState } from 'react';
import { ActivityIndicator, AppState, Button, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { devCoordinates, fetchAssessment } from '@/risk/client';
import { DISCLAIMER } from '@/risk/contract';
import type { Scope } from '@/risk/contract';
import { createQueryController } from '@/risk/controller';
import type { QueryState } from '@/risk/controller';
import { locateDevice } from '@/risk/device-location';
import { dateLabel, indexLabel } from '@/risk/presentation';

function AssessmentCard({ title, scope }: { title: string; scope: Scope | null }) {
  return <View style={styles.card}>
    <Text style={styles.label}>{title}</Text>
    <Text style={scope?.index != null ? styles.index : styles.body}>{indexLabel(scope)}</Text>
    {scope && <Text style={styles.body}>Confiança dos dados: {scope.confidence === 'MEDIUM' ? 'Média' : 'Baixa'}</Text>}
  </View>;
}

export default function HomeScreen() {
  const [state, setState] = useState<QueryState>({ kind: 'idle' });
  const [controller] = useState(() => createQueryController(setState, (point, signal) =>
    fetchAssessment(process.env.EXPO_PUBLIC_RISK_API_URL, point, signal)));
  useEffect(() => {
    const subscription = AppState.addEventListener('change', next => {
      if (next === 'background') { controller.cancel(); setState({ kind: 'idle' }); }
    });
    return () => { controller.cancel(); subscription.remove(); };
  }, [controller]);

  const assessment = 'assessment' in state ? state.assessment : null;
  const busy = state.kind === 'loading';
  const queryDev = () => controller.run(async () => devCoordinates(
    process.env.EXPO_PUBLIC_RISK_DEV_LATITUDE, process.env.EXPO_PUBLIC_RISK_DEV_LONGITUDE));
  const queryDevice = () => controller.run(signal => locateDevice({
    requestPermission: async () => (await Location.requestForegroundPermissionsAsync()).status === 'granted',
    currentPosition: async () => {
      const location = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      return { latitude: location.coords.latitude, longitude: location.coords.longitude };
    },
  }, signal));

  return <SafeAreaView style={styles.screen}>
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.brand}>Cuidado Aí</Text>
      <Text style={styles.title}>Segurança nesta região</Text>
      <Text style={styles.body}>Versão experimental · dados históricos</Text>
      <View style={styles.actions}>
        <Button title="Consultar ponto de desenvolvimento" disabled={busy} onPress={queryDev} />
        <Button title="Usar minha localização agora" disabled={busy} onPress={queryDevice} />
      </View>
      <Text style={styles.body}>A localização do aparelho só será consultada com sua permissão, para esta consulta. Não criamos histórico de localização.</Text>
      <View accessibilityLiveRegion="polite" style={styles.result}>
        {state.kind === 'idle' && <Text style={styles.body}>Escolha como consultar a região.</Text>}
        {busy && <View style={styles.loading}><ActivityIndicator /><Text style={styles.body}>Consultando dados históricos…</Text>
          <Button title="Cancelar" onPress={() => { controller.cancel(); setState({ kind: 'idle' }); }} /></View>}
        {'message' in state && state.message !== '' && <Text style={styles.body}>{state.message}</Text>}
        {assessment && <>
          <AssessmentCard title="Geral" scope={assessment.overall} />
          <AssessmentCard title="Furto" scope={assessment.theft} />
          <AssessmentCard title="Roubo" scope={assessment.robbery} />
          {assessment.reference.start && assessment.reference.end && <Text style={styles.body}>
            Dados históricos: {dateLabel(assessment.reference.start)} – {dateLabel(assessment.reference.end)}
          </Text>}
        </>}
      </View>
      <Text style={styles.disclaimer}>{DISCLAIMER}</Text>
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f5f6f8' },
  content: { padding: 24, gap: 16, maxWidth: 640, width: '100%', alignSelf: 'center' },
  brand: { fontSize: 28, fontWeight: '700', color: '#172838' },
  title: { fontSize: 23, fontWeight: '600', color: '#172838' },
  body: { fontSize: 16, lineHeight: 24, color: '#334454' },
  actions: { gap: 12 },
  result: { gap: 12 },
  loading: { gap: 12, alignItems: 'center' },
  card: { padding: 18, gap: 8, borderRadius: 8, borderWidth: 1, borderColor: '#d4dce3', backgroundColor: '#fff' },
  label: { fontSize: 18, fontWeight: '600', color: '#172838' },
  index: { fontSize: 30, fontWeight: '700', color: '#172838' },
  disclaimer: { fontSize: 15, lineHeight: 23, color: '#334454', marginTop: 8 },
});
