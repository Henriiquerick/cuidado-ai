import { useEffect, useRef, useState } from 'react';
import { Platform, StyleSheet, Text, TextInput, View } from 'react-native';
import Constants from 'expo-constants';
import { apiBaseUrl } from '@/risk/client';
import type { Assessment } from '@/risk/contract';
import ActionButton from './action-button';
import { createFeedbackSubmission, FEEDBACK_CONFIRMATION, feedbackReasons, prepareComment, previewFeedbackChoice, validFeedbackReason } from '@/experience/feedback';
import type { FeedbackReason } from '@/experience/feedback';

export default function FeedbackPanel({ status }: { status: Assessment['status'] }) {
  const [helpful, setHelpful] = useState<boolean | null>(null);
  const [reason, setReason] = useState<FeedbackReason | null>(null);
  const [comment, setComment] = useState('');
  const [invalid, setInvalid] = useState(false);
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');
  const [confirmation, setConfirmation] = useState(false);
  const [submission] = useState(createFeedbackSubmission);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (state !== 'sent') return;
    const timer = setTimeout(() => setConfirmation(false), 8000);
    return () => clearTimeout(timer);
  }, [state]);
  const locked = state === 'sending' || state === 'sent';
  const choose = (value: boolean) => {
    if (locked) return;
    if (value !== helpful) setReason(null);
    setHelpful(value); setInvalid(false);
  };
  const send = async () => {
    if (helpful === null || !validFeedbackReason(helpful, reason)) return;
    let normalizedComment: string | null;
    try { normalizedComment = prepareComment(comment); }
    catch { setInvalid(true); return; }
    try {
      await submission.run(async () => {
        setInvalid(false); setState('sending');
        const abort = new AbortController();
        request.current = abort;
        const timer = setTimeout(() => abort.abort(), 15000);
        try {
          const base = apiBaseUrl(process.env.EXPO_PUBLIC_RISK_API_URL);
          if (!base.startsWith('https://')) throw new Error('UNAVAILABLE');
          const response = await fetch(`${base}/v1/feedback`, { method: 'POST', signal: abort.signal,
            credentials: 'omit', redirect: 'error', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ...previewFeedbackChoice(helpful, reason), app_version: Constants.expoConfig?.version ?? '1.0.0',
              platform: Platform.OS, assessment_status: status, comment: normalizedComment }) });
          if (response.status === 400) throw new Error('INVALID_FEEDBACK');
          if (response.status !== 201 || (await response.json()).status !== 'RECEIVED') throw new Error('UNAVAILABLE');
          setComment(''); setConfirmation(true); setState('sent');
        } finally { clearTimeout(timer); request.current = null; }
      });
    } catch (error) {
      if (error instanceof Error && error.message === 'INVALID_FEEDBACK') { setInvalid(true); setState('idle'); }
      else setState('error');
    }
  };
  return <View style={styles.panel} accessibilityState={{ busy: state === 'sending' }}>
    <Text accessibilityRole="header" style={styles.heading}>Esta informação foi útil?</Text>
    <Text style={styles.body}>Sua opinião ajuda a melhorar a experiência. O envio é opcional.</Text>
    <View style={styles.choices}>
      <View style={styles.choice}><ActionButton label={helpful === true ? '✓ Sim' : 'Sim'} selected={helpful === true} disabled={locked} onPress={() => choose(true)} /></View>
      <View style={styles.choice}><ActionButton secondary label={helpful === false ? '✓ Não' : 'Não'} selected={helpful === false} disabled={locked} onPress={() => choose(false)} /></View>
    </View>
    {helpful !== null && <>
      <Text style={styles.body}>Por quê? (opcional)</Text>
      {feedbackReasons(helpful).map(([code, label]) => <ActionButton secondary key={code} label={`${reason === code ? '✓ ' : ''}${label}`}
        selected={reason === code} disabled={locked} onPress={() => setReason(reason === code ? null : code)} />)}
      <Text style={styles.body}>Comentário opcional — até 500 caracteres</Text>
      <Text style={styles.note}>Não inclua nomes, contatos, localização ou identificadores. Use somente texto, sem HTML.</Text>
      <TextInput accessibilityLabel="Comentário opcional" accessibilityHint="Até 500 caracteres, sem dados pessoais ou localização"
        multiline maxLength={500} value={comment} editable={!locked}
        onChangeText={text => { setComment(text); setInvalid(false); }} style={styles.input} />
      <Text style={styles.note}>{Array.from(comment).length}/500 caracteres</Text>
      {invalid && <Text style={styles.body} accessibilityLiveRegion="polite">Revise o motivo e o comentário: até 500 caracteres, sem HTML, dados pessoais, localização ou identificadores.</Text>}
      <ActionButton label={state === 'sending' ? 'Enviando…' : state === 'sent' ? 'Feedback enviado' : 'Enviar feedback'} disabled={locked} onPress={() => void send()} />
    </>}
    <View accessibilityLiveRegion="polite">
      {state === 'sent' && <Text style={styles.confirmation}>{confirmation ? FEEDBACK_CONFIRMATION : 'Feedback recebido. Você pode continuar consultando a região.'}</Text>}
      {state === 'error' && <Text style={styles.body}>Não foi possível confirmar o envio. Se tentar novamente, um envio anterior pode já ter sido recebido.</Text>}
    </View>
  </View>;
}
const styles = StyleSheet.create({
  panel: { padding: 22, borderRadius: 22, borderWidth: 1, borderColor: '#DCE4E7', backgroundColor: '#FFFFFF', gap: 14 },
  heading: { fontSize: 20, lineHeight: 28, fontWeight: '600', color: '#183B4E' },
  body: { fontSize: 16, lineHeight: 25, color: '#354B58' },
  note: { fontSize: 14, lineHeight: 22, color: '#526773' },
  choices: { flexDirection: 'row', gap: 12 }, choice: { flex: 1 },
  input: { borderWidth: 1, borderColor: '#60757D', borderRadius: 12, padding: 14, minHeight: 100, fontSize: 16, lineHeight: 25,
    color: '#193E4C', backgroundColor: '#FFFFFF', textAlignVertical: 'top' },
  confirmation: { padding: 14, borderRadius: 12, backgroundColor: '#E9F2F3', color: '#315966', fontSize: 16, lineHeight: 25 },
});
