import * as Location from 'expo-location';
import { Link } from 'expo-router';
import FeedbackPanel from '@/components/feedback-panel';
import { useEffect, useState } from 'react';
import { AppState, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import ActionButton from '@/components/action-button';
import RegionMap from '@/components/region-map';
import RiskPanel from '@/components/risk-panel';
import { MAP_PRIVACY, mapPresentation } from '@/experience/map-model';
import type { LocationMode } from '@/experience/map-model';
import { devCoordinates, fetchAssessment } from '@/risk/client';
import type { Coordinates } from '@/risk/client';
import { createQueryController } from '@/risk/controller';
import type { QueryState } from '@/risk/controller';
import { locateDevice } from '@/risk/device-location';

export default function HomeScreen() {
  const [state, setState] = useState<QueryState>({ kind: 'idle' });
  const [point, setPoint] = useState<Coordinates | null>(null);
  const [mode, setMode] = useState<LocationMode>('DEVICE');
  const [centerRequest, setCenterRequest] = useState(0);
  const [details, setDetails] = useState(false);
  const [deviceAttempts, setDeviceAttempts] = useState(0);
  const [deviceStage, setDeviceStage] = useState('aguardando toque');
  const [controller] = useState(() => createQueryController(setState, (location, signal) =>
    fetchAssessment(process.env.EXPO_PUBLIC_RISK_API_URL, location, signal), setPoint));
  useEffect(() => {
    const subscription = AppState.addEventListener('change', next => {
      if (next === 'background') {
        if (__DEV__) setDeviceStage('consulta cancelada: app em segundo plano');
        controller.cancel(); setState({ kind: 'idle' }); setDetails(false);
      }
    });
    return () => { controller.cancel(); subscription.remove(); };
  }, [controller]);

  const busy = state.kind === 'loading';
  const map = mapPresentation(point, mode);
  const queryDev = () => {
    setMode('DEV'); setDetails(false);
    void controller.run(async () => devCoordinates(process.env.EXPO_PUBLIC_RISK_DEV_LATITUDE, process.env.EXPO_PUBLIC_RISK_DEV_LONGITUDE));
  };
  const queryDevice = () => {
    if (__DEV__) { setDeviceAttempts(value => value + 1); setDeviceStage('toque recebido'); }
    setMode('DEVICE'); setDetails(false);
    void controller.run(signal => locateDevice({
      hasPermission: async () => {
        if (__DEV__) setDeviceStage('consultando permissão existente');
        return (await Location.getForegroundPermissionsAsync()).status === 'granted';
      },
      requestPermission: async () => {
        if (__DEV__) setDeviceStage('verificando permissão');
        const granted = (await Location.requestForegroundPermissionsAsync()).status === 'granted';
        if (__DEV__) setDeviceStage(granted ? 'permissão concedida' : 'permissão negada');
        return granted;
      },
      currentPosition: async () => {
        if (__DEV__) setDeviceStage('aguardando posição do Android');
        const location = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
        if (__DEV__) setDeviceStage('posição recebida');
        return { latitude: location.coords.latitude, longitude: location.coords.longitude };
      },
    }, signal));
  };

  return <SafeAreaView style={styles.screen}>
    <ScrollView contentContainerStyle={styles.content}>
      <View style={styles.header}>
        <View style={styles.brandMark} importantForAccessibility="no" accessibilityElementsHidden><Text style={styles.brandLetter}>C</Text></View>
        <View style={styles.brandText}><Text accessibilityRole="header" style={styles.brand}>Cuidado Aí</Text>
          <Text style={styles.subtitle}>Informação para o seu caminho</Text></View>
      </View>
      <View style={styles.mapSection}>
        <RegionMap point={point} mode={mode} centerRequest={centerRequest} />
        <View style={styles.locationRow}><Text style={styles.locationLabel}>{map.locationLabel}</Text>
          <Text style={styles.experimental}>EXPERIMENTAL</Text></View>
        <ActionButton label={busy ? 'Consulta em andamento…' : 'Consultar minha localização'} disabled={busy}
          hint="Solicita permissão e obtém sua posição uma única vez para consultar dados históricos" onPress={queryDevice} />
        {__DEV__ && <Text style={styles.small}>DEVICE · toques {deviceAttempts} · {deviceStage} · consulta {state.kind}</Text>}
        {map.canRecenter && <ActionButton secondary label="Centralizar no ponto consultado"
          hint="Move somente o mapa. Não obtém nova localização nem altera a avaliação" onPress={() => setCenterRequest(value => value + 1)} />}
        {busy && <ActionButton secondary label="Cancelar consulta" onPress={() => { controller.cancel(); setState({ kind: 'idle' }); }} />}
        {point && <Text style={styles.small}>A avaliação é do ponto consultado. Mover o mapa não consulta outras regiões.</Text>}
      </View>
      <RiskPanel state={state} details={details} onToggleDetails={() => setDetails(value => !value)} />
      {process.env.EXPO_PUBLIC_APP_ENV === 'preview' && 'assessment' in state && <FeedbackPanel status={state.assessment.status} />}
      <Link href="/privacy">Privacidade</Link>
      <View style={styles.privacy}><Text style={styles.privacyTitle}>Sua localização, sob seu controle</Text>
        <Text style={styles.small}>Sem acompanhamento contínuo ou histórico de localização. Para atualizar sua posição, faça uma nova consulta.</Text>
        <Text style={styles.small}>{MAP_PRIVACY}</Text></View>
      {__DEV__ && <View style={styles.development}>
        <Text style={styles.small}>Teste de desenvolvimento · ponto sintético</Text>
        <ActionButton secondary label="Consultar ponto DEV" disabled={busy} onPress={queryDev} />
      </View>}
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#F4F5F0' },
  content: { padding: 20, paddingBottom: 36, gap: 22, maxWidth: 680, width: '100%', alignSelf: 'center' },
  header: { flexDirection: 'row', gap: 12, alignItems: 'center', paddingVertical: 6 },
  brandMark: { width: 44, height: 44, borderRadius: 16, backgroundColor: '#183B4E', justifyContent: 'center', alignItems: 'center' },
  brandLetter: { fontSize: 25, fontWeight: '700', color: '#FFFFFF' },
  brandText: { flex: 1 }, brand: { fontSize: 27, fontWeight: '700', color: '#183B4E' },
  subtitle: { fontSize: 14, lineHeight: 22, color: '#526773' },
  mapSection: { gap: 12 }, locationRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, justifyContent: 'space-between', alignItems: 'center' },
  locationLabel: { fontSize: 14, fontWeight: '600', color: '#354B58' },
  experimental: { fontSize: 10, letterSpacing: 1, fontWeight: '600', color: '#526773' },
  small: { fontSize: 14, lineHeight: 22, color: '#526773' },
  privacy: { paddingHorizontal: 4, gap: 10 }, privacyTitle: { color: '#183B4E', fontSize: 16, lineHeight: 24, fontWeight: '600' },
  development: { gap: 10, borderTopWidth: 1, borderTopColor: '#D5DFDF', paddingTop: 18 },
});
