# Diagnóstico do mapa Android — Sprint 2.5

## Evidência e escopo

O teste físico informado pelo usuário confirmou consultas DEV e DEVICE com retorno dos assessments. O mapa permaneceu em branco. Na captura recebida em 23/10/2026, o diagnóstico mostra Android, Expo Go 57.0.9, área 335 × 290, nativo pronto e renderização aguardando. O logotipo Google está visível, mas não há ruas; o usuário também confirmou essa observação em texto. Isso confirma montagem e dimensões positivas da view nativa e direciona a investigação ao carregamento/autorização do mapa. Não confirma sozinho falha de credencial: rede e erros do SDK ainda precisam ser distinguidos. A confirmação de funcionamento da API não confirma acesso do aparelho ao provedor do mapa.

Esta investigação se limita ao componente `mobile/src/components/region-map.tsx`. O fluxo de localização, client HTTP, controller de consulta, contratos e backend não recebem mudanças para corrigir o mapa. As alterações anteriores da Sprint 2.5 continuam no workspace e não devem ser confundidas com este diagnóstico.

## Ajustes locais preparados

- Host nativo com altura de 290 px, largura explícita, `collapsable={false}` e mapa com preenchimento absoluto.
- Remoção de recorte arredondado da superfície do mapa.
- Centralização somente após dimensões positivas e `onMapReady`, incluindo o ponto que chegou antes da prontidão.
- Mensagem após 15 segundos sem `onMapLoaded` e botão que remonta somente o mapa; não solicita permissão, localização ou assessment.
- Diagnóstico visual somente em DEV: plataforma, versão do Expo Go, dimensões, prontidão nativa e recebimento do evento de renderização. Sem coordenadas, credenciais ou logs.

Esses ajustes reduzem causas de layout e permitem observar o ciclo de vida. Não constituem confirmação de que os tiles foram renderizados no aparelho. `onMapLoaded` também não substitui inspeção visual.

## Hipótese externa

