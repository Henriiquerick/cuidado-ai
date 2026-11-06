import { StyleSheet, Text, TextInput, View } from 'react-native';
import { color, layout, radius, space, type } from '@/design/tokens';
import { FEEDBACK_CONFIRMATION, feedbackReasons } from '@/experience/feedback';
import type { FeedbackReason } from '@/experience/feedback';
import ActionButton from './action-button';
import BrandIcon from './brand-icon';

export type FeedbackFormProps = {
  helpful: boolean | null; reason: FeedbackReason | null; comment: string; commentExpanded: boolean;
  state: 'idle' | 'sending' | 'sent' | 'error'; invalid: boolean; confirmation: boolean;
  onChoose: (value: boolean) => void; onReason: (value: FeedbackReason) => void;
  onComment: (value: string) => void; onExpandComment: () => void; onSend: () => void;
};

// Pure view: progressive disclosure does not change payloads, validation or taxonomy.
export default function FeedbackForm(props: FeedbackFormProps) {
  const { helpful, reason, comment, commentExpanded, state, invalid, confirmation } = props;
  const locked = state === 'sending' || state === 'sent';
  return <View style={styles.panel} accessibilityState={{ busy: state === 'sending' }} aria-busy={state === 'sending'}>
    {state !== 'sent' && <View style={styles.headingRow}><BrandIcon name="feedback" tint={color.info} />
      <Text accessibilityRole="header" style={styles.heading}>Esta informação foi útil?</Text></View>}
    {state !== 'sent' && <>
      <Text style={styles.note}>Sua opinião ajuda o Cuidado Aí. Participar é opcional.</Text>
      <View style={styles.choices}>
        <View style={styles.choice}><ActionButton secondary label="Sim" selected={helpful === true} disabled={locked} onPress={() => props.onChoose(true)} /></View>
        <View style={styles.choice}><ActionButton secondary label="Não" selected={helpful === false} disabled={locked} onPress={() => props.onChoose(false)} /></View>
      </View>
      {helpful !== null && <View style={styles.progression}>
        <Text style={styles.subheading}>O que fez a diferença?</Text>
        <Text style={styles.note}>Escolha um motivo, se quiser.</Text>
        <View style={styles.reasons}>{feedbackReasons(helpful).map(([code, label]) =>
          <ActionButton secondary key={code} label={label} selected={reason === code} disabled={locked} onPress={() => props.onReason(code)} />)}</View>
        <ActionButton variant="tertiary" icon="feedback" label={commentExpanded ? 'Ocultar comentário' : comment ? 'Editar comentário adicionado' : 'Adicionar comentário (opcional)'}
          expanded={commentExpanded} disabled={locked} onPress={props.onExpandComment} />
        {commentExpanded && <View style={styles.comment}>
          <Text style={styles.subheading}>Comentário opcional</Text>
          <Text style={styles.note}>Até 500 caracteres. Sem nomes, contatos, localização, identificadores ou HTML.</Text>
          <TextInput accessibilityLabel="Comentário opcional" accessibilityHint="Até 500 caracteres, sem dados pessoais ou localização"
            multiline maxLength={500} value={comment} editable={!locked} onChangeText={props.onComment} style={styles.input} />
          <Text style={styles.counter}>{Array.from(comment).length}/500 caracteres</Text>
        </View>}
        {invalid && <Text style={styles.error} accessibilityLiveRegion="polite">Revise o motivo e o comentário: até 500 caracteres, sem HTML, dados pessoais, localização ou identificadores.</Text>}
        <ActionButton label={state === 'sending' ? 'Enviando…' : 'Enviar feedback'} loading={state === 'sending'} disabled={locked} onPress={props.onSend} />
      </View>}
    </>}
    <View accessibilityLiveRegion="polite">
      {state === 'sent' && <View style={styles.success}><BrandIcon name="check" tint={color.success} />
        <Text style={styles.successText}>{confirmation ? FEEDBACK_CONFIRMATION : 'Feedback recebido. Obrigado por participar!'}</Text></View>}
      {state === 'error' && <Text style={styles.error}>Não foi possível confirmar o envio. Se tentar novamente, um envio anterior pode já ter sido recebido.</Text>}
    </View>
  </View>;
}
const styles = StyleSheet.create({
  panel: { padding: space.lg, borderRadius: radius.lg, backgroundColor: color.surface, borderWidth: 1, borderColor: color.border, gap: space.sm },
  headingRow: { flexDirection: 'row', gap: space.sm, alignItems: 'center' },
  heading: { ...type.h2, color: color.brand, flexShrink: 1 }, subheading: { ...type.h3, color: color.brand },
  note: { ...type.caption, color: color.textMuted }, choices: { flexDirection: 'row', gap: space.sm }, choice: { flex: 1 },
  progression: { gap: space.sm, paddingTop: space.xs }, reasons: { gap: space.xs }, comment: { gap: space.xs },
  input: { ...type.body, borderWidth: 1, borderColor: color.controlBorder, borderRadius: radius.md, padding: space.md,
    minHeight: layout.commentHeight, color: color.text, backgroundColor: color.surface, textAlignVertical: 'top' },
  counter: { ...type.caption, color: color.textMuted, alignSelf: 'flex-end' },
  success: { flexDirection: 'row', alignItems: 'flex-start', gap: space.sm, padding: space.sm, borderRadius: radius.md, backgroundColor: color.successSoft },
  successText: { ...type.body, color: color.success, flex: 1 },
  error: { ...type.caption, color: color.error, backgroundColor: color.errorSoft, padding: space.sm, borderRadius: radius.sm },
});
