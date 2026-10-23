# Android development build — preparação em 23/10/2026

## Validação do APK instalado — atualização posterior à fila

### Reteste físico e investigação DEVICE

**Reteste confirmado pelo usuário:** após o check de permissão existente, DEVICE centraliza corretamente e mostra o marcador na posição atual. A pedido do usuário, o enquadramento DEVICE passou de delta 0.018 para 0.004 para aproximar as ruas ao consultar/recentralizar; DEV e visão geral permanecem iguais. A adequação visual desse novo zoom aguarda avaliação no aparelho.

O usuário confirmou ruas renderizadas e fluxo DEV funcional, incluindo marcador e centralização. O ponto DEV é sintético e fixo por projeto. DEVICE recebeu toques, mas o diagnóstico temporário mostrou `permissão concedida / consulta idle`, sem avançar para obtenção de posição. ADB confirmou permissões FINE/COARSE concedidas e serviço de localização habilitado. O resultado é compatível com cancelamento durante a etapa de permissão; ainda não comprova o evento de ciclo de vida responsável.

Foi adicionado um check da permissão foreground existente antes de solicitar autorização novamente. A leitura ocorre somente após o botão explícito, e os checks de cancelamento continuam ativos. Não foram alterados Maps, API, Risk Engine ou H3. Diagnóstico temporário somente em `__DEV__`, sem coordenadas/logs persistidos. Typecheck, lint e 35 testes passaram, incluindo permissão já concedida sem nova solicitação e cancelamento durante o check. Reteste DEVICE no Redmi ainda pendente.

O usuário informou conclusão do build EAS e instalou o APK no Redmi. A verificação foi feita sobre o próprio `base.apk` extraído da instalação, salvo em `mobile/build/cuidado-ai-installed.apk` (ignorado pelo Git). `apksigner verify --print-certs` validou a assinatura; `aapt dump badging` confirmou `com.cuidadoai.app`, versão 1.0.0, versionCode 1.

SHA-1 efetivo: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`. Coincide com o certificado provisionado no EAS e com o par que o usuário confirmou ter cadastrado no Google Cloud. As restrições Google não foram inspecionadas diretamente.

Metro existente respondeu na porta 8081 e a API LAN retornou readiness HTTP 200. Foi enviado ao aplicativo instalado o deep link de development client para `http://192.168.15.20:8081`. O processo do app está ativo; a checagem filtrada de erros de autorização Maps não detectou falha, sem imprimir logs brutos, chave ou coordenadas. Isso não substitui a confirmação visual da renderização.

O teste de integração TypeScript com ponto sintético DEV passou: `ASSESSMENT_AVAILABLE`, geral 85.49618320610686, furto 76.2448132780083 e roubo 52.176015473887816; aproximadamente 175 ms nesta execução local. Testes físicos de mapa/DEV/DEVICE solicitados ao usuário e aguardando confirmação. Nenhuma configuração Maps, API, Risk Engine, H3 ou snapshot foi alterada.

## Execução autorizada do build

O usuário confirmou que a chave foi restrita a `com.cuidadoai.app` + SHA-1 do keystore development, limitada a Maps SDK for Android e configurada como Secret `GOOGLE_MAPS_ANDROID_API_KEY` no ambiente EAS development.

