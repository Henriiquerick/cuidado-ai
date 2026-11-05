import { Pressable, StyleSheet, Text, View } from 'react-native';
import { color, layout, radius, shadow, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';

export function RecenterButton({ onPress }: { onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel="Voltar ao ponto consultado"
    accessibilityHint="Centraliza no marcador e restaura o zoom da consulta. Não obtém localização nem consulta novos dados."
    style={({ pressed }) => [styles.button, pressed && styles.pressed]}>
    <BrandIcon name="location" />
  </Pressable>;
}
export function ExplorationNotice({ exploring }: { exploring: boolean }) {
  return <View accessibilityLiveRegion="polite">{exploring && <Text style={styles.notice}>
    Você está explorando o mapa. A avaliação continua sendo do ponto marcado.
  </Text>}</View>;
}
const styles = StyleSheet.create({
  button: { ...shadow.card, minHeight: layout.touch, minWidth: layout.touch, padding: space.sm,
    alignItems: 'center', justifyContent: 'center', backgroundColor: color.surface, borderRadius: radius.md,
    borderWidth: 1, borderColor: color.controlBorder },
  pressed: { backgroundColor: color.brandSoft }, notice: { ...type.caption, color: color.textSecondary },
});
