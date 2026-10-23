# MVP Experience Foundation — Sprint 2.5

## Decisão de mapa, antes da dependência

Adotar `react-native-maps`, na versão resolvida por `npx expo install` para o Expo SDK 57 atual. A [documentação versionada](https://docs.expo.dev/versions/v57.0.0/sdk/map-view/) recomenda 1.27.2 e informa inclusão no Expo Go, sem configuração adicional nesse ambiente. A biblioteca ainda não estava instalada. Essa documentação fundamentou a escolha para o teste Android solicitado, com uma única dependência de runtime, sem novo framework, conta, chave ou backend nesta sprint. A renderização no aparelho ainda não foi validada: o usuário confirmou DEV/DEVICE e assessments funcionando, mas relatou mapa em branco. A investigação está registrada em [Diagnóstico do mapa Android](map-rendering-diagnostics.md). `expo-maps` não foi adicionado.

O mapa usa Google Maps no Android e o provedor nativo no iOS. Somente o componente visual conhece essa biblioteca: contratos, API e domínio de risco permanecem independentes do provedor. Não serão publicados tiles próprios, heatmap, grade H3 ou eventos individuais. Um build próprio futuro exige configuração/rebuild/chave conforme o provedor; não confundir o teste em Expo Go com configuração de produção.

Privacidade: ao abrir, o mapa mostra uma região padrão de São Paulo, sem posição do usuário. O download do mapa revela ao provedor a área visualizada; ao centralizar na posição autorizada, isso pode revelar sua região. O app não registra coordenadas, não cria histórico e não ativa o recurso nativo de acompanhamento de localização do mapa. Usa apenas um marcador da posição obtida por ação explícita. Essa posição fica transitoriamente em memória para exibição e é apagada ao entrar em background/desmontar a tela. Não é possível controlar caches/telemetria internos do SDK do provedor.

O alvo desta sprint é Android/Expo Go. Web recebe fallback explícito sem tiles ou provedor adicional; não se apresenta um mapa fictício como mapa real.

## Política de apresentação

A política será versionada separadamente do Risk Engine e definida após análise das distribuições do snapshot ativo. Classificações descrevem concentração histórica relativa dentro de cada categoria; não descrevem segurança, exposição ou vitimização. NULL permanece indisponibilidade. Nenhuma categoria substitui evidência ausente de outra categoria.
