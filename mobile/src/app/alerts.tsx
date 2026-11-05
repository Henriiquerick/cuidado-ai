import { useState } from 'react';
import { Linking, Text } from 'react-native';
import { router } from 'expo-router';
import { AccountPage, accountStyles as styles } from '@/components/account-ui';
import ActionButton from '@/components/action-button';
import { useMonitoring } from '@/alerts/provider';
import { useAccount } from '@/account/provider';
import { useExperience } from '@/experience/session-provider';
export default function AlertsScreen() {
  const monitoring = useMonitoring(), account = useAccount();
  const experience = useExperience();
  const [explanation, setExplanation] = useState(false);
  const { permissions, preferences } = monitoring;
  return <AccountPage title="Alertas enquanto você se desloca">
    <Text accessibilityLiveRegion="polite" style={styles.body}>{monitoring.active ? 'Alertas de deslocamento ativos' : 'Alertas desativados'}</Text>
    <Text style={styles.body}>Localização no app: {permissions.foreground ? 'permitida' : 'não permitida'}. Em segundo plano: {permissions.background ? 'permitida' : 'não permitida'}. Notificações: {permissions.notifications ? 'permitidas' : 'não permitidas'}.</Text>
    {!permissions.background && <Text style={styles.body}>Os alertas de deslocamento estão desativados porque a permissão de localização em segundo plano não está disponível.</Text>}
    {!permissions.services && <Text style={styles.body}>Ative a localização do aparelho para usar os alertas.</Text>}
    {monitoring.message !== '' && <Text accessibilityLiveRegion="polite" style={styles.body}>{monitoring.message}</Text>}
    {account.state.stage !== 'ready' ? <ActionButton label="Entrar e completar perfil" onPress={() => router.push('/account')} /> : <>
      {monitoring.active ? <ActionButton label="Desativar monitoramento" disabled={monitoring.busy} onPress={() => void monitoring.disable()} /> : experience.state.current ? <ActionButton label="Ativar alertas" disabled={monitoring.busy} onPress={() => setExplanation(true)} /> : <>
        <Text style={styles.body}>Experimente primeiro a consulta manual para conhecer a avaliação antes de ativar os alertas.</Text>
        <ActionButton label="Ir à consulta manual" onPress={() => router.replace('/')} />
      </>}
      {explanation && !monitoring.active && <>
        <Text style={styles.body}>O Cuidado Aí pode verificar sua região periodicamente enquanto você se desloca e avisar quando encontrar uma concentração histórica que merece sua atenção.</Text>
        <Text style={styles.body}>Não criamos histórico de trajeto, não acompanhamos você em uma tela administrativa e não salvamos coordenadas no perfil. Pode afetar a bateria e você pode desligar quando quiser.</Text>
        <Text style={styles.body}>Vamos solicitar notificações, localização no app e, por último, em segundo plano. No Android, escolha “Permitir o tempo todo” quando o sistema abrir as configurações. Se negar, a consulta manual continua funcionando.</Text>
        <ActionButton label="Entendi, ativar alertas" disabled={monitoring.busy} onPress={() => void monitoring.enable().then(() => setExplanation(false))} />
        <ActionButton secondary label="Agora não" onPress={() => setExplanation(false)} />
      </>}
      <ActionButton secondary label={preferences.notifications_enabled ? 'Desativar notificações e monitoramento' : 'Permitir notificações nas preferências'} disabled={monitoring.busy} onPress={() => void monitoring.change({ notifications_enabled: !preferences.notifications_enabled })} />
      <ActionButton secondary label={`Faixa alta: ${preferences.high_enabled ? 'ativada' : 'desativada'}`} selected={preferences.high_enabled} disabled={monitoring.busy} onPress={() => void monitoring.change({ high_enabled: !preferences.high_enabled })} />
      <ActionButton secondary label={`Faixa muito alta: ${preferences.very_high_enabled ? 'ativada' : 'desativada'}`} selected={preferences.very_high_enabled} disabled={monitoring.busy} onPress={() => void monitoring.change({ very_high_enabled: !preferences.very_high_enabled })} />
    </>}
    <ActionButton secondary label="Abrir configurações do sistema" onPress={() => void Linking.openSettings()} />
    <Text style={styles.body}>Android e iOS podem limitar a execução por bateria, permissões, fabricante ou encerramento manual. Os avisos não funcionam sempre e não preveem o que acontecerá com você.</Text>
  </AccountPage>;
}
