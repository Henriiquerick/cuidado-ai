import type { Coordinates } from '../risk/client.ts';
import { validCoordinates } from '../risk/client.ts';
import type { LocationMode } from './map-model.ts';

export type SessionCamera = { center: Coordinates; zoom: number; heading: number; pitch: number; altitude: number };
export const CAMERA_POLICY = { deviceZoom: 17.5, devZoom: 16, durationMs: 450, explorationMeters: 120, explorationZoomDelta: 1 } as const;

export function consultationCamera(point: Coordinates, mode: LocationMode): SessionCamera {
  return { center: { ...point }, zoom: mode === 'DEVICE' ? CAMERA_POLICY.deviceZoom : CAMERA_POLICY.devZoom,
    heading: 0, pitch: 0, altitude: mode === 'DEVICE' ? 250 : 700 };
}

export function validCamera(camera: SessionCamera): boolean {
  return validCoordinates(camera.center) && [camera.zoom, camera.heading, camera.pitch, camera.altitude].every(Number.isFinite)
    && camera.zoom >= 0 && camera.zoom <= 30 && camera.altitude >= 0;
}

export function exploringCamera(camera: SessionCamera, point: Coordinates, mode: LocationMode): boolean {
  // UI-only distance; no H3, region lookup or risk computation.
  const radians = Math.PI / 180;
  const lat = (camera.center.latitude - point.latitude) * radians;
  const lon = (camera.center.longitude - point.longitude) * radians;
  const a = Math.sin(lat / 2) ** 2 + Math.cos(point.latitude * radians) * Math.cos(camera.center.latitude * radians) * Math.sin(lon / 2) ** 2;
  const meters = 6371000 * 2 * Math.asin(Math.sqrt(Math.min(1, a)));
  return meters > CAMERA_POLICY.explorationMeters || Math.abs(camera.zoom - consultationCamera(point, mode).zoom) > CAMERA_POLICY.explorationZoomDelta;
}
