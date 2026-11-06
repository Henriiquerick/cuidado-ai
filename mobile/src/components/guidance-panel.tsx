import { StyleSheet, Text, View } from 'react-native';
import { selectGuidance } from '@/experience/guidance-v1';
import type { GuidanceInput } from '@/experience/guidance-v1';
import { color, radius, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';
import { useState } from 'react';
import ActionButton from './action-button';
import { quickGuidance } from '@/design/quick-guidance';

export default function GuidancePanel({ input }: { input: GuidanceInput }) {
  const [expanded, setExpanded] = useState(false);
  return <GuidanceContent input={input} expanded={expanded} onToggle={() => setExpanded(value => !value)} />;
}
export function GuidanceContent({ input, expanded, onToggle }: { input: GuidanceInput; expanded: boolean; onToggle: () => void }) {
  const guidance = selectGuidance(input);
  return <View style={styles.section}>
    <View style={styles.card}>
      <View style={styles.headingRow}><View style={styles.icon}><BrandIcon name="compass" tint={color.onBrand} /></View>
        <Text accessibilityRole="header" style={styles.heading}>Como se cuidar agora</Text></View>
      {guidance.recommendations.slice(0, 2).map(item => <View key={item.code} style={styles.item}>
        <BrandIcon name={quickGuidance[item.code].icon} tint={color.teal} size={20} />
        <View style={styles.content}><Text style={styles.title}>{item.title}</Text><Text style={styles.body}>{quickGuidance[item.code].text}</Text></View>
      </View>)}
      <ActionButton variant="tertiary" label={expanded ? 'Recolher orientações' : 'Ver mais orientações'} expanded={expanded} onPress={onToggle} />
      {expanded && <>
        {guidance.recommendations.map(item => <View key={item.code} style={styles.content}><Text style={styles.title}>{item.title}</Text><Text style={styles.body}>{item.text}</Text></View>)}
        <Text style={styles.note}>{guidance.notice}</Text>
      </>}
    </View>
  </View>;
}
const styles = StyleSheet.create({
  section: { gap: space.sm, marginTop: space.md },
  headingRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  heading: { ...type.h2, color: color.brand, flexShrink: 1 },
  body: { ...type.body, color: color.textSecondary },
  card: { backgroundColor: color.tealSoft, borderRadius: radius.lg, padding: space.lg, gap: space.lg, marginTop: space.xs },
  icon: { padding: space.xs, backgroundColor: color.teal, borderRadius: radius.md },
  item: { flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' },
  content: { flex: 1, gap: space.xxs }, title: { ...type.h3, color: color.brand },
  note: { ...type.caption, color: color.textMuted },
});
