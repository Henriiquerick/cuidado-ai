import { StyleSheet, Text, View } from 'react-native';
import { mapPresentation } from '@/experience/map-model';
import type { RegionMapProps } from './region-map';

export default function RegionMap({ point, mode }: RegionMapProps) {
  const presentation = mapPresentation(point, mode);
  return <View style={styles.frame} accessible accessibilityRole="image" accessibilityLabel={presentation.accessibilityLabel}>
    <Text style={styles.symbol}>⌖</Text>
    <Text style={styles.title}>Mapa disponível no aplicativo Android</Text>
    <Text style={styles.text}>{presentation.locationLabel}</Text>
    <Text style={styles.text}>Esta prévia web permite revisar o painel. Abra no Expo Go para visualizar o mapa real.</Text>
  </View>;
}
const styles = StyleSheet.create({ frame: { minHeight: 240, borderRadius: 24, padding: 28, gap: 12, justifyContent: 'center', backgroundColor: '#E4ECEE' },
  symbol: { fontSize: 34, color: '#294B5B' }, title: { fontSize: 20, fontWeight: '600', color: '#183B4E' },
  text: { fontSize: 16, lineHeight: 24, color: '#3B5361' } });
