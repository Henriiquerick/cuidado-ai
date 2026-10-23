import type { Coordinates } from '../risk/client.ts';
import { validCoordinates } from '../risk/client.ts';

export type LocationMode = 'DEV' | 'DEVICE';
// Public city overview, never an inferred user location.
export const CITY_OVERVIEW = { latitude: -23.5505, longitude: -46.6333, latitudeDelta: 0.13, longitudeDelta: 0.13 };
export const MAP_PRIVACY = 'O mapa usa um provedor externo para mostrar a área visualizada. Sua localização só é obtida quando você solicita.';

export function mapPresentation(point: Coordinates | null, mode: LocationMode) {
  if (point !== null && !validCoordinates(point)) throw new Error('Invalid map location');
  const pointDelta = mode === 'DEVICE' ? 0.004 : 0.018;
  return {
    region: point ? { ...point, latitudeDelta: pointDelta, longitudeDelta: pointDelta } : CITY_OVERVIEW,
    marker: point ? { coordinate: point, title: mode === 'DEVICE' ? 'Você · última consulta' : 'Ponto de desenvolvimento' } : null,
    accessibilityLabel: point ? (mode === 'DEVICE' ? 'Mapa da região da sua última consulta. Posição obtida uma única vez.'
      : 'Mapa da região do ponto de desenvolvimento. Não representa sua posição.') : 'Mapa geral de São Paulo. Sua localização ainda não foi consultada.',
    canRecenter: point !== null,
    locationLabel: point ? (mode === 'DEVICE' ? 'Sua última localização consultada' : 'Ponto de desenvolvimento') : 'São Paulo · visão geral',
  };
}
