import { SymbolView } from 'expo-symbols';
import { View } from 'react-native';
import { color } from '@/design/tokens';

const names = {
  location: { ios: 'location', android: 'my_location', web: 'my_location' },
  compass: { ios: 'safari', android: 'explore', web: 'explore' },
  info: { ios: 'info.circle', android: 'info', web: 'info' },
  privacy: { ios: 'lock.shield', android: 'shield', web: 'shield' },
  phone: { ios: 'iphone', android: 'smartphone', web: 'smartphone' },
  robbery: { ios: 'hand.raised', android: 'front_hand', web: 'front_hand' },
  feedback: { ios: 'bubble.left', android: 'chat_bubble', web: 'chat_bubble' },
  check: { ios: 'checkmark', android: 'check', web: 'check' },
  calendar: { ios: 'calendar', android: 'calendar_month', web: 'calendar_month' },
  chevron: { ios: 'chevron.right', android: 'chevron_right', web: 'chevron_right' },
} as const;
export type BrandIconName = keyof typeof names;
// Decorative icons always accompany text or an explicitly labelled control.
export default function BrandIcon({ name, size = 24, tint = color.brand }: {
  name: BrandIconName; size?: number; tint?: string;
}) {
  return <View accessible={false} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>
    <SymbolView name={names[name]} size={size} tintColor={tint} style={{ width: size, height: size }} />
  </View>;
}
