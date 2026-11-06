import * as Location from 'expo-location';
import { Link } from 'expo-router';
import FeedbackPanel from '@/components/feedback-panel';
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import ActionButton from '@/components/action-button';
import RegionMap from '@/components/region-map';
import RiskPanel from '@/components/risk-panel';
import { mapPresentation } from '@/experience/map-model';
import BrandIcon from '@/components/brand-icon';
import { color, layout, radius, space, type } from '@/design/tokens';
import type { LocationMode } from '@/experience/map-model';
import { devCoordinates } from '@/risk/client';
import { useExperience } from '@/experience/session-provider';
import { locateDevice } from '@/risk/device-location';
import { useMonitoring } from '@/alerts/provider';
import { queryCopy } from '@/design/query-copy';

export default function HomeScreen() {
  const { session, state } = useExperience();
  const monitoring = useMonitoring();
  const point = state.current?.point ?? null;
  const mode: LocationMode = state.current?.mode ?? 'DEVICE';
  const [mapInteracting, setMapInteracting] = useState(false);
  const [deviceAttempts, setDeviceAttempts] = useState(0);
  const [deviceStage, setDeviceStage] = useState('aguardando toque');
  const busy = state.request.kind === 'loading';
  const map = mapPresentation(point, mode);
  const queryDev = () => {
    void session.run('DEV', async () => devCoordinates(process.env.EXPO_PUBLIC_RISK_DEV_LATITUDE, process.env.EXPO_PUBLIC_RISK_DEV_LONGITUDE));
  };
  const queryDevice = () => {
    if (__DEV__) { setDeviceAttempts(value => value + 1); setDeviceStage('toque recebido'); }
    void session.run('DEVICE', signal => locateDevice({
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
    <ScrollView contentContainerStyle={styles.content} scrollEnabled={!mapInteracting} keyboardShouldPersistTaps="handled">
      <View style={styles.header}>
        <View style={styles.brandMark} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden><Text style={styles.brandLetter}>C</Text><View style={styles.brandDot} /></View>
        <View style={styles.brandText}><Text accessibilityRole="header" style={styles.brand}>Cuidado Aí</Text>
          <Text style={styles.subtitle}>Informação para o seu caminho</Text></View>
        <Text style={styles.alpha}>ALPHA</Text>
        <Link href="/account" style={styles.privacyLink} accessibilityLabel="Conta e configurações">Conta</Link>
      </View>
      <View style={styles.locationRow}>
        <Text accessibilityLiveRegion="polite" style={styles.small}>{monitoring.active ? 'Alertas de deslocamento ativos' : 'Alertas desativados'}</Text>
        {state.current && <Link href="/alerts" style={styles.privacyLink}>{monitoring.active ? 'Gerenciar alertas' : 'Ativar alertas'}</Link>}
      </View>
      <View style={styles.mapSection}>
        <RegionMap point={point} mode={mode} camera={state.camera} command={state.cameraCommand}
          revision={state.current?.revision ?? 0} exploring={state.exploring} onRecenter={session.recenter}
          onCameraChange={session.setCamera} onInteractionChange={setMapInteracting} />
        <View style={styles.locationRow}><Text style={styles.locationLabel}>{map.locationLabel}</Text>
          <Text style={styles.experimental}>EXPERIMENTAL</Text></View>
        <ActionButton icon="location" loading={busy} label={busy ? 'Consultando sua região…' : state.request.kind === 'error' ? 'Tentar novamente' : 'Consultar minha localização'} disabled={busy}
          hint="Solicita permissão e obtém sua posição uma única vez para consultar dados históricos" onPress={queryDevice} />
        {__DEV__ && <Text style={styles.small}>DEVICE · toques {deviceAttempts} · {deviceStage} · consulta {state.request.kind}</Text>}
        {busy && <ActionButton variant="tertiary" label="Cancelar consulta" onPress={session.cancelPending} />}
        {point && <Text style={styles.small}>A avaliação é do ponto consultado. Mover o mapa não consulta outras regiões.</Text>}
      </View>
      {state.notice && (state.current || state.request.kind === 'idle') && <View style={styles.sessionNotice} accessibilityLiveRegion="polite">
        <BrandIcon name="info" tint={color.info} /><Text style={styles.sessionNoticeText}>{queryCopy(state.notice)}</Text>
      </View>}
      <RiskPanel key={state.current?.revision ?? 'initial'} state={state.current?.state ?? state.request} details={state.details} onToggleDetails={session.toggleDetails} />
      {process.env.EXPO_PUBLIC_APP_ENV === 'preview' && state.current && <FeedbackPanel session={state.current.feedback} />}
      <View style={styles.privacy}>
        <View style={styles.privacyHeader}><BrandIcon name="privacy" tint={color.teal} /><Text style={styles.privacyTitle}>Sua localização, sob seu controle</Text></View>
        <Text style={styles.small}>Consulta manual ou alertas opcionais. Sem histórico de localização.</Text>
        <Link href="/privacy" style={styles.privacyLink} accessibilityLabel="Privacidade: como seus dados são usados">Como cuidamos dos seus dados</Link>
      </View>
      {__DEV__ && <View style={styles.development}>
        <Text style={styles.small}>Teste de desenvolvimento · ponto sintético</Text>
        <ActionButton secondary label="Consultar ponto DEV" disabled={busy} onPress={queryDev} />
      </View>}
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.canvas },
  sessionNotice: { flexDirection: 'row', alignItems: 'flex-start', gap: space.sm, padding: space.md, backgroundColor: color.infoSoft, borderRadius: radius.md },
  sessionNoticeText: { ...type.body, color: color.textSecondary, flex: 1 },
  content: { padding: space.lg, paddingBottom: space.xxxl, gap: space.xl, maxWidth: layout.contentWidth, width: '100%', alignSelf: 'center' },
  header: { flexDirection: 'row', gap: space.sm, alignItems: 'center', paddingVertical: space.xs, flexWrap: 'wrap' },
  brandMark: { width: layout.touch, height: layout.touch, borderRadius: radius.md, backgroundColor: color.brand, justifyContent: 'center', alignItems: 'center' },
  brandLetter: { ...type.display, color: color.onBrand }, brandDot: { position: 'absolute', right: space.xxs, bottom: space.xxs, width: space.xs, height: space.xs, borderRadius: radius.pill, backgroundColor: color.accent },
  brandText: { flex: 1, minWidth: 160 }, brand: { ...type.h1, color: color.brand },
  subtitle: { ...type.caption, color: color.textMuted }, alpha: { ...type.label, color: color.info, backgroundColor: color.infoSoft, borderRadius: radius.sm, padding: space.xs },
  mapSection: { gap: space.sm }, locationRow: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, justifyContent: 'space-between', alignItems: 'center' },
  locationLabel: { ...type.caption, fontWeight: '600', color: color.textSecondary },
  experimental: { ...type.label, color: color.textMuted }, small: { ...type.caption, color: color.textMuted },
  privacy: { gap: space.xs, paddingHorizontal: space.xxs }, privacyHeader: { flexDirection: 'row', gap: space.xs, alignItems: 'center' },
  privacyTitle: { ...type.h3, color: color.brand, flex: 1 },
  privacyLink: { ...type.caption, fontWeight: '600', color: color.brand, textDecorationLine: 'underline', paddingVertical: space.md, minHeight: layout.touch },
  development: { gap: space.sm, borderTopWidth: 1, borderTopColor: color.border, paddingTop: space.lg },
});
