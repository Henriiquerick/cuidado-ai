import type { ReactNode } from 'react';
import { router } from 'expo-router';
import { ScrollView, Text, TextInput, StyleSheet } from 'react-native';
import type { TextInputProps } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import ActionButton from './action-button';
import { color, layout, radius, space, type } from '@/design/tokens';
export const accountStyles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.canvas },
  content: { gap: space.md, padding: space.lg, paddingBottom: space.xxxl, maxWidth: layout.contentWidth, width: '100%', alignSelf: 'center' },
  heading: { ...type.h1, color: color.brand }, body: { ...type.body, color: color.textSecondary },
  link: { ...type.body, color: color.brand, minHeight: layout.touch, paddingVertical: space.md, textDecorationLine: 'underline' },
  input: { ...type.body, minHeight: layout.touch, borderWidth: 1, borderColor: color.controlBorder, borderRadius: radius.md, padding: space.md, backgroundColor: color.surface, color: color.text },
});
export function AccountPage({ title, children }: { title: string; children: ReactNode }) {
  return <SafeAreaView style={accountStyles.screen}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={accountStyles.content}>
    <ActionButton label="Voltar" variant="tertiary" onPress={() => router.canGoBack() ? router.back() : router.replace('/')} />
    <Text accessibilityRole="header" style={accountStyles.heading}>{title}</Text>{children}
  </ScrollView></SafeAreaView>;
}
export function AccountField({ label, ...props }: TextInputProps & { label: string }) {
  return <><Text style={accountStyles.body}>{label}</Text><TextInput {...props} accessibilityLabel={label} style={accountStyles.input} /></>;
}
