// Explicit local integration check using the same client as the screen, synthetic DEV point only.
import { devCoordinates, fetchAssessment, apiBaseUrl } from '../src/risk/client.ts';
import { assessmentState } from '../src/risk/controller.ts';

const base = apiBaseUrl(process.env.EXPO_PUBLIC_RISK_API_URL);
const point = devCoordinates(process.env.EXPO_PUBLIC_RISK_DEV_LATITUDE, process.env.EXPO_PUBLIC_RISK_DEV_LONGITUDE);
const started = performance.now();
try {
  const result = await fetchAssessment(base, point);
  console.log(JSON.stringify({ api: base, request: 'GET /v1/risk/location (configured synthetic DEV point)',
    duration_ms: performance.now() - started, state: assessmentState(result).kind, response: result }, null, 2));
} catch {
  console.error('Development API integration failed; verify configuration and readiness.');
  process.exitCode = 1;
}
