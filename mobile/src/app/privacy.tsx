import { Link } from 'expo-router';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function Privacy() {
  return <SafeAreaView style={{ flex: 1, backgroundColor: '#F4F5F0' }}><ScrollView contentContainerStyle={styles.content}>
    <Text accessibilityRole="header" style={styles.title}>Privacidade no Alpha</Text>
    <Text accessibilityRole="header" style={styles.heading}>Localização sob seu controle</Text>
    <Text style={styles.body}>Sua localização é obtida somente quando você toca em consultar e autoriza o aparelho. Ela é enviada por HTTPS para consultar a região e não é guardada como histórico pelo Cuidado Aí.</Text>
    <Text accessibilityRole="header" style={styles.heading}>Mapa e conexão</Text>
    <Text style={styles.body}>O mapa usa Google Maps para mostrar a área visualizada. Esse provedor tem seu próprio tratamento de dados. A infraestrutura de rede pode processar metadados técnicos de conexão.</Text>
    <Text accessibilityRole="header" style={styles.heading}>Origem e limites dos dados</Text>
    <Text style={styles.body}>Os dados vêm de registros públicos agregados da SSP-SP. O período usado aparece em cada avaliação. Registros históricos não preveem o que acontecerá com você, e ausência de registros não significa segurança.</Text>
    <Text accessibilityRole="header" style={styles.heading}>O que vai no feedback</Text>
    <Text style={styles.body}>Feedback contém Sim/Não, motivo e comentário opcionais, versão do app, plataforma e estado da avaliação. Não anexamos localização, célula do mapa ou identificador do aparelho. Não escreva nomes, contatos ou localização no comentário. O texto é guardado somente no feedback e não é incluído nos logs da aplicação.</Text>
    <Text accessibilityRole="header" style={styles.heading}>No aparelho</Text>
    <Text style={styles.body}>Guardamos no aparelho somente que estas telas iniciais já foram vistas. Este texto explica o Alpha; não é uma certificação de conformidade legal.</Text>
    <Link href="/">Voltar ao início</Link>
  </ScrollView></SafeAreaView>;
}
const styles = StyleSheet.create({
  content: { padding: 24, paddingBottom: 40, gap: 16, maxWidth: 680, width: '100%', alignSelf: 'center' },
  title: { color: '#183B4E', fontSize: 28, lineHeight: 36, fontWeight: '700' },
  heading: { color: '#183B4E', fontSize: 19, lineHeight: 27, fontWeight: '600', marginTop: 8 },
  body: { color: '#354B58', fontSize: 16, lineHeight: 25 },
});
