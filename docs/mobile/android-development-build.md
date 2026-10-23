# Android development build — Cuidado Aí / Expo SDK 57

## Identidade e escopo

Antes desta preparação, `android.package` não estava definido em `mobile/app.json`. O identificador configurado e **aprovado pelo usuário** para o primeiro app Android é **`com.cuidadoai.app`**. Nome instalado: **Cuidado Aí**; slug: `cuidadoai`; scheme: `cuidadoai`. O slug corresponde ao projeto EAS já existente **`@xucacodevs-team/cuidadoai`**, vinculado pelo ID **`a818695b-050b-4f13-84e4-2060d1f5d428`**. Nenhum segundo projeto foi criado. Alterar o package depois exige outra restrição Google e outro app instalado.

Permanecem Expo **57.0.28**, React Native **0.86.3** e `react-native-maps` **1.27.2**. A dependência nova é `expo-dev-client` **57.0.20**, instalada com `npx expo install expo-dev-client`. Nenhuma dependência existente mudou de versão nessa instalação. O perfil `development` em `mobile/eas.json` gera APK interno com development client. Não é uma publicação na Play Store nem um build de produção.

API local, Risk Engine, H3, snapshots e fluxo DEV/DEVICE permanecem os mesmos. O aparelho abrirá o aplicativo próprio, não o Expo Go. A API continua sendo acessada por `EXPO_PUBLIC_RISK_API_URL` na configuração já existente.

## Chave nativa e plugin

`mobile/plugins/with-android-maps.cjs` chama o **config plugin oficial de react-native-maps** com `androidGoogleMapsApiKey`, obtida de `GOOGLE_MAPS_ANDROID_API_KEY`. O valor fica em memória durante o build e é inserido em `com.google.android.geo.API_KEY` no manifesto Android gerado. Não fica em opções de plugin do `app.json`, `extra`, código TypeScript ou variáveis `EXPO_PUBLIC_*`.

O Metro e a configuração pública funcionam sem chave. Gerar o Android sem ela falha com mensagem explícita; não há chave de fallback. O hook `eas-build-post-install` verifica SDK/package/presença da chave antes da compilação. Esse check **não valida** habilitação, billing ou restrições na conta Google.

A chave nativa necessariamente pode ser extraída do APK. Mantê-la fora do Git e do JavaScript não a transforma em segredo de backend: a proteção efetiva é **package + certificado SHA-1 + somente Maps SDK for Android**. Credenciais PostgreSQL/service-role nunca entram no app ou no EAS.

Arquivos `.env*`, keystores, `credentials.json`, APKs e AABs estão ignorados. A `.easignore` fica na **raiz Git do monorepo**, usada pelo empacotamento EAS: somente o mobile entra, excluindo credenciais, pastas nativas geradas, dependências locais e dados do pipeline. Não salvar a saída de `expo config --type introspect` com chave real: ela contém o manifesto nativo. Não imprimir `.env.local` ou dumps de configuração completos.

## 1. Conta Expo e certificado antes do build

**Provisionado em 23/10/2026:** conta autenticada, projeto existente vinculado e novo keystore JKS associado ao perfil `development` / `com.cuidadoai.app`. O EAS não tinha keystore para esse perfil e o gerou no serviço de credenciais. Nenhum keystore/senha foi baixado ou versionado.

Par a cadastrar em **Application restrictions → Android apps** no Google Cloud:

```text
Package: com.cuidadoai.app
SHA-1:   8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38
```

Fingerprint consultado pelo EAS CLI nas credenciais Android do perfil development. O APK ainda não foi gerado; a verificação final do certificado do artefato continua obrigatória antes da instalação. Não gerar outro keystore para repetir o build.

Os comandos abaixo documentam o procedimento. Login, vinculação e criação do keystore já foram concluídos; para consultar novamente, usar apenas o último comando. Executar em `mobile/`, no terminal local:

```powershell
npx.cmd --yes eas-cli@latest login
npx.cmd --yes eas-cli@latest whoami
npx.cmd --yes eas-cli@latest init --id a818695b-050b-4f13-84e4-2060d1f5d428 --non-interactive
npx.cmd --yes eas-cli@latest credentials:configure-build --platform android --profile development
npx.cmd --yes eas-cli@latest credentials --platform android
```

O `init --id` vincula o projeto existente, sem criar outro. O `extra.eas.projectId` adicionado pelo CLI é identificação pública, não uma credencial. Nas credenciais Android, selecionar o perfil `development` e `com.cuidadoai.app`, reutilizar o keystore já provisionado e consultar o **SHA-1 Certificate Fingerprint**. Ele também pode ser consultado no painel Expo → projeto → Credentials → Android → application identifier.

