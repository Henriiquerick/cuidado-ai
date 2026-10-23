import Constants from 'expo-constants';
import { useEffect, useRef, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import type { Coordinates } from '@/risk/client';
import { mapPresentation } from '@/experience/map-model';
import type { LocationMode } from '@/experience/map-model';
import ActionButton from './action-button';

export type RegionMapProps = { point: Coordinates | null; mode: LocationMode; centerRequest: number };

export default function RegionMap({ point, mode, centerRequest }: RegionMapProps) {
  const map = useRef<MapView>(null);
  const [layout, setLayout] = useState({ width: 0, height: 0 });
  const [ready, setReady] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [delayed, setDelayed] = useState(false);
  const [instance, setInstance] = useState(0);
  const presentation = mapPresentation(point, mode);
  useEffect(() => {
    if (!ready || layout.width <= 0 || layout.height <= 0) return;
    // Zero duration: no flyover animation; a single viewport, no movement history.
    map.current?.animateToRegion(mapPresentation(point, mode).region, 0);
  }, [point, mode, centerRequest, ready, layout.width, layout.height]);
  useEffect(() => {
    if (loaded) return;
    const timer = setTimeout(() => setDelayed(true), 15000);
    return () => clearTimeout(timer);
  }, [loaded, instance]);
  return <View style={styles.container}>
    <View style={styles.frame} collapsable={false} accessible accessibilityRole="image"
      accessibilityLabel={presentation.accessibilityLabel} onLayout={event => {
        const { width, height } = event.nativeEvent.layout;
        setLayout(previous => previous.width === width && previous.height === height ? previous : { width, height });
      }}>
    <MapView key={instance} ref={map} style={StyleSheet.absoluteFill} initialRegion={presentation.region}
      onMapReady={() => setReady(true)} onMapLoaded={() => setLoaded(true)}
      showsUserLocation={false} showsMyLocationButton={false} followsUserLocation={false}
      toolbarEnabled={false} showsTraffic={false} showsPointsOfInterests={false}
      rotateEnabled={false} pitchEnabled={false}>
      {presentation.marker && <Marker coordinate={presentation.marker.coordinate} title={presentation.marker.title}
        description="Posição da consulta atual; sem acompanhamento contínuo" pinColor="#183B4E" />}
    </MapView>
    </View>
    {!loaded && <Text style={styles.notice} accessibilityLiveRegion="polite">{delayed
      ? 'O mapa está demorando para carregar. A consulta dos dados continua disponível.' : 'Carregando mapa…'}</Text>}
    {delayed && !loaded && <ActionButton secondary label="Tentar carregar o mapa novamente"
      hint="Reabre somente o mapa, sem consultar sua localização ou os dados" onPress={() => {
        setReady(false); setLoaded(false); setDelayed(false); setInstance(value => value + 1);
      }} />}
    {__DEV__ && <Text selectable style={styles.diagnostic}>
      Mapa · {Platform.OS} · Expo Go {Constants.expoVersion ?? 'build próprio'} · área {Math.round(layout.width)} × {Math.round(layout.height)} · nativo {ready ? 'pronto' : 'aguardando'} · renderização {loaded ? 'recebida' : 'aguardando'}
    </Text>}
  </View>;
}

const styles = StyleSheet.create({ container: { gap: 10 },
  // Keep a measured native host. Do not clip the Android map surface in a rounded ScrollView child.
  frame: { height: 290, width: '100%', backgroundColor: '#E4ECEE' },
  notice: { color: '#354B58', fontSize: 14, lineHeight: 22 },
  diagnostic: { color: '#526773', fontSize: 12, lineHeight: 18 },
});
