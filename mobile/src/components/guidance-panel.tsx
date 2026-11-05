import { StyleSheet, Text, View } from 'react-native';
import { selectGuidance } from '@/experience/guidance-v1';
import type { GuidanceInput } from '@/experience/guidance-v1';
import { color, radius, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';
import { useState } from 'react';
import ActionButton from './action-button';

export default function GuidancePanel({ input }: { input: GuidanceInput }) {
  const guidance = selectGuidance(input);
  const [expanded, setExpanded] = useState(false);
  return <View style={styles.section}>
    <View style={styles.card}>
      <View style={styles.headingRow}><View style={styles.icon}><BrandIcon name="compass" tint={color.onBrand} /></View>
        <Text accessibilityRole="header" style={styles.heading}>Como se cuidar agora</Text></View>
      {guidance.recommendations.slice(0, 2).map((item, index) => <View key={item.code} style={styles.item} accessible
        accessibilityLabel={`${item.title}. ${item.text}`}>
        <View style={styles.numberBadge} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden><Text style={styles.number}>{index + 1}</Text></View>
        <View style={styles.content}><Text style={styles.title}>{item.title}</Text>{expanded && <Text style={styles.body}>{item.text}</Text>}</View>
      </View>)}
      <ActionButton variant="tertiary" label={expanded ? 'Recolher explicação' : 'Entenda esta avaliação'} expanded={expanded} onPress={() => setExpanded(value => !value)} />
      {expanded && <>
        <Text accessibilityRole="header" style={styles.heading}>O que isso significa?</Text>
        <Text style={styles.body}>{guidance.explanation}</Text>
        {guidance.limitation && <Text style={styles.body}>{guidance.limitation}</Text>}
        {guidance.basis.map(text => <Text key={text} style={styles.body}>{text}</Text>)}
        {guidance.recommendations.slice(2).map(item => <View key={item.code}><Text style={styles.title}>{item.title}</Text><Text style={styles.body}>{item.text}</Text></View>)}
        <Text style={styles.note}>{guidance.notice}</Text>
      </>}
    </View>
  </View>;
}
const styles = StyleSheet.create({
  section: { gap: space.sm, marginTop: space.xl },
  headingRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  heading: { ...type.h2, color: color.brand, flexShrink: 1 },
  body: { ...type.body, color: color.textSecondary },
  card: { backgroundColor: color.tealSoft, borderRadius: radius.lg, padding: space.lg, gap: space.lg, marginTop: space.xs },
  icon: { padding: space.xs, backgroundColor: color.teal, borderRadius: radius.md },
  item: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' },
  numberBadge: { minWidth: space.xxl, minHeight: space.xxl, padding: space.xxs, backgroundColor: color.surface, borderRadius: radius.sm, alignItems: 'center' },
  number: { ...type.h3, color: color.teal },
  content: { flex: 1, gap: space.xxs }, title: { ...type.h3, color: color.brand },
  note: { ...type.caption, color: color.textMuted },
});