Não usar SHA-1 do Expo Go, do aparelho, do APK por hash de arquivo ou de um `debug.keystore` aleatório. O certificado precisa corresponder ao APK efetivamente assinado. Reutilizar o mesmo keystore nos próximos builds para preservar a identidade e as restrições.

Se houver um keystore próprio, o fingerprint pode ser consultado sem passar senha na linha de comando:

```powershell
# Usar o caminho/alias do keystore realmente configurado para o build.
& 'C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe' -list -v -keystore '<CAMINHO_DO_KEYSTORE>' -alias '<ALIAS>'
```

O comando solicita a senha localmente. Não enviar o keystore ou senha no chat. O SHA-1 é um fingerprint público; não permite assinar o app.

## 2. Habilitar Maps e criar a chave restrita

No projeto Google Cloud escolhido para o app:

1. Confirmar a configuração de billing exigida pelo Google Maps Platform.
2. Em APIs & Services → Library, habilitar **Maps SDK for Android** (`maps-android-backend.googleapis.com`). Não é Maps JavaScript API, Geocoding ou Places.
3. Em Credentials, criar uma chave dedicada ao development build Android.
4. Em **Application restrictions**, selecionar **Android apps** e adicionar `com.cuidadoai.app` com o SHA-1 do certificado do passo anterior.
5. Em **API restrictions**, selecionar **Restrict key**, permitindo somente **Maps SDK for Android**. Salvar ambas as restrições antes de usar a chave no build.

Não remover restrições para contornar um mapa em branco. Se o APK final apresentar outro certificado, corrigir a configuração de assinatura ou registrar o par exato autorizado antes de testar.

Habilitar o SDK no Google Cloud é uma operação externa; instalar o módulo npm ou gerar o Android não habilita a API automaticamente. O usuário confirmou no projeto **Cuidado-Ai**: Maps SDK for Android habilitado, restrição Android para o package/SHA-1 acima, restrição de API somente Maps SDK for Android e Secret no ambiente EAS development. Essa configuração não foi inspecionada diretamente na conta Google; o valor da chave não foi recebido nem exibido.

## 3. Fornecer a chave sem Git ou histórico de comandos

No painel **Expo → projeto → Environment variables**, criar no ambiente **development**:

| Nome | Visibilidade | Uso |
| --- | --- | --- |
| `GOOGLE_MAPS_ANDROID_API_KEY` | Secret | Chave Android já restrita |
| `EXPO_PUBLIC_RISK_API_URL` | Plain text | Endereço LAN explicitamente habilitado da API local |
| `EXPO_PUBLIC_RISK_DEV_LATITUDE` | Plain text | Latitude sintética DEV já usada pelo projeto |
| `EXPO_PUBLIC_RISK_DEV_LONGITUDE` | Plain text | Longitude sintética DEV já usada pelo projeto |

Preferir o formulário de secret do painel para colar a chave. Não usar `--value CHAVE` no terminal, não colocar a chave no chat, nem em `eas.json`. O CLI atual também oferece `eas env:set`, mas não é necessário para essa configuração pelo painel.

Secrets EAS não ficam disponíveis na resolução local de config; o wrapper foi preparado para isso e exige a chave somente ao gerar o manifesto no builder. `.env.local` não é enviado ao EAS. Para Metro/DEV/DEVICE no computador, manter os valores públicos já configurados em `mobile/.env.local`.

Para um build nativo local futuro, a chave pode ser adicionada manualmente a `.env.local` sob `GOOGLE_MAPS_ANDROID_API_KEY`, sem prefixo público. `npm.cmd run check:android-build` verifica presença sem mostrar o valor. Não é necessário copiar uma chave real localmente para usar somente EAS.

## 4. Revisar o pacote e gerar APK

Com sessão EAS, projeto, assinatura, Maps habilitado e chave restrita configurados:

```powershell
# Em mobile/. Escolher uma pasta nova de inspeção; não usar --force.
npx.cmd --yes eas-cli@latest build:inspect --platform android --profile development --stage archive --output ../data-pipeline/local/android-build-archive
npx.cmd --yes eas-cli@latest build --platform android --profile development
```

Antes de enviar o build, revisar que o archive contém `mobile/` e não contém `.env.local`, chave, `credentials.json`, keystore, `data-pipeline/`, `.xlsx` ou `.parquet`. Não usar `EAS_NO_VCS` para contornar as regras de empacotamento. Os diretórios Android/iOS são gerados por CNG no builder; não editar arquivos nativos à mão.

Após o build, baixar o APK pelo painel EAS para uma pasta ignorada, por exemplo `mobile/build/cuidado-ai-development.apk`. O link de distribuição interna dá acesso ao APK; não publicá-lo como distribuição de produção.

