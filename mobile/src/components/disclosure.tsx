import { useState } from 'react';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import ActionButton from './action-button';
import { space } from '@/design/tokens';

type Props = { title: string; children: ReactNode };
export function DisclosureView({ title, children, expanded, onToggle }: Props & {
  expanded: boolean; onToggle: () => void;
}) {
  return <View style={styles.section}>
    <ActionButton variant="tertiary" icon="info" label={title} expanded={expanded}
      hint={expanded ? 'Recolhe o conteúdo desta seção' : 'Expande o conteúdo desta seção'} onPress={onToggle} />
    {expanded && <View style={styles.content}>{children}</View>}
  </View>;
}

export default function Disclosure(props: Props) {
  const [expanded, setExpanded] = useState(false);
  return <DisclosureView {...props} expanded={expanded} onToggle={() => setExpanded(value => !value)} />;
}
const styles = StyleSheet.create({ section: { gap: space.xs }, content: { gap: space.sm } });
