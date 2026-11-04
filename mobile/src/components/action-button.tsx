import { Pressable, StyleSheet, Text } from 'react-native';

type Props = { label: string; onPress: () => void; disabled?: boolean; secondary?: boolean;
  hint?: string; expanded?: boolean; selected?: boolean };
export default function ActionButton({ label, onPress, disabled = false, secondary = false, hint, expanded, selected }: Props) {
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
    accessibilityLabel={label} accessibilityHint={hint} accessibilityState={{ disabled, ...(expanded === undefined ? {} : { expanded }), ...(selected === undefined ? {} : { selected }) }}
    style={({ pressed }) => [styles.button, secondary && styles.secondary, (pressed || disabled) && styles.dimmed]}>
    <Text style={[styles.label, secondary && styles.secondaryLabel]}>{label}</Text>
  </Pressable>;
}
const styles = StyleSheet.create({
  button: { minHeight: 50, paddingHorizontal: 20, paddingVertical: 14, borderRadius: 16, backgroundColor: '#183B4E', justifyContent: 'center', alignItems: 'center' },
  secondary: { backgroundColor: '#E8EEEF', borderWidth: 1, borderColor: '#BDCDD1' },
  label: { color: '#FFFFFF', fontWeight: '600', fontSize: 16, textAlign: 'center', lineHeight: 23 },
  secondaryLabel: { color: '#183B4E' }, dimmed: { opacity: 0.65 },
});
