import { useState } from 'react';
import { Platform, Text, View } from 'react-native';
import Constants from 'expo-constants';
import { apiBaseUrl } from '@/risk/client';
import type { Assessment } from '@/risk/contract';
import ActionButton from './action-button';

const REASONS = [['NOT_UNDERSTOOD', 'Não entendi a informação'], ['INCORRECT_DATA', 'Os dados parecem incorretos'],
  ['MORE_DETAILS', 'Queria mais detalhes'], ['MAP_UNHELPFUL', 'O mapa não ajudou'], ['USEFUL', 'A informação foi útil'], ['OTHER', 'Outro']] as const;

export default function FeedbackPanel({ status }: { status: Assessment['status'] }) {
  const [helpful, setHelpful] = useState<boolean | null>(null);
  const [reason, setReason] = useState<string | null>(null);
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');
  if (state === 'sent') return <Text>Obrigado pelo feedback!</Text>;
  const send = async () => {
    setState('sending');
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), 15000);
    try {
      const base = apiBaseUrl(process.env.EXPO_PUBLIC_RISK_API_URL);
      if (!base.startsWith('https://')) throw new Error();
      const response = await fetch(`${base}/v1/feedback`, { method: 'POST', signal: abort.signal,
        credentials: 'omit', redirect: 'error', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ helpful, reason_code: reason, app_version: Constants.expoConfig?.version ?? '1.0.0',
          platform: Platform.OS, assessment_status: status }) });
      if (response.status !== 201 || (await response.json()).status !== 'RECEIVED') throw new Error();
      setState('sent');
    } catch { setState('error'); } finally { clearTimeout(timer); }
  };
  return <View style={{ gap: 10 }}>
    <Text accessibilityRole="header">Esta informação foi útil?</Text>
    <ActionButton label={helpful === true ? '✓ Sim' : 'Sim'} disabled={state === 'sending'} onPress={() => setHelpful(true)} />
    <ActionButton secondary label={helpful === false ? '✓ Não' : 'Não'} disabled={state === 'sending'} onPress={() => setHelpful(false)} />
    {helpful !== null && <>
      <Text>Por quê? (opcional)</Text>
      {REASONS.map(([code, label]) => <ActionButton secondary key={code} label={`${reason === code ? '✓ ' : ''}${label}`}
        disabled={state === 'sending'} onPress={() => setReason(reason === code ? null : code)} />)}
      <ActionButton label={state === 'sending' ? 'Enviando…' : 'Enviar feedback'} disabled={state === 'sending'} onPress={() => void send()} />
    </>}
    {state === 'error' && <Text accessibilityLiveRegion="polite">Não foi possível enviar. Tente novamente.</Text>}
  </View>;
}
