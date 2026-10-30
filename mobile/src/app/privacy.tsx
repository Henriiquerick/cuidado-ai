import { Link } from 'expo-router';
import { ScrollView, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function Privacy() {
  return <SafeAreaView style={{ flex: 1, backgroundColor: '#F4F5F0' }}><ScrollView contentContainerStyle={{ padding: 24, gap: 18 }}>
    <Text accessibilityRole="header" style={{ fontSize: 28 }}>Privacidade no Alpha</Text>
    <Text>Sua localização é obtida somente quando você toca em consultar e autoriza o aparelho. Ela é enviada por HTTPS para consultar a região e não é guardada como histórico pelo Cuidado Aí.</Text>
    <Text>O mapa usa Google Maps para mostrar a área visualizada. Esse provedor tem seu próprio tratamento de dados. A infraestrutura de rede pode processar metadados técnicos de conexão.</Text>
    <Text>Os dados vêm de registros públicos agregados da SSP-SP. O período usado aparece em cada avaliação. Registros históricos não preveem o que acontecerá com você, e ausência de registros não significa segurança.</Text>
    <Text>Feedback contém apenas Sim/Não, um motivo opcional, versão do app, plataforma e estado da avaliação. Não enviamos sua localização, célula do mapa, nome, e-mail ou identificador do aparelho junto com o feedback.</Text>
    <Text>Guardamos no aparelho somente que estas telas iniciais já foram vistas. Este texto explica o Alpha; não é uma certificação de conformidade legal.</Text>
    <Link href="/">Voltar ao início</Link>
  </ScrollView></SafeAreaView>;
}
