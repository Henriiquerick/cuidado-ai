import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import type { QueryState } from '@/risk/controller';
import type { Scope } from '@/risk/contract';
import { dateLabel, indexLabel } from '@/risk/presentation';
import { COMPARISON_NOTICE, HISTORICAL_NOTICE, INSUFFICIENT, presentScope, SUPPORTED_COPY } from '@/experience/presentation-policy-v0.1';
import ActionButton from './action-button';

function Category({ title, scope }: { title: string; scope: Scope | null }) {
  const presentation = presentScope(scope);
  return <View style={styles.category} accessible accessibilityLabel={`${title}. ${presentation.label}. ${presentation.available ? SUPPORTED_COPY : INSUFFICIENT.description}`}>
    <View style={styles.categoryHeader}>
      <Text style={[styles.symbol, { color: presentation.color }]} importantForAccessibility="no" accessibilityElementsHidden>{presentation.symbol}</Text>
      <Text style={styles.categoryTitle}>{title}</Text>
    </View>
    <Text style={[styles.categoryLabel, { color: presentation.color }]}>{presentation.label}</Text>
    {!presentation.available && <Text style={styles.small}>{INSUFFICIENT.description}</Text>}
  </View>;
}

export default function RiskPanel({ state, details, onToggleDetails }: {
  state: QueryState; details: boolean; onToggleDetails: () => void;
}) {
  const assessment = 'assessment' in state ? state.assessment : null;
  const observed = assessment?.status === 'ASSESSMENT_AVAILABLE' || assessment?.status === 'ASSESSMENT_PARTIAL';
  const overall = presentScope(assessment?.overall ?? null);
  return <View style={styles.panel}>
    <Text style={styles.eyebrow}>NESTA REGIÃO</Text>
    <View accessibilityLiveRegion="polite">
      {state.kind === 'idle' && <>
        <Text style={styles.title}>Conheça o contexto da sua região</Text>
        <Text style={styles.body}>Use sua localização para consultar os registros históricos de celulares desta área.</Text>
      </>}
      {state.kind === 'loading' && <View style={styles.loading}>
        <ActivityIndicator color="#183B4E" accessibilityLabel="Consulta em andamento" />
        <Text style={styles.body}>Consultando os dados históricos…</Text>
      </View>}
      {'message' in state && state.message !== '' && <View style={styles.message}>
        <Text style={styles.messageSymbol} importantForAccessibility="no" accessibilityElementsHidden>ⓘ</Text>
        <Text style={styles.body}>{state.message}</Text>
      </View>}
      {observed && assessment && <>
        <View style={[styles.hero, { backgroundColor: overall.background }]} accessible
          accessibilityLabel={`Geral. ${overall.label}. ${overall.description}`}>
          <Text style={[styles.heroSymbol, { color: overall.color }]} importantForAccessibility="no" accessibilityElementsHidden>{overall.symbol}</Text>
          <Text style={[styles.heroTitle, { color: overall.color }]}>{overall.label}</Text>
          <Text style={styles.body}>{overall.description}</Text>
        </View>
        {overall.available && <Text style={styles.support}>{SUPPORTED_COPY}</Text>}
        <View style={styles.categories}>
          <Category title="Furtos" scope={assessment.theft} />
          <Category title="Roubos" scope={assessment.robbery} />
        </View>
      </>}
    </View>
    {assessment?.reference.start && assessment.reference.end && <Text style={styles.period}>
      Dados históricos: {dateLabel(assessment.reference.start)} – {dateLabel(assessment.reference.end)}
    </Text>}
    {observed && assessment && <>
      <ActionButton secondary label={details ? 'Ocultar detalhes' : 'Ver detalhes'} expanded={details}
        hint="Mostra índices relativos, suporte dos dados e período analisado" onPress={onToggleDetails} />
      {details && <View style={styles.details}>
        <Text style={styles.categoryTitle}>Entenda esta leitura</Text>
        <Text style={styles.body}>{HISTORICAL_NOTICE}</Text>
        {([['Geral', assessment.overall], ['Furtos', assessment.theft], ['Roubos', assessment.robbery]] as const).map(([name, scope]) =>
          <View key={name} style={styles.detailRow}>
            <Text style={styles.detailLabel}>{name}</Text>
            <Text style={styles.body}>{scope?.index != null ? `Índice histórico: ${indexLabel(scope)}` : 'Dados insuficientes nesta categoria'}</Text>
            <Text style={styles.small}>Suporte dos dados: {presentScope(scope).available ? SUPPORTED_COPY : INSUFFICIENT.description}</Text>
          </View>)}
        <Text style={styles.small}>{COMPARISON_NOTICE}</Text>
        <Text style={styles.small}>Os registros podem ser incompletos e não descrevem as condições neste momento.</Text>
      </View>}
    </>}
    <Text style={styles.notice}>{HISTORICAL_NOTICE}</Text>
  </View>;
}

const styles = StyleSheet.create({
  panel: { backgroundColor: '#FFFFFF', borderRadius: 28, padding: 22, gap: 18, borderWidth: 1, borderColor: '#E2E7E7' },
  eyebrow: { fontSize: 12, fontWeight: '700', letterSpacing: 1.7, color: '#526773' },
  title: { fontSize: 27, fontWeight: '600', lineHeight: 34, color: '#183B4E', marginBottom: 12 },
  body: { fontSize: 16, lineHeight: 25, color: '#354B58', flexShrink: 1 },
  hero: { borderRadius: 20, padding: 20, gap: 12 }, heroSymbol: { fontSize: 27 },
  heroTitle: { fontSize: 27, fontWeight: '700', lineHeight: 35 },
  support: { fontSize: 14, lineHeight: 22, color: '#526773', marginTop: 12 },
  categories: { flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginTop: 20 },
  category: { flexGrow: 1, flexBasis: 160, gap: 8, padding: 16, borderWidth: 1, borderColor: '#DCE4E7', borderRadius: 18 },
  categoryHeader: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  categoryTitle: { fontSize: 18, fontWeight: '600', lineHeight: 26, color: '#183B4E' },
  symbol: { fontSize: 20 }, categoryLabel: { fontSize: 17, fontWeight: '600', lineHeight: 25 },
  small: { fontSize: 14, lineHeight: 22, color: '#526773' },
  period: { fontSize: 14, lineHeight: 22, color: '#526773' },
  details: { gap: 16, backgroundColor: '#F4F7F7', padding: 18, borderRadius: 18 },
  detailRow: { gap: 5, borderTopWidth: 1, borderTopColor: '#DCE4E7', paddingTop: 14 },
  detailLabel: { fontWeight: '600', fontSize: 16, color: '#183B4E' },
  notice: { fontSize: 14, lineHeight: 22, color: '#526773' },
  message: { flexDirection: 'row', alignItems: 'flex-start', gap: 12, paddingVertical: 12 },
  messageSymbol: { fontSize: 22, color: '#526773' },
  loading: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 20 },
});
