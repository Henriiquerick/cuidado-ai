import { router } from 'expo-router';
import { Text } from 'react-native';
import { AccountPage, accountStyles as styles } from '@/components/account-ui';
import ActionButton from '@/components/action-button';
export default function AlertContext() {
  return <AccountPage title="Orientação durante o deslocamento">
    <Text style={styles.body}>O aviso se baseia em registros históricos da região avaliada naquele momento. Não é uma previsão individual.</Text>
    <Text style={styles.body}>Não guardamos o ponto do aviso. Para avaliar onde você está agora, volte ao início e toque em “Consultar minha localização”. A consulta anterior da Home permanece identificada pelo marcador.</Text>
    <ActionButton label="Ir à consulta manual" onPress={() => router.replace('/')} />
    <ActionButton secondary label="Gerenciar alertas" onPress={() => router.push('/alerts')} />
  </AccountPage>;
}
