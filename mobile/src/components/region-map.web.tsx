import { StyleSheet, Text, View } from 'react-native';
import { mapPresentation } from '@/experience/map-model';
import type { RegionMapProps } from './region-map';
import { color, radius, space, type } from '@/design/tokens';
import BrandIcon from './brand-icon';

export default function RegionMap({ point, mode }: RegionMapProps) {
  const presentation = mapPresentation(point, mode);
  return <View style={styles.frame} accessible accessibilityRole="image" accessibilityLabel={presentation.accessibilityLabel}>
    <BrandIcon name="location" size={32} />
    <Text style={styles.title}>Mapa disponível no aplicativo Android</Text>
    <Text style={styles.text}>{presentation.locationLabel}</Text>
    <Text style={styles.text}>Esta prévia web permite revisar o painel. Abra o Cuidado Aí no Android para visualizar o mapa real.</Text>
  </View>;
}
const styles = StyleSheet.create({ frame: { minHeight: 240, borderRadius: radius.lg, padding: space.xl, gap: space.sm, justifyContent: 'center', backgroundColor: color.infoSoft },
  title: { ...type.h2, color: color.brand }, text: { ...type.body, color: color.textSecondary } });
