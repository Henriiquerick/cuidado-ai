import { apiBaseUrl } from '../risk/client.ts';
import type { Assessment } from '../risk/contract.ts';
import type { FeedbackInput } from './feedback-session.ts';

export async function sendFeedback(baseUrl: string | undefined, input: FeedbackInput, status: Assessment['status'],
  appVersion: string, platform: string, signal: AbortSignal, transport: typeof fetch = fetch): Promise<void> {
  const base = apiBaseUrl(baseUrl);
  if (!base.startsWith('https://')) throw new Error('UNAVAILABLE');
  const response = await transport(`${base}/v1/feedback`, { method: 'POST', signal,
    credentials: 'omit', redirect: 'error', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...input, app_version: appVersion, platform, assessment_status: status }) });
  if (response.status === 400) throw new Error('INVALID_FEEDBACK');
  if (response.status !== 201 || (await response.json()).status !== 'RECEIVED') throw new Error('UNAVAILABLE');
}