## 5. Confirmar SHA-1 do APK e instalar no Redmi

Usar uma versão de Build Tools instalada. Este comando mostra o certificado do artefato real, sem extrair a chave Maps:

```powershell
$androidSdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
# Nesta máquina, o JBR do Android Studio fornece Java 21 para as ferramentas.
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
# Substituir <VERSAO_INSTALADA> pela pasta existente em build-tools.
& "$androidSdk\build-tools\<VERSAO_INSTALADA>\apksigner.bat" verify --print-certs .\build\cuidado-ai-development.apk
```

Comparar **Signer #1 certificate SHA-1 digest** com a restrição Google. O APK é a verificação final: não assumir que um certificado de release, Play App Signing ou debug local corresponde ao perfil EAS. Nunca ampliar para chave irrestrita em caso de divergência.

```powershell
$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
& $adb devices
& $adb install -r .\build\cuidado-ai-development.apk
npm.cmd run start:dev-client
```

Abrir **Cuidado Aí** no Redmi Note 14 Pro 5G e usar o QR/deep link do servidor em modo **development build**. Não selecionar Expo Go. O cliente próprio pode coexistir com ele. Deixar computador e aparelho na mesma rede; manter API em modo LAN explícito. A porta 8081 é do Metro, não deve ser usada por servidor de prévia estática. Se já houver Metro em modo Expo Go, parar esse processo no terminal e iniciar o comando acima.

Em `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, conferir a assinatura do APK existente. Não desinstalar automaticamente: remover o app pode apagar seu estado local.

## 6. Validação no aparelho

- Ao abrir, São Paulo deve aparecer com ruas, sem solicitar localização automaticamente.
- DEV: consultar o ponto sintético; confirmar marcador, centralização e assessment, preservando NULL e disclaimer.
- DEVICE: solicitar permissão explicitamente e confirmar uma única localização, mapa e assessment; não registrar coordenadas.
- Recentrar/recarregar o mapa não deve consultar novamente a API ou obter nova localização.
- Permissão negada/API offline continuam com os estados existentes. Background não cria acompanhamento ou histórico.
- Se houver erro, monitorar somente o PID de `com.cuidadoai.app` e mensagens selecionadas do SDK Maps; não coletar logcat completo nem chave.

## Situação desta preparação

Plugin e profile configurados; introspecção Android validada com chave artificial e ausência de chave na configuração pública testada. **33 testes mobile passaram**, assim como typecheck e lint, após a vinculação e a correção de empacotamento. Conta autenticada, projeto existente vinculado e SHA-1 do keystore EAS obtido.

A inspeção real via `eas build:inspect --stage archive` revelou que a exclusão inicial também omitia `mobile`: o copiador verifica o caminho da pasta sem barra final. A exceção foi corrigida para `!/mobile` e ganhou teste de regressão. A segunda inspeção gerou **75 arquivos**, somente `.easignore` e `mobile/`, com todos os arquivos de build obrigatórios, sem `.env`, keystore, credentials.json, APKs ou datasets e sem padrões de chave Maps/privada nos arquivos de código/configuração verificados. Artefato local ignorado: `data-pipeline/local/android-build-archive-v2`.

Após a confirmação do usuário sobre as restrições Google e o Secret, foi iniciado o build Android [`759144ab-3ee9-42ef-8626-8f423d4b6a9c`](https://expo.dev/accounts/xucacodevs-team/projects/cuidadoai/builds/759144ab-3ee9-42ef-8626-8f423d4b6a9c). O APK, sua assinatura e a instalação serão conferidos após a execução remota. Metro está preparado em modo development client; a integração DEV com a API local passou. O teste físico de mapa/DEV/DEVICE permanece pendente do APK. Nenhum commit automático.

## Referências

- [Expo SDK 57 / react-native-maps](https://docs.expo.dev/versions/v57.0.0/sdk/map-view/)
- [Development builds](https://docs.expo.dev/develop/development-builds/introduction/)
- [Variáveis e secrets EAS](https://docs.expo.dev/eas/environment-variables/usage/)
- [Credenciais de assinatura EAS](https://docs.expo.dev/app-signing/managed-credentials/)
- [Archive EAS em repositórios Git](https://github.com/expo/fyi/blob/main/eas-build-archive.md)
- [Configuração do Maps SDK for Android](https://developers.google.com/maps/documentation/android-sdk/get-api-key)
- [Restrições recomendadas pelo Google](https://developers.google.com/maps/api-security-best-practices)
- [Verificação de assinatura com apksigner](https://developer.android.com/tools/apksigner)