A versão instalada, `react-native-maps` 1.27.2, corresponde à [documentação do Expo SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/map-view/). Existe um [relato aberto no Expo sobre mapa em branco no Android SDK 57](https://github.com/expo/expo/issues/49323), com investigação automatizada de uma chave expirada no Expo Go 57.0.9 e posterior relato de falha de autorização no aparelho do autor. A captura agora confirma a mesma versão do Expo Go e sintomas compatíveis. Falha de autorização é a hipótese principal, mas ainda depende de evidência nativa deste aparelho. A credencial embutida no Expo Go não é substituída por uma chave no JavaScript do projeto.

Não foram adicionados outro provedor, outra biblioteca ou chave. Nenhuma credencial citada em relatos externos foi utilizada.

## Próxima verificação física

1. Conectar o Android por USB com depuração USB autorizada neste computador para inspeção pontual do erro nativo do mapa.
2. Reabrir somente o mapa inicial de São Paulo, sem solicitar localização DEVICE.
3. Verificar mensagens de falha de autorização do Google Maps SDK. Não salvar nem compartilhar logcat completo, chaves ou coordenadas; registrar apenas a categoria do erro.
4. Se a autorização falhar, avaliar cliente Expo Go corrigido ou um development build com credencial própria do provedor. Não há confirmação de versão corrigida nesta investigação. Build próprio e configuração de serviço externo exigem decisão separada; não foram iniciados.

| Observação | Direção da investigação |
| --- | --- |
| Área com largura/altura zero | Layout do host |
| Área positiva e nativo aguardando | Montagem/prontidão da view nativa |
| Nativo pronto, logotipo presente, sem ruas | Download/autorização do provedor; diagnóstico nativo ainda necessário |
| Evento de renderização recebido, visual ainda branco | Inspeção da superfície nativa; evento sozinho não comprova mapa visível |
| Ruas e marcador visíveis | Confirmar centralização DEV/DEVICE no aparelho |

## Validação local

### Conflito do servidor de desenvolvimento — 23/10/2026

O usuário também apresentou `Cannot connect to Expo CLI` e queda do terminal com `SyntaxError: Unexpected token '<', "<!DOCTYPE "... is not valid JSON`. Foi identificado um servidor antigo de prévia (`python -m http.server 8081 --bind 127.0.0.1 --directory mobile/dist`) na mesma porta do Metro. O endpoint `/json/list` dessa prévia devolvia HTML 404. A chamada à função instalada `queryAllInspectorAppsAsync('http://127.0.0.1:8081')` reproduziu exatamente a exceção antes da correção.

Somente esse processo de prévia foi encerrado após verificar sua identidade. O Metro já aberto permaneceu ativo. Depois, `/status` respondeu HTTP 200 com `packager-status:running` em loopback e no endereço LAN, e `/json/list` respondeu HTTP 200 com um array JSON. Isso resolve o conflito identificado do CLI; não demonstra resolução do mapa Google em branco. Não foram alterados código do aplicativo, dependências, API ou configurações de firewall. Para futuras prévias estáticas, usar outra porta em vez da 8081 reservada ao Metro.

`npm.cmd run typecheck`, `npm.cmd run lint` e `npm.cmd test` concluíram com sucesso; 27 testes passaram. O Node emite o aviso já existente `MODULE_TYPELESS_PACKAGE_JSON` durante os testes. Esses checks verificam tipos e regressões de comportamento, não renderização do SDK Android.

### Tentativa de coleta ADB autorizada — 23/10/2026

O usuário conectou e autorizou um aparelho Android. Foram verificados apenas autorização, processo/pacote do Expo Go e sua versão. O Metro estava parado e foi iniciado na porta 8081; a API na porta 8080 permaneceu intocada. O projeto foi aberto por deep link no Expo Go sem solicitar localização.

A coleta limitou-se ao PID do Expo Go, prioridade de erro e tags `Google Android Maps SDK` / `Google Maps Android API`, com filtro de mensagens de autorização, chave inválida/expirada ou falha de rede. A saída expôs somente categorias de diagnóstico, sem linhas brutas; nenhum logcat completo foi salvo. O monitor foi encerrado ao fim da janela de 40 segundos.

Nenhuma das mensagens filtradas apareceu. Esse resultado é inconclusivo para o mapa: o Metro informou incompatibilidade antes de executar o projeto. A versão agora instalada é **Expo Go 58.0.5**, enquanto o projeto permanece **Expo SDK 57.0.28**. A captura anterior mostrava Expo Go 57.0.9. Não foi atribuída causa à mudança de versão.

Para retomar a reprodução sem migrar o projeto, a [página oficial do Expo Go para SDK 57 no Android](https://expo.dev/go?sdkVersion=57&platform=android&device=true) oferece 57.0.9. Restaurar esse cliente permite investigar o erro original; não promete corrigir os tiles. Não houve instalação, desinstalação, migração de SDK ou alteração no fluxo de consulta nesta coleta.

### Reprodução com cliente compatível e causa confirmada — 23/10/2026

Na verificação seguinte, o aparelho já estava com **Expo Go 57.0.9** e processo ativo. O Metro respondeu HTTP 200 em loopback e LAN, entregou o manifest Android e apresentou uma sessão no inspector. O usuário confirmou que a tela Cuidado Aí abre e apenas o mapa fica branco, com logotipo Google e aviso de demora.

A janela inicial de monitoramento de 40 segundos não encontrou mensagens selecionadas. Uma consulta subsequente, ainda limitada ao PID do Expo Go, buscou somente mensagens explícitas de falha de autorização de mapas entre warnings/erros, sem restringir previamente a tag. Foi encontrada a categoria `MAP_AUTHORIZATION_FAILURE`. Uma segunda consulta confirmou separadamente a origem: **tag `Google Android Maps SDK`, prioridade `E`, mensagem `Authorization failure`**. Somente a categoria, tag e prioridade foram exibidas; nenhuma chave, coordenada, identificador de aparelho ou linha completa foi registrada. Todas as coletas foram encerradas.

**Conclusão:** falha de autorização do Google Maps no cliente nativo Expo Go confirmada neste aparelho. O motivo específico da autorização (expiração, restrição ou habilitação da chave) não foi confirmado por esta coleta. O relato externo de chave expirada é compatível, mas não substitui essa distinção. A queda anterior do Metro era um problema separado, já resolvido.

Não há correção de autorização por ajustes de layout ou pelo client da API de assessments. Os caminhos são usar um Expo Go compatível cuja autorização do Maps esteja corrigida (não foi identificada tal versão nesta investigação), ou preparar um development build com configuração própria e válida do Maps SDK for Android, mantendo SDK 57 e o fluxo de consulta. A segunda opção exige configuração de credencial do provedor e recompilação nativa; não foi iniciada nem foi criado serviço externo.

Estado: diagnóstico do mapa concluído, correção da autorização nativa pendente. Nenhuma alteração adicional de layout ou do fluxo de consulta foi feita após a captura. Sem commit e sem nova dependência nesta investigação.
