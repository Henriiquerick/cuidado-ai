# Sessão e mapa — Sprint 2.8.1

Implementação mobile-only em 04/11/2026, aguardando revisão antes de outro Preview.

## Propriedade do estado

`ExperienceProvider`, acima do Stack do Expo Router, cria uma sessão volátil.
A Home assina essa sessão; sua desmontagem ou retorno de Privacidade não cria
consulta. O botão de volta usa o histórico de navegação, com fallback à Home
somente quando não há tela anterior. Detalhes continuam no painel, com expansão
guardada na sessão.

Há apenas um resultado atual: ponto, modo DEV/DEVICE, assessment, revisão local
e estado de feedback. Faixas, categorias, período e guidance derivam do mesmo
assessment, com regras existentes. Não há cópias desses dados por tela.

Uma nova consulta mantém o par anterior no mapa/painel, com aviso explícito.
O ponto candidato ainda não aparece no mapa. Quando a resposta válida chega,
ponto e assessment são trocados juntos. Também são trocados o contexto de feedback
e a câmera de consulta; Detalhes recolhe. Uma resposta sem dados substitui a
anterior pelo estado de indisponibilidade, sem reaproveitar seus índices.

Erro ou cancelamento mantém o último par completo, com aviso de que é a consulta
anterior e a localização não foi atualizada. Não havendo resultado anterior,
nenhum marcador/assessment é inventado. Respostas de operações abortadas não
substituem a sessão. Entrar em background cancela apenas a consulta pendente;
o resultado concluído continua disponível quando o processo permanece vivo.

## Feedback

Escolha, motivo, comentário, expansão do campo, envio e confirmação pertencem ao
resultado atual. Navegar não cancela nem repete o envio. Trocar Sim/Não limpa o
motivo; taxonomia v2 e payload permanecem iguais. A troca por um novo assessment
encerra o contexto anterior, inclusive abortando eventual envio ainda pendente;
isso não desfaz um feedback que o servidor já tenha recebido.

Nenhum dado da sessão é gravado em AsyncStorage, SQLite, arquivo, banco ou analytics.
Há somente a câmera mais recente, sem lista de posições/câmeras. Não são enviados
coordenadas/câmera/revisão no feedback. Encerrar o processo descarta a sessão.
O único armazenamento persistente anterior de onboarding continua sendo o flag
de telas vistas. Os textos de privacidade da interface foram preservados.

## Comportamento do mapa Android

- Pan, pinch-to-zoom, toque duplo para zoom, controles nativos de zoom e rotação
  habilitados. Inclinação permanece desabilitada para a leitura plana do mapa.
- Durante o toque no mapa, o ScrollView da Home cede a rolagem; ao terminar ou
  cancelar o gesto, a rolagem da página volta. O Google Maps continua responsável
  pelos gestos, sem implementar navegação ou trajetórias.
- O mapa não recebe uma câmera controlada por cada render. Atualizar a câmera
  salva nunca ordena uma nova centralização nem uma consulta.
- Consulta DEVICE concluída: `animateCamera` em zoom **17.5**, heading/pitch zero,
  duração **450 ms**. DEV usa zoom 16. Esses valores estão em `CAMERA_POLICY`,
  exclusivos de apresentação, sem alterar índices ou geometria H3.
- O Android usa zoom; altitude 250 (DEVICE) / 700 (DEV) é fallback de câmera para
  Apple Maps, não uma distância/raio de risco.
- Recenter fica no canto superior direito, com alvo de toque de 50 e label
  “Voltar ao ponto consultado”. Volta ao mesmo marcador e restaura o zoom da
  consulta. Não pede permissão, não lê GPS e não chama API.
- Reduzir movimento: `setCamera` sem animação. Na restauração de uma câmera de
  sessão ao montar a tela também se usa posicionamento imediato.
- `onRegionChangeComplete` guarda apenas a câmera estabilizada; inclui os botões
  nativos de zoom, que nem sempre são classificados como gesto. Leituras antigas
  são rejeitadas por revisão da consulta, comando de câmera e sequência de leitura.
- Deslocamento acima de **120 m** do ponto ou diferença de zoom maior que **1**
  em relação à consulta mostra: “Você está explorando o mapa. A avaliação continua
  sendo do ponto marcado.” Não é um limite analítico nem um indicador de risco.
- Marcador segue exclusivamente o ponto da consulta; não segue centro visual,
  pan/zoom, posição contínua do aparelho ou uma rota.
- Altura usa 40% da janela, limitada a 290–380; moldura, cores e tokens da 2.8
  preservados, sem clipping da superfície nativa.

Não há watchPosition, background location, geofencing, auto-follow ou histórico.
Nenhum callback de mapa chama o serviço de avaliação.

## Validação e limite

Os testes verificam a sessão e seus invariantes com dados artificiais, inclusive
desinscrição/remontagem da Home e estados acessíveis dos controles. A exportação
Android local valida empacotamento, sem gerar APK ou EAS Build. Esses testes não
substituem verificação de gestos, transições, zoom real e TalkBack no Redmi.

Após aprovação para um novo Preview: consultar DEVICE; abrir/voltar de Privacidade
e Detalhes; arrastar e ampliar; conferir marcador e assessment intactos; recenter;
nova consulta; cancelar/erro; feedback e fonte ampliada. Não solicitar deslocamento
real para produzir estados, nem coletar coordenadas do aparelho.

Referências: [layouts e providers no Expo Router](https://docs.expo.dev/router/basics/navigation-layouts/),
[navegação](https://docs.expo.dev/router/basics/navigation/),
[MapView 1.27.2](https://github.com/react-native-maps/react-native-maps/blob/v1.27.2/docs/mapview.md),
[redução de movimento](https://reactnative.dev/docs/0.86/accessibilityinfo).
