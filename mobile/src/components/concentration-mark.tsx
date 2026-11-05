import { StyleSheet, View } from 'react-native';
import type { Band } from '@/experience/presentation-policy-v0.1';
import { radius, semantic, space } from '@/design/tokens';
import BrandIcon from './brand-icon';

// Ordinal shapes (one to five solid bars), not a probability or numerical score.
export default function ConcentrationMark({ band }: { band: Band['code'] | null }) {
  const visual = band ? semantic[band] : semantic.insufficient;
  return <View style={[styles.mark, { backgroundColor: visual.surface }]} accessible={false}
    importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>
    {band ? <View style={styles.bars}>{[1, 2, 3, 4, 5].map(level => <View key={level}
      style={[styles.bar, { height: space.xs + level * space.xxs, borderColor: visual.ink,
        backgroundColor: level <= visual.level ? visual.ink : visual.surface }]} />)}</View>
      : <BrandIcon name="info" tint={visual.ink} />}
  </View>;
}
const styles = StyleSheet.create({
  mark: { padding: space.sm, borderRadius: radius.md, alignSelf: 'flex-start' },
  bars: { flexDirection: 'row', alignItems: 'flex-end', gap: space.xxs, height: 28 },
  bar: { width: 6, borderRadius: radius.pill, borderWidth: 1 },
});
