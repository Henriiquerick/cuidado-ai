import type { Assessment } from './contract.ts';
import type { Coordinates } from './client.ts';
import { RiskClientError } from './client.ts';

export type QueryState =
  | { kind: 'idle' | 'loading' }
  | { kind: 'success' | 'unavailable'; assessment: Assessment; message: string }
  | { kind: 'error'; message: string };

export function assessmentState(assessment: Assessment): QueryState {
  switch (assessment.status) {
    case 'CELL_NOT_OBSERVED': return { kind: 'unavailable', assessment, message: 'Ainda não temos dados suficientes para avaliar esta região.' };
    case 'NO_ACTIVE_SNAPSHOT': return { kind: 'unavailable', assessment, message: 'Dados históricos indisponíveis no momento. Tente novamente mais tarde.' };
    case 'INVALID_LOCATION': return { kind: 'error', message: 'Não foi possível consultar esta localização.' };
    default: {
      const hasIndex = [assessment.overall, assessment.theft, assessment.robbery].some(s => s !== null && s.index !== null);
      return { kind: hasIndex ? 'success' : 'unavailable', assessment,
        message: hasIndex ? '' : 'Ainda não temos dados suficientes para avaliar esta região.' };
    }
  }
}

function errorMessage(error: unknown): string {
  const code = error instanceof RiskClientError ? error.code : 'OFFLINE';
  switch (code) {
    case 'CONFIGURATION': return 'Configure a conexão de desenvolvimento antes de consultar.';
    case 'LOCATION_PERMISSION': return 'Permissão de localização não concedida. Você pode usar o ponto de desenvolvimento.';
    case 'LOCATION_UNAVAILABLE': return 'Não foi possível obter a localização atual. Tente novamente.';
    case 'INVALID_LOCATION': return 'Não foi possível consultar esta localização.';
    case 'MALFORMED_RESPONSE': return 'A resposta recebida não pôde ser validada. Tente novamente mais tarde.';
    case 'SERVICE_UNAVAILABLE': return 'Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.';
    default: return 'Não conseguimos consultar os dados agora. Tente novamente em alguns instantes.';
  }
}

// No history is retained. A callback supplies only the current transient map point.
export function createQueryController(publish: (state: QueryState) => void,
  query: (point: Coordinates, signal: AbortSignal) => Promise<Assessment>,
  publishPoint: (point: Coordinates | null) => void = () => {}) {
  let current: AbortController | undefined;
  return {
    cancel() { current?.abort(); publishPoint(null); },
    async run(locate: (signal: AbortSignal) => Promise<Coordinates>) {
      current?.abort();
      const request = new AbortController();
      current = request;
      publishPoint(null);
      publish({ kind: 'loading' });
      try {
        const point = await locate(request.signal);
        if (request.signal.aborted) return;
        publishPoint(point);
        const result = await query(point, request.signal);
        if (!request.signal.aborted) publish(assessmentState(result));
      } catch (error) {
        if (!request.signal.aborted) publish({ kind: 'error', message: errorMessage(error) });
      }
    },
  };
}
