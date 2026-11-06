import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { color, layout, radius, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';
import type { BrandIconName } from './brand-icon';

type Props = { label: string; onPress: () => void; disabled?: boolean; secondary?: boolean;
  variant?: 'primary' | 'secondary' | 'tertiary'; icon?: BrandIconName; loading?: boolean;
  hint?: string; expanded?: boolean; selected?: boolean };
export default function ActionButton({ label, onPress, disabled = false, secondary = false, variant,
  icon, loading = false, hint, expanded, selected }: Props) {
  const appearance = variant ?? (secondary ? 'secondary' : 'primary');
  const filled = appearance === 'primary' || selected === true;
  const ink = filled ? color.onBrand : color.brand;
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
    aria-busy={loading} aria-expanded={expanded} aria-selected={selected}
    accessibilityLabel={label} accessibilityHint={hint} accessibilityState={{ disabled, busy: loading, ...(expanded === undefined ? {} : { expanded }), ...(selected === undefined ? {} : { selected }) }}
    style={({ pressed }) => [styles.button, styles[appearance], selected && styles.selected,
      pressed && { backgroundColor: filled ? color.brandPressed : color.brandSoft }, disabled && styles.disabled]}>
    {loading ? <View aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><ActivityIndicator color={ink} /></View> : (selected || icon) && <BrandIcon name={selected ? 'check' : icon!} tint={ink} size={20} />}
    <Text style={[styles.label, { color: ink }]}>{label}</Text>
  </Pressable>;
}
const styles = StyleSheet.create({
  button: { minHeight: layout.touch, minWidth: layout.touch, maxWidth: '100%', paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: radius.md,
    borderWidth: 1, flexDirection: 'row', gap: space.xs, justifyContent: 'center', alignItems: 'center' },
  primary: { backgroundColor: color.brand, borderColor: color.brand },
  secondary: { backgroundColor: color.brandSoft, borderColor: color.controlBorder },
  tertiary: { backgroundColor: 'transparent', borderColor: 'transparent', alignSelf: 'flex-start', paddingHorizontal: space.xs },
  selected: { backgroundColor: color.brand, borderColor: color.brand },
  label: { ...type.h3, flexShrink: 1, textAlign: 'center' },
  disabled: { opacity: 0.65 },
});
