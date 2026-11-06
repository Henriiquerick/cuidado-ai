import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import type { QueryState } from '@/risk/controller';
import type { Scope } from '@/risk/contract';
import { dateLabel, indexLabel } from '@/risk/presentation';
import { COMPARISON_NOTICE, HISTORICAL_NOTICE, INSUFFICIENT, presentScope, SUPPORTED_COPY } from '@/experience/presentation-policy-v0.1';
import ActionButton from './action-button';
import GuidancePanel from './guidance-panel';
import BrandIcon from './brand-icon';
import ConcentrationMark from './concentration-mark';
import { color, layout, radius, semantic, shadow, space, type } from '@/design/tokens';
import { periodLabel } from '@/design/period-label';
import Disclosure from './disclosure';
import { selectGuidance } from '@/experience/guidance-v1';
import { queryCopy } from '@/design/query-copy';
import { memo } from 'react';

function Category({ title, scope }: { title: string; scope: Scope | null }) {
  const presentation = presentScope(scope);
  const visual = presentation.band ? semantic[presentation.band.code] : semantic.insufficient;
  return <View style={styles.category} accessible accessibilityLabel={`${title}. ${presentation.label}. ${presentation.available ? SUPPORTED_COPY : INSUFFICIENT.description}`}>
    <View style={styles.categoryHeader}>
      <BrandIcon name={title === 'Furtos' ? 'phone' : 'robbery'} size={20} />
      <Text style={styles.categoryTitle}>{title}</Text>
    </View>
    <ConcentrationMark band={presentation.band?.code ?? null} />
    <Text style={[styles.categoryLabel, { color: visual.ink }]}>{presentation.band?.shortLabel ?? presentation.label}</Text>
    <Text style={styles.small}>{presentation.available ? 'Concentração histórica' : 'Ainda sem suporte para esta categoria'}</Text>
  </View>;
}

function RiskPanel({ state, details, onToggleDetails }: {
  state: QueryState; details: boolean; onToggleDetails: () => void;
}) {
  const assessment = 'assessment' in state ? state.assessment : null;
  const observed = assessment?.status === 'ASSESSMENT_AVAILABLE' || assessment?.status === 'ASSESSMENT_PARTIAL';
  const overall = presentScope(assessment?.overall ?? null);
  const visual = overall.band ? semantic[overall.band.code] : semantic.insufficient;
  const guidanceScope = (scope: Scope | null) => {
    const presentation = presentScope(scope);
    return { band: presentation.band?.code ?? null, available: presentation.available, confidence: scope?.confidence ?? null };
  };
  const input = { overall: guidanceScope(assessment?.overall ?? null), theft: guidanceScope(assessment?.theft ?? null), robbery: guidanceScope(assessment?.robbery ?? null) };
  const guidance = selectGuidance(input);
  return <View style={styles.panel}>
    <View>
      {state.kind === 'idle' && <View style={styles.empty}>
        <BrandIcon name="compass" size={32} tint={color.info} />
        <Text style={styles.title}>Veja como está esta região</Text>
        <Text style={styles.body}>Use sua localização para consultar os registros históricos de celulares desta área.</Text>
      </View>}
      {state.kind === 'loading' && <View style={styles.loading} aria-busy accessibilityLiveRegion="polite" accessibilityState={{ busy: true }}>
        <View aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><ActivityIndicator color={color.brand} /></View>
        <View style={styles.loadingText}><Text style={styles.categoryTitle}>Consultando sua região…</Text>
          <Text style={styles.small}>Buscando os registros históricos.</Text></View>
      </View>}
      {!observed && 'message' in state && state.message !== '' && <View style={styles.empty} accessibilityLiveRegion="polite">
        <BrandIcon name="info" tint={color.textMuted} size={32} />
        <Text style={styles.categoryTitle}>{state.kind === 'error' ? 'Vamos tentar de novo?' : 'Ainda sem dados para esta leitura'}</Text>
        <Text style={styles.body}>{queryCopy(state.message)}</Text>
      </View>}
      {observed && assessment && <>
        <View style={[styles.hero, { backgroundColor: visual.surface, borderLeftColor: visual.ink }]}>
          <Text style={styles.eyebrow}>NESTA REGIÃO</Text>
          <View accessible accessibilityLabel={`Geral. ${overall.label}. ${overall.description}`} style={styles.heroContent}>
            <ConcentrationMark band={overall.band?.code ?? null} />
            <Text style={[styles.heroTitle, { color: visual.ink }]}>{overall.band?.shortLabel ?? overall.label}</Text>
            {overall.band && <Text style={styles.body}>Concentração histórica</Text>}
          </View>
          {assessment.reference.start && assessment.reference.end && <View style={styles.periodRow}>
            <BrandIcon name="calendar" size={18} tint={color.textSecondary} />
            <Text style={styles.small}>Registros históricos · {periodLabel(assessment.reference.start, assessment.reference.end)}</Text>
          </View>}
        </View>
        <GuidancePanel input={input} />
        <View style={styles.categories}>
          <Category title="Furtos" scope={assessment.theft} />
          <Category title="Roubos" scope={assessment.robbery} />
        </View>
      </>}
    </View>
    {!observed && assessment?.reference.start && assessment.reference.end && <Text style={styles.period}>
      Dados históricos: {dateLabel(assessment.reference.start)} – {dateLabel(assessment.reference.end)}
    </Text>}
    {observed && assessment && <>
      <Disclosure title="Entenda esta avaliação">
        <Text style={styles.body}>{guidance.explanation}</Text>
        {guidance.limitation && <Text style={styles.body}>{guidance.limitation}</Text>}
        {guidance.basis.map(text => <Text key={text} style={styles.body}>{text}</Text>)}
      </Disclosure>
      <ActionButton variant="tertiary" icon="info" label={details ? 'Ocultar detalhes' : 'Ver detalhes'} expanded={details}
        hint="Mostra índices relativos, suporte dos dados e período analisado" onPress={onToggleDetails} />
      {details && <View style={styles.details}>
        {assessment.reference.start && assessment.reference.end && <Text style={styles.period}>Dados históricos: {dateLabel(assessment.reference.start)} – {dateLabel(assessment.reference.end)}</Text>}
        <Text accessibilityRole="header" style={styles.categoryTitle}>Leitura simples</Text>
        <Text style={styles.body}>{HISTORICAL_NOTICE}</Text>
        <Text accessibilityRole="header" style={styles.categoryTitle}>Dados históricos</Text>
        <Text style={styles.small}>Registros públicos agregados de celulares da SSP-SP, no período indicado nesta consulta.</Text>
        {([['Geral', assessment.overall], ['Furtos', assessment.theft], ['Roubos', assessment.robbery]] as const).map(([name, scope]) =>
          <View key={name} style={styles.detailRow}>
            <Text style={styles.detailLabel}>{name}</Text>
            <Text style={styles.body}>{scope?.index != null ? `Índice histórico: ${indexLabel(scope)}` : 'Dados insuficientes nesta categoria'}</Text>
            <Text style={styles.small}>Suporte dos dados: {presentScope(scope).available ? SUPPORTED_COPY : INSUFFICIENT.description}</Text>
          </View>)}
        <Text accessibilityRole="header" style={styles.categoryTitle}>Limitações</Text>
        <Text style={styles.small}>Os registros podem ser incompletos e não descrevem as condições neste momento.</Text>
        <Text style={styles.small}>Dados insuficientes não significam ausência de ocorrências.</Text>
        <Text accessibilityRole="header" style={styles.categoryTitle}>Metodologia resumida</Text>
        <Text style={styles.small}>As faixas resumem a concentração histórica relativa entre áreas com dados suficientes. As orientações são selecionadas a partir dessas faixas e da disponibilidade de cada categoria; não alteram os índices.</Text>
        <Text style={styles.small}>{COMPARISON_NOTICE}</Text>
      </View>}
    </>}
    <View style={styles.notice}><BrandIcon name="info" size={18} tint={color.textMuted} /><Text style={styles.noticeText}>{HISTORICAL_NOTICE}</Text></View>
  </View>;
}
// Camera changes keep state/details/callback identities: don't rebuild the result tree.
export default memo(RiskPanel);

