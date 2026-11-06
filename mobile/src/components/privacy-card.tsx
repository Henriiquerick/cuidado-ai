import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import BrandIcon from './brand-icon';
import type { BrandIconName } from './brand-icon';
import { DisclosureView } from './disclosure';
import { color, radius, space, type } from '@/design/tokens';

export type PrivacySection = { icon: BrandIconName; title: string; summary: string; paragraphs: string[] };
export function PrivacyCardView({ section, expanded, onToggle }: {
  section: PrivacySection; expanded: boolean; onToggle: () => void;
}) {
  return <View style={styles.card}>
    <View style={styles.headingRow}><BrandIcon name={section.icon} tint={color.info} />
      <Text accessibilityRole="header" style={styles.heading}>{section.title}</Text></View>
    <Text style={styles.body}>{section.summary}</Text>
    <DisclosureView title={`Detalhes: ${section.title}`} expanded={expanded} onToggle={onToggle}>
      {section.paragraphs.map(paragraph => <Text key={paragraph} style={styles.body}>{paragraph}</Text>)}
    </DisclosureView>
  </View>;
}
export default function PrivacyCard({ section }: { section: PrivacySection }) {
  const [expanded, setExpanded] = useState(false);
  return <PrivacyCardView section={section} expanded={expanded} onToggle={() => setExpanded(value => !value)} />;
}
const styles = StyleSheet.create({
  card: { gap: space.sm, padding: space.lg, borderRadius: radius.lg, backgroundColor: color.surface },
  headingRow: { flexDirection: 'row', gap: space.sm, alignItems: 'center' },
  heading: { ...type.h2, color: color.brand, flexShrink: 1 },
  body: { ...type.body, color: color.textSecondary },
});