Build iniciado: [`759144ab-3ee9-42ef-8626-8f423d4b6a9c`](https://expo.dev/accounts/xucacodevs-team/projects/cuidadoai/builds/759144ab-3ee9-42ef-8626-8f423d4b6a9c). Perfil `development`, Android, SDK 57, keystore remoto provisionado. Arquivo enviado: aproximadamente 1,5 MB. Estado inicial: `IN_QUEUE`. Nenhum valor de Secret foi lido ou exibido. A mensagem do CLI sobre ausência de variáveis Plain text/Sensitive não indica ausência de Secrets.

Metro iniciado em modo `--dev-client --lan` na porta 8081. Redmi autorizado no ADB, sem instalação prévia de `com.cuidadoai.app`. Teste de integração pelo client TypeScript com ponto sintético DEV retornou `ASSESSMENT_AVAILABLE`, com índices geral 85.49618320610686, furto 76.2448132780083 e roubo 52.176015473887816 (269 ms nesta execução local). Esse check não substitui o teste físico do APK.

Pendências após conclusão remota: baixar o APK para pasta ignorada, validar assinatura e package no artefato, comparar o SHA-1 com o provisionado, instalar no aparelho e confirmar visualmente mapa/DEV/DEVICE. Não registrar coordenadas do aparelho.

Última consulta em **23/10/2026 às 13:34 BRT**: `IN_QUEUE`, cerca de 28 minutos desde o envio, sem logs de compilação ou erro reportado e sem estimativa disponível. O build remoto permanece submetido; não foi cancelado nem duplicado. Portanto, assinatura do APK, instalação e renderização no aparelho **ainda não foram validadas**. Após reconexão solicitada ao usuário, o ADB confirmou novamente um aparelho autorizado. Metro permanece preparado em modo development client. A continuidade depende da disponibilização do artefato pelo EAS.

## Resultado

Build enviado e aguardando execução no EAS; **APK ainda não gerado**. Conta EAS autenticada e repositório vinculado ao projeto existente **`@xucacodevs-team/cuidadoai`**, ID `a818695b-050b-4f13-84e4-2060d1f5d428`; nenhum segundo projeto criado. O keystore do perfil development foi provisionado no EAS. O usuário confirmou Maps SDK for Android habilitado, restrições Android/API aplicadas e chave configurada como Secret no ambiente development. O valor da chave não foi recebido nem exibido.

Par confirmado nas credenciais Android EAS:

```text
Package: com.cuidadoai.app
SHA-1:   8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38
```

Não foi baixado keystore ou senha. O SHA-1 é o fingerprint público da credencial provisionada; deverá ser conferido novamente no APK final antes da instalação.

O projeto não possuía `android.package`. Foi configurado `com.cuidadoai.app`, aprovado pelo usuário para o primeiro app próprio, com nome Cuidado Aí, slug `cuidadoai` (alinhado ao projeto EAS existente) e scheme `cuidadoai`. Expo SDK 57.0.28 e React Native 0.86.3 foram mantidos; react-native-maps permanece 1.27.2.

## Entregas

- `mobile/eas.json`: development client, distribuição interna, APK Android e credenciais gerenciadas pelo EAS.
- `mobile/plugins/with-android-maps.cjs`: wrapper do config plugin oficial de react-native-maps; injeta `GOOGLE_MAPS_ANDROID_API_KEY` somente no manifesto Android. Não coloca chave em `EXPO_PUBLIC_*`, options públicos ou `extra`.
- `mobile/scripts/check-android-build.cjs`: preflight sem exibir valores, também executado pelo hook pós-instalação EAS.
- `.gitignore`: proteção adicional para APK/AAB/keystores/credentials.json. O instalador Expo Go existente foi preservado e passou a ser ignorado.
- `.easignore` na raiz Git: archive somente do mobile, sem datasets, `.env`, credenciais e projetos nativos locais.
- [Guia Android](../../docs/mobile/android-development-build.md): conta Expo, certificado/SHA-1, habilitação Google, chave restrita, secrets EAS, build, verificação de assinatura e instalação no Redmi por ADB.

## Dependências e testes

Instalado `expo-dev-client` 57.0.20 por `expo install`, com suas dependências transitivas. Nenhuma versão de dependência existente foi alterada. EAS CLI executado via npx, sem adicioná-lo às dependências do app.

Typecheck, lint e **33 testes mobile** passaram, incluindo os 27 testes anteriores e seis testes de configuração nativa/segurança de build. A introspecção Expo com credencial artificial confirmou uma única entrada Maps no manifesto; a configuração pública não contém o valor. Sem chave, configuração pública/Metro continuam válidos e geração Android falha explicitamente. Regras do archive foram verificadas com caminhos artificiais de segredos e datasets.

Após o login, `eas build:inspect --stage archive` concluiu. A primeira inspeção detectou exclusão indevida de `mobile`; a regra foi corrigida para `!/mobile` e o teste passou a verificar a pasta antes dos filhos, como faz o copiador EAS. A segunda inspeção contém **75 arquivos**, todos os arquivos de build obrigatórios, zero arquivos proibidos (segredos/datasets/artefatos) e zero padrões de chave Maps/privada nos arquivos de código/configuração verificados. Diretório ignorado: `data-pipeline/local/android-build-archive-v2`. O upload para o build real foi realizado somente após a confirmação das restrições Google e do Secret EAS pelo usuário.

Warnings: Node reporta `MODULE_TYPELESS_PACKAGE_JSON` nos testes. A instalação reportou 10 avisos de vulnerabilidade npm (6 moderate / 4 high) e postinstall opcional não aprovado de `unrs-resolver`; não foi aplicado `audit fix` ou migração de dependências. Esses resultados não comprovam compilação/execução nativa, que ainda depende do build real.

## Escopo preservado

Nenhuma alteração nesta etapa em API, Risk Engine, fórmulas, snapshots, persistência, migrations, H3 ou fluxo DEV/DEVICE. Sem localização histórica, logs de coordenadas, conta Google criada automaticamente ou chave versionada. Sem commit automático.
