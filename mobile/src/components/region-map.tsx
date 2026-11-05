import Constants from 'expo-constants';
import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Platform, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import type { Coordinates } from '@/risk/client';
import { mapPresentation } from '@/experience/map-model';
import type { LocationMode } from '@/experience/map-model';
import ActionButton from './action-button';
import { color, layout, radius, shadow, space, type } from '@/design/tokens';
import { CAMERA_POLICY, consultationCamera } from '@/experience/map-camera';
import type { SessionCamera } from '@/experience/map-camera';
import { ExplorationNotice, RecenterButton } from './map-controls';

export type RegionMapProps = { point: Coordinates | null; mode: LocationMode; camera: SessionCamera | null;
  revision: number; command: number; exploring: boolean; onRecenter: () => void;
  onCameraChange: (camera: SessionCamera, revision: number, command: number) => void;
  onInteractionChange: (interacting: boolean) => void };

export default function RegionMap({ point, mode, camera, revision, command, exploring, onRecenter, onCameraChange, onInteractionChange }: RegionMapProps) {
  const map = useRef<MapView>(null);
  const [frameSize, setFrameSize] = useState({ width: 0, height: 0 });
  const window = useWindowDimensions();
  const appliedCommand = useRef<number | null>(null);
  const cameraRead = useRef(0);
  const mounted = useRef(false);
  const [reduceMotion, setReduceMotion] = useState(true);
  const [ready, setReady] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [delayed, setDelayed] = useState(false);
  const [instance, setInstance] = useState(0);
  const presentation = mapPresentation(point, mode);
  useEffect(() => {
    mounted.current = true;
    void AccessibilityInfo.isReduceMotionEnabled().then(value => { if (mounted.current) setReduceMotion(value); }).catch(() => {});
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduceMotion);
    return () => { mounted.current = false; subscription.remove(); onInteractionChange(false); };
  }, [onInteractionChange]);
  useEffect(() => {
    if (!ready || frameSize.width <= 0 || frameSize.height <= 0 || appliedCommand.current === command) return;
    const restoring = appliedCommand.current === null;
    const target = restoring && camera ? camera : point ? consultationCamera(point, mode) : null;
    appliedCommand.current = command;
    if (!target) return;
    if (restoring || reduceMotion) map.current?.setCamera(target);
    else map.current?.animateCamera(target, { duration: CAMERA_POLICY.durationMs });
  }, [point, mode, camera, command, ready, frameSize.width, frameSize.height, reduceMotion]);
  useEffect(() => {
    if (loaded) return;
    const timer = setTimeout(() => setDelayed(true), 15000);
    return () => clearTimeout(timer);
  }, [loaded, instance]);
  return <View style={styles.container}>
    <View style={[styles.frame, { height: Math.max(layout.mapHeight, Math.min(380, window.height * 0.4)) }]} collapsable={false}
      onTouchStart={() => onInteractionChange(true)}
      onTouchEnd={event => onInteractionChange(event.nativeEvent.touches.length > 0)}
      onTouchCancel={() => onInteractionChange(false)} onLayout={event => {
        const { width, height } = event.nativeEvent.layout;
        setFrameSize(previous => previous.width === width && previous.height === height ? previous : { width, height });
      }}>
    <MapView key={instance} ref={map} style={StyleSheet.absoluteFill} initialRegion={!point && !camera ? presentation.region : undefined}
      initialCamera={camera ?? (point ? consultationCamera(point, mode) : undefined)}
      accessibilityLabel={presentation.accessibilityLabel}
      onRegionChangeComplete={() => {
        onInteractionChange(false);
        if (!point || appliedCommand.current !== command) return;
        const read = ++cameraRead.current;
        // Also capture native zoom buttons (not always marked as gestures). This is not a controlled camera:
        // persisting a viewport never issues an animation or query. Old command/result callbacks are rejected.
        void map.current?.getCamera().then(current => {
          if (mounted.current && read === cameraRead.current) onCameraChange({ ...current, zoom: current.zoom ?? consultationCamera(point, mode).zoom,
            altitude: current.altitude ?? consultationCamera(point, mode).altitude }, revision, command);
        }).catch(() => {});
      }}
      onMapReady={() => setReady(true)} onMapLoaded={() => setLoaded(true)}
      showsUserLocation={false} showsMyLocationButton={false} followsUserLocation={false}
      toolbarEnabled={false} showsTraffic={false} showsPointsOfInterests={false}
      scrollEnabled zoomEnabled zoomTapEnabled zoomControlEnabled scrollDuringRotateOrZoomEnabled
      rotateEnabled pitchEnabled={false}>
      {presentation.marker && <Marker coordinate={presentation.marker.coordinate} title={presentation.marker.title}
        description="Posição da consulta atual; sem acompanhamento contínuo" pinColor={color.brand} />}
    </MapView>
    {point && <View style={styles.recenter}><RecenterButton onPress={onRecenter} /></View>}
    </View>
    <ExplorationNotice exploring={exploring} />
    {!loaded && <Text style={styles.notice} accessibilityLiveRegion="polite">{delayed
      ? 'O mapa está demorando para carregar. A consulta dos dados continua disponível.' : 'Carregando mapa…'}</Text>}
    {delayed && !loaded && <ActionButton secondary label="Tentar carregar o mapa novamente"
      hint="Reabre somente o mapa, sem consultar sua localização ou os dados" onPress={() => {
        appliedCommand.current = null;
        setReady(false); setLoaded(false); setDelayed(false); setInstance(value => value + 1);
      }} />}
    {__DEV__ && <Text selectable style={styles.diagnostic}>
      Mapa · {Platform.OS} · Expo Go {Constants.expoVersion ?? 'build próprio'} · área {Math.round(frameSize.width)} × {Math.round(frameSize.height)} · nativo {ready ? 'pronto' : 'aguardando'} · renderização {loaded ? 'recebida' : 'aguardando'}
    </Text>}
  </View>;
}

const styles = StyleSheet.create({ container: { ...shadow.card, gap: space.sm, padding: space.xs, backgroundColor: color.surface, borderRadius: radius.lg },
  // Keep a measured native host. Do not clip the Android map surface in a rounded ScrollView child.
  frame: { height: layout.mapHeight, width: '100%', backgroundColor: color.surfaceMuted },
  recenter: { position: 'absolute', top: space.sm, right: space.sm },
  notice: { ...type.caption, color: color.textSecondary },
  diagnostic: { ...type.caption, color: color.textMuted },
});
