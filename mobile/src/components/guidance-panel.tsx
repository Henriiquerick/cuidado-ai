import { StyleSheet, Text, View } from 'react-native';
import { selectGuidance } from '@/experience/guidance-v1';
import type { GuidanceInput } from '@/experience/guidance-v1';

export default function GuidancePanel({ input }: { input: GuidanceInput }) {
  const guidance = selectGuidance(input);
  return <View style={styles.section}>
    <Text accessibilityRole="header" style={styles.heading}>O que isso significa?</Text>
    <Text style={styles.body}>{guidance.explanation}</Text>
    {guidance.limitation && <Text style={styles.body}>{guidance.limitation}</Text>}
    <View style={styles.card}>
      <Text accessibilityRole="header" style={styles.heading}>Como se cuidar agora</Text>
      {guidance.basis.map(text => <Text key={text} style={styles.body}>{text}</Text>)}
      {guidance.recommendations.map((item, index) => <View key={item.code} style={styles.item} accessible
        accessibilityLabel={`${item.title}. ${item.text}`}>
        <Text style={styles.number} importantForAccessibility="no" accessibilityElementsHidden>{index + 1}</Text>
        <View style={styles.content}><Text style={styles.title}>{item.title}</Text><Text style={styles.body}>{item.text}</Text></View>
      </View>)}
      <Text style={styles.note}>{guidance.notice}</Text>
    </View>
  </View>;
}
const styles = StyleSheet.create({
  section: { gap: 12, marginTop: 20 },
  heading: { color: '#183B4E', fontSize: 20, lineHeight: 28, fontWeight: '600' },
  body: { color: '#354B58', fontSize: 16, lineHeight: 25 },
  card: { backgroundColor: '#F1F6F5', borderColor: '#D4E2DE', borderWidth: 1, borderRadius: 18, padding: 18, gap: 16, marginTop: 8 },
  item: { flexDirection: 'row', gap: 12, alignItems: 'flex-start' },
  number: { color: '#315966', fontSize: 18, fontWeight: '700', lineHeight: 26 },
  content: { flex: 1, gap: 5 }, title: { color: '#183B4E', fontSize: 17, lineHeight: 25, fontWeight: '600' },
  note: { color: '#526773', fontSize: 14, lineHeight: 22 },
});
