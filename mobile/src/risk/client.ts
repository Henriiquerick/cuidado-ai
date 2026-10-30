import { parseAssessment } from './contract.ts';
import type { Assessment } from './contract.ts';

export type Coordinates = { latitude: number; longitude: number };
export type ErrorCode = 'CONFIGURATION' | 'INVALID_LOCATION' | 'OFFLINE' | 'MALFORMED_RESPONSE' | 'SERVICE_UNAVAILABLE' | 'LOCATION_PERMISSION' | 'LOCATION_UNAVAILABLE';
export class RiskClientError extends Error {
  readonly code: ErrorCode;
  constructor(code: ErrorCode) { super(code); this.code = code; }
}

export function apiBaseUrl(value: string | undefined): string {
  try {
    if (!value) throw new Error();
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash ||
        url.pathname !== '/') throw new Error();
    return url.origin;
  } catch { throw new RiskClientError('CONFIGURATION'); }
}

export function validCoordinates(point: Coordinates): boolean {
  return typeof point.latitude === 'number' && typeof point.longitude === 'number' &&
    Number.isFinite(point.latitude) && Number.isFinite(point.longitude) &&
    Math.abs(point.latitude) <= 90 && Math.abs(point.longitude) <= 180;
}

export function devCoordinates(latitude: string | undefined, longitude: string | undefined): Coordinates {
  if (!latitude?.trim() || !longitude?.trim()) throw new RiskClientError('CONFIGURATION');
  const point = { latitude: Number(latitude), longitude: Number(longitude) };
  if (!validCoordinates(point)) throw new RiskClientError('CONFIGURATION');
  return point;
}

const HTTP_STATUS = { ASSESSMENT_AVAILABLE: 200, ASSESSMENT_PARTIAL: 200, CELL_NOT_OBSERVED: 200,
  INVALID_LOCATION: 400, NO_ACTIVE_SNAPSHOT: 503 } as const;

export async function fetchAssessment(baseUrl: string | undefined, point: Coordinates,
  signal?: AbortSignal, transport: typeof fetch = fetch, timeoutMs = 15000): Promise<Assessment> {
  const base = apiBaseUrl(baseUrl);
  const alpha = process.env.EXPO_PUBLIC_APP_ENV === 'preview';
  if (alpha && !base.startsWith('https://')) throw new RiskClientError('CONFIGURATION');
  if (!validCoordinates(point)) throw new RiskClientError('INVALID_LOCATION');
  const controller = new AbortController();
  const cancel = () => controller.abort();
  signal?.addEventListener('abort', cancel, { once: true });
  if (signal?.aborted) controller.abort();
  const timer = setTimeout(cancel, timeoutMs);
  try {
    const url = alpha ? `${base}/v1/risk/location` : `${base}/v1/risk/location?lat=${encodeURIComponent(point.latitude)}&lon=${encodeURIComponent(point.longitude)}`;
    const response = await transport(url, { method: alpha ? 'POST' : 'GET',
      headers: alpha ? { Accept: 'application/json', 'Content-Type': 'application/json' } : { Accept: 'application/json' },
      ...(alpha ? { body: JSON.stringify(point) } : {}),
      signal: controller.signal, credentials: 'omit', cache: 'no-store', redirect: 'error' });
    let raw: unknown;
    try { raw = await response.json(); } catch { throw new RiskClientError('MALFORMED_RESPONSE'); }
    if (raw && typeof raw === 'object' && 'error' in raw) throw new RiskClientError('SERVICE_UNAVAILABLE');
    let assessment: Assessment;
    try { assessment = parseAssessment(raw); } catch { throw new RiskClientError('MALFORMED_RESPONSE'); }
    if (HTTP_STATUS[assessment.status] !== response.status) throw new RiskClientError('MALFORMED_RESPONSE');
    return assessment;
  } catch (error) {
    // Never propagate fetch URLs, coordinates, response bodies or provider messages.
    throw error instanceof RiskClientError ? error : new RiskClientError('OFFLINE');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', cancel);
  }
}
