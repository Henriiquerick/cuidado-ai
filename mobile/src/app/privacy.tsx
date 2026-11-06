import { router } from 'expo-router';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import BrandIcon from '@/components/brand-icon';
import PrivacyCard from '@/components/privacy-card';
import type { PrivacySection } from '@/components/privacy-card';
import { color, layout, radius, space, type } from '@/design/tokens';
import ActionButton from '@/components/action-button';

export const sections: PrivacySection[] = [
  { icon: 'privacy', title: 'Conta', summary: 'Conta e perfil têm finalidades separadas da consulta de risco.', paragraphs: [
    'O Supabase Auth cuida do email, senha e sessão. No login com Google, o provedor pode compartilhar email e dados básicos de conta com o Auth.',
    'No perfil do Alpha guardamos sua faixa etária (somente adultos) e, opcionalmente, os três primeiros dígitos do CEP. Não guardamos idade exata, nascimento ou endereço completo. Esses dados não alteram os índices.',
    'Você pode sair ou excluir sua conta em Conta. Não associamos sua identidade ao feedback ou à consulta de risco.',
    'Excluir a conta não encerra instantaneamente uma sessão já aberta em outro aparelho. Esse aparelho pode manter a sessão até a próxima validação ou expiração.',
  ] },
  { icon: 'location', title: 'Localização manual', summary: 'Você decide quando consultar sua região.', paragraphs: [
    'Na consulta manual, sua localização é obtida quando você toca em consultar e autoriza o aparelho.',
    'Ela é enviada por HTTPS para consultar a região e não é guardada como histórico pelo Cuidado Aí.',
  ] },
  { icon: 'location', title: 'Alertas em deslocamento', summary: 'O uso em segundo plano depende da sua ativação e das permissões.', paragraphs: [
    'Somente após sua ativação explícita e as permissões, o aparelho pode avaliar sua região em segundo plano. A posição é usada momentaneamente para consultar dados históricos por HTTPS.',
    'Não guardamos histórico de localização, trajetos, coordenadas ou células do mapa no perfil. Não existe tela administrativa para acompanhar seu deslocamento.',
    'O sistema operacional pode gerenciar posições temporárias e limitar a tarefa. O monitoramento pode afetar a bateria e não funciona sempre.',
  ] },
  { icon: 'info', title: 'Notificações e como desligar', summary: 'Avisos locais e controles para interromper os alertas.', paragraphs: [
    'Os avisos são gerados localmente, sem push remoto ou cadastro de token de dispositivo. A central de notificações do sistema pode manter o aviso até você dispensá-lo.',
    'Desative em Conta → Alertas. Desativar notificações também interrompe o monitoramento. Revogar a permissão no sistema desativa os alertas; a consulta manual continua disponível.',
  ] },
  { icon: 'compass', title: 'Mapa e conexão', summary: 'Google Maps e infraestrutura de conexão têm seus próprios tratamentos.', paragraphs: [
    'O mapa usa Google Maps para mostrar a área visualizada. Esse provedor tem seu próprio tratamento de dados.',
    'A infraestrutura de rede pode processar metadados técnicos de conexão.',
  ] },
  { icon: 'info', title: 'Origem e limites dos dados', summary: 'Registros históricos agregados, com limitações.', paragraphs: [
    'Os dados vêm de registros públicos agregados da SSP-SP. O período usado aparece em cada avaliação.',
    'Registros históricos não preveem o que acontecerá com você, e ausência de registros não significa segurança.',
  ] },
  { icon: 'feedback', title: 'O que vai no feedback', summary: 'Participação opcional, sem anexar sua localização ou identidade.', paragraphs: [
    'Feedback contém Sim/Não, motivo e comentário opcionais, versão do app, plataforma e estado da avaliação.',
    'Não anexamos localização, célula do mapa ou identificador do aparelho. Não escreva nomes, contatos ou localização no comentário.',
    'O texto é guardado somente no feedback e não é incluído nos logs da aplicação.',
  ] },
  { icon: 'phone', title: 'No aparelho', summary: 'Sessão, preferências e estado reduzido: veja o que permanece no aparelho.', paragraphs: [
    'Guardamos a sessão de conta no armazenamento seguro do aparelho, as preferências de alertas e um último aviso reduzido (faixa, categoria, horário e versão), sem coordenadas. Também guardamos que estas telas iniciais já foram vistas.',
    'A última consulta manual e câmera ficam somente na memória da sessão. Sair da conta apaga esse estado e interrompe alertas.',
    'Este texto explica o Alpha; não é uma certificação de conformidade legal.',
  ] },
];

export default function Privacy() {
  return <SafeAreaView style={styles.screen}><ScrollView contentContainerStyle={styles.content}>
    <ActionButton variant="tertiary" label="Voltar ao início" onPress={() => router.canGoBack() ? router.back() : router.replace('/')} />
    <View style={styles.hero}><BrandIcon name="privacy" tint={color.teal} size={32} />
    <Text accessibilityRole="header" style={styles.title}>Privacidade no Alpha</Text>
    <Text style={styles.body}>Você escolhe quando consultar. Aqui, explicamos o que acontece com seus dados.</Text></View>
    {sections.map(section => <PrivacyCard key={section.title} section={section} />)}
  </ScrollView></SafeAreaView>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: color.canvas },
  content: { padding: space.lg, paddingBottom: space.xxxl, gap: space.md, maxWidth: layout.contentWidth, width: '100%', alignSelf: 'center' },
  hero: { gap: space.sm, padding: space.lg, borderRadius: radius.lg, backgroundColor: color.tealSoft },
  title: { ...type.h1, color: color.brand },
  body: { ...type.body, color: color.textSecondary },
});