const styles = StyleSheet.create({
  panel: { gap: space.sm },
  eyebrow: { ...type.label, color: color.textSecondary },
  title: { ...type.h1, color: color.brand },
  body: { ...type.body, color: color.textSecondary, flexShrink: 1 },
  hero: { ...shadow.card, borderRadius: radius.lg, padding: space.xl, gap: space.md, borderLeftWidth: space.xxs },
  heroContent: { gap: space.sm }, heroTitle: { ...type.display },
  categories: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, marginTop: space.lg },
  category: { flexGrow: 1, flexBasis: layout.categoryMinWidth, minWidth: 0, gap: space.xs, padding: space.md, borderWidth: 1,
    borderColor: color.border, backgroundColor: color.surface, borderRadius: radius.lg },
  categoryHeader: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  categoryTitle: { ...type.h3, color: color.brand, flexShrink: 1 }, categoryLabel: { ...type.h2 },
  small: { ...type.caption, color: color.textSecondary, flexShrink: 1 },
  period: { ...type.caption, color: color.textMuted, marginTop: space.xs },
  periodRow: { flexDirection: 'row', gap: space.xs, alignItems: 'center' },
  details: { gap: space.md, backgroundColor: color.surface, padding: space.lg, borderRadius: radius.lg },
  detailRow: { gap: space.xxs, borderTopWidth: 1, borderTopColor: color.border, paddingTop: space.sm },
  detailLabel: { ...type.h3, color: color.brand },
  notice: { flexDirection: 'row', gap: space.xs, alignItems: 'flex-start' }, noticeText: { ...type.caption, color: color.textMuted, flex: 1 },
  empty: { backgroundColor: color.surfaceMuted, borderRadius: radius.lg, padding: space.xl, gap: space.sm },
  loading: { minHeight: layout.statusMinHeight, flexDirection: 'row', alignItems: 'center', gap: space.md, padding: space.xl, backgroundColor: color.infoSoft, borderRadius: radius.lg },
  loadingText: { flex: 1, gap: space.xxs },
});
