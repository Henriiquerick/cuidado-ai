# Sprint 2.9.2 — SDK 58 Security Migration

Revisão local em 05/11/2026. **Gate técnico do decoder atendido; Auth remoto não
liberado automaticamente.** Nenhuma migration remota, configuração de Auth/Google/
SMTP, EAS Build, Cloud Build, APK, convite, distribuição ou commit foi executado.

## Resultado e baseline

| Verificação | SDK 57 antes | SDK 58 depois |
| --- | --- | --- |
| Mobile completo | 85/85 | **94/94**, zero skips/falhas |
| Python completo, PostgreSQL descartável local | 187/187 | **193/193**, zero skips/falhas/erros |
| TypeScript estrito | passou | passou, sem legacy deep imports |
| ESLint | passou | passou |
| Expo Doctor | 20/21; 11 patches SDK57 desatualizados | **20/20** |
| Export Android local + test:bundle | passaram | passaram |
| npm audit | 22: 1 low, 16 moderate, 5 high | **12 moderate, 0 high, 0 critical, 0 low** |
| npm explain decoder | Router57 → query-string7.1.3 → decoder0.2.2 | nenhuma dependência encontrada (exit 1 esperado) |
| Sourcemap Android | decoder presente | decoder e query-string ausentes |

Números npm incluem pacotes afetados por propagação, não apenas advisories distintos.
O baseline foi executado novamente antes de instalar SDK58, inclusive Python.
Uma tentativa da suíte final Python não iniciou por limite temporário da revisão
automática de aprovação; após a continuidade do usuário, a execução autorizada
concluiu 193/193. Não houve contorno de permissões nem acesso ao Supabase remoto.

## Versões instaladas antes/depois

| Dependencia | Antes | Depois |
| --- | --- | --- |
| `@expo/ui` | 57.0.23 | 58.0.27 |
| `@react-native-async-storage/async-storage` | 2.2.0 | 2.2.0 |
| `@supabase/supabase-js` | 2.119.0 | 2.119.0 |
| `expo` | 57.0.28 | 58.0.23 |
| `expo-constants` | 57.0.22 | 58.0.15 |
| `expo-crypto` | 57.0.4 | 58.0.7 |
| `expo-dev-client` | 57.0.20 | 58.0.18 |
| `expo-device` | 57.0.2 | 58.0.5 |
| `expo-font` | 57.0.4 | 58.0.11 |
| `expo-glass-effect` | 57.0.4 | 58.0.5 |
| `expo-image` | 57.0.5 | 58.0.18 |
| `expo-linking` | 57.0.12 | 58.0.16 |
| `expo-location` | 57.0.22 | 58.0.20 |
| `expo-notifications` | 57.0.24 | 58.1.8 |
| `expo-router` | 57.0.26 | 58.0.30 |
| `expo-secure-store` | 57.0.4 | 58.0.2 |
| `expo-splash-screen` | 57.0.10 | 58.0.13 |
| `expo-status-bar` | 57.0.1 | 58.0.4 |
| `expo-symbols` | 57.0.3 | 58.0.4 |
| `expo-system-ui` | 57.0.4 | 58.0.7 |
| `expo-task-manager` | 57.0.21 | 58.0.13 |
| `expo-web-browser` | 57.0.3 | 58.0.7 |
| `react` | 19.2.3 | 19.3.0 |
| `react-dom` | 19.2.3 | 19.3.0 |
| `react-native` | 0.86.3 | 0.88.1 |
| `react-native-gesture-handler` | 2.32.0 | 3.3.0 |
| `react-native-maps` | 1.27.2 | 1.29.11 |
| `react-native-reanimated` | 4.5.1 | 4.7.1 |
| `react-native-safe-area-context` | 5.7.0 | 5.11.1 |
| `react-native-screens` | 4.26.2 | 4.30.1 |
| `react-native-url-polyfill` | 4.0.0 | 4.0.0 |
| `react-native-web` | 0.21.4 | 0.21.4 |
| `react-native-worklets` | 0.10.1 | 0.13.0 |
| `@types/react` | 19.2.18 | 19.3.0 |
| `eslint` | 9.39.5 | 9.39.5 |
| `eslint-config-expo` | 57.0.2 | 58.0.4 |
| `typescript` | 6.0.3 | 6.0.3 |

Versões são do package.json **instalado**, não apenas o range da raiz. O conjunto
Expo/RN/Maps foi selecionado por `expo install --fix`. Supabase JS, URL polyfill,
AsyncStorage e demais dependências diretas fora do conjunto permaneceram iguais.
Inventário adicional de módulos Expo nativos está em
`mobile/build/sprint292/native-modules-after.json`, ignorado pelo Git.

## Fluxo de upgrade e arquivos

Seguido o [fluxo oficial](https://docs.expo.dev/workflow/upgrading-expo-sdk-walkthrough/):
instalar expo58, alinhar dependências, executar Doctor e revisar as mudanças de versão.
Comandos usados: `expo install expo@^58.0.0 --npm`, `expo install --fix --npm`.
O npm encontrou ERESOLVE na árvore antiga Router57/Symbols57. Alinhados também
@types/react e eslint-config-expo aos ranges indicados pela própria CLI; a árvore
SDK57 e os lockfiles intermediários foram preservados em pastas locais ignoradas.
A resolução limpa usou `npm install --ignore-scripts --no-fund`, sem force, overrides
ou legacy-peer-deps. O novo lockfile foi verificado pelo Expo e pelos testes.

O backup de node_modules ficou inicialmente em mobile/build e entrou no glob amplo
do TypeScript. Foi movido para `data-pipeline/local/sprint292-sdk57/node_modules`,
fora do projeto mobile; nenhuma regra de tipos foi desativada para ocultar erros.
Os lockfiles/baseline permanecem em `mobile/build/sprint292/`.

Mudanças próprias desta sprint:

- `mobile/package.json`, `package-lock.json`: conjunto SDK58 e comando de auditoria
  de dependências runtime. Nenhuma nova dependência de aplicação fora da migração.
- `src/components/app-tabs.tsx`, `app-tabs.web.tsx`, `src/hooks/use-theme.ts`:
  fallback light para color scheme null e ref de Pressable compatível com instância.
- `src/alerts/runtime.ts`: enums de canal importados nominalmente pelo entrypoint
  público. Resolve falso negativo import/namespace do lint com exports SDK58;
  importância, privacidade, som e vibração mantidos. Sem deep import ou suppressão.
- `scripts/check-android-build.cjs`: guard SDK58 e Preview explícito, URL HTTPS
  nomeada sem IP literal/hostname local/credenciais. Não usa NODE_ENV como ambiente.
- `scripts/check-runtime-dependencies.mjs`: audit do lockfile e mapas Metro simples
  ou indexados, falhando se decoder/query-string voltarem.
- Testes `sdk58-navigation`, `sdk58-environment`, `alerts-native-adapter` e
  expectativas de versões em `android-build`.
- Migration candidata de contas, `test_alpha_accounts.py`, preflight SQL read-only
  e documentação de enrollment. Nenhuma migration anteriormente publicada alterada.

## Evidência do gate runtime

Router **58.0.30 não declara query-string**. O lockfile atual não contém query-string
nem decode-uri-component em nenhum caminho; npm explain confirma ausência do decoder.
Isso não é apenas mudança de versão: a auditoria percorreu as seções aninhadas do
sourcemap Metro final (**1.865 sources**), incluindo mapas indexados do SDK58.

| Pacote | Fontes no mapa final |
| --- | --- |
| decode-uri-component | **0** |
| query-string | **0** |
| glob / minimatch | 0 / 0 |
| zod / node-forge / uuid npm | 0 / 0 / 0 |

Bundle: `entry-e2e9901577d21dd5b778569013a9348b.js`, 3.142.628 bytes.
SHA-256: `480eabf606320834070ba059c35b183943caf95cbab785bc00e59ed73678c82a`.
Sourcemap SHA-256: `457328a360ed17b2213d013e7e51b41a8e21dbc15c9114e0f0e65b75863b1405`.
Export release JS via `--platform android --no-bytecode --source-maps`; **não é APK
assinado, compilação R8 ou execução Hermes no aparelho**. A URL Alpha usada foi
a existente; Supabase URL/publishable key foram artificiais para export sem Auth real.

`test:bundle` aprovou os assets JS/JSON, sem DSNs, credencial administrativa ou
metadados de risco internos. O scanner verifica marcadores conhecidos; não constitui
garantia universal contra qualquer segredo. Nenhuma chave Maps real foi lida pelo
export/introspecção; esta última usou valor artificial e salvou somente um booleano.

## Advisories remanescentes

Não há HIGH remanescente, inclusive no tooling. Os 12 moderate decorrem de **dois**
advisories diretos e propagação pelos consumidores de build/lint:

| Advisory | Instalado | Correção publicada | Classificação / superfície |
| --- | --- | --- | --- |
| [GHSA-3g3m-2fjr-6pw4 / CVE-2026-118773](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) | glob13.0.6 | 14.0.2 | Tooling; padrões/árvores adversários podem consumir recursos durante build, não consulta/Auth mobile. |
| [GHSA-g3hv-75wg-m249 / CVE-2026-118764](https://github.com/advisories/GHSA-g3hv-75wg-m249) | minimatch10.2.6 | 11.0.1 | Tooling glob/fingerprint/ESLint; padrões adversários, ausente do bundle. Cópias3.1.5 fora do range deste advisory. |

Consumidores afetados: expo, @expo/cli, @expo/fingerprint, glob, minimatch,
eslint-config-expo, eslint-plugin-expo, @typescript-eslint/eslint-plugin, parser,
type-utils, typescript-estree e utils. `npm explain glob/minimatch --json` preservado
localmente; exemplos: mobile → expo → CLI → glob → minimatch e mobile →
eslint-config-expo → typescript-eslint → typescript-estree → minimatch.
Não aplicar majors isolados para zerar tooling fora do conjunto recomendado.
Revisitar antes de release futura; não receber projeto/padrões de terceiros sem revisão.
Node-forge1.4.3 e zod4.6.7 estão fora dos ranges HIGH anteriormente auditados.

## React Native 0.88 / Router58

A [Strict TypeScript API](https://reactnative.dev/docs/strict-typescript-api) mudou
o tipo de color scheme e refs. A ref do adaptador web de tabs agora usa o tipo do
Pressable público; não há any/cast para esconder incompatibilidade. Nenhum
`react-native-legacy-deep-imports` foi habilitado. Não há uso na aplicação de
InteractionManager, Touchable root, NativeMethods, Modal.animated ou props removidas
de StatusBar; nenhuma troca de comportamento necessária nesses pontos.

Revisada a [migração Router57→58](https://docs.expo.dev/router/migrate/sdk-57-to-58/).
O app usa uma única raiz Stack, hrefs e não persiste route keys/estado interno de
navegação. ExperienceProvider continua acima da Stack; câmera/assessment não se
tornaram estado do Router. Dispatch ocorre em handlers/efeitos, não durante render.
O router de módulo segue suportado após a raiz montar; não foi feita uma refatoração
geral de navegação. Web output permanece static e não há server loaders/API routes.

Testes novos executam AccountProvider/controller reais com React/Linking/AppState
simulados: initial URL no cold start, evento no warm start, callback da conta,
URLs inválidas/duplicadas/fragmentos/fora de origem e remoção de credenciais do estado
de rota. `cuidadoai://auth/callback` preservado; código original só vai ao exchange
PKCE. Não há callback ou OAuth real nesta sprint. Back nativo e dispatch na Stack
real requerem teste físico futuro; não confundir fakes com execução do navegador.

## Ambiente e Preview

SDK58 define development/production por comando, e não carrega modos customizados
via NODE_ENV. O app já escolhe o transporte por `EXPO_PUBLIC_APP_ENV`, não NODE_ENV.
Mantidos eas.json, ambiente Preview e a API Alpha:
`https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app`.

Guard exige APP_ENV=preview quando EAS_BUILD_PROFILE=preview, HTTPS sem credenciais,
query/hash/path adicional, IP literal ou hostname local. Testes demonstram o mesmo
POST JSON sem identidade para NODE_ENV development/production/test/preview. Testes
unitários rodam fora do env Preview; export usa EXPO_NO_DOTENV=1 e valores explícitos,
evitando herdar a API LAN de .env.local. Não foi alterado ou impresso conteúdo de env
privado. EXPO_PUBLIC nunca recebe segredo. Sem nova config dinâmica.

O guard é sintático: não faz resolução DNS nem promete impedir DNS privado malicioso.
A futura auditoria do APK deve confirmar a URL Alpha exata antes de instalação.
Referência: [ambientes Expo](https://docs.expo.dev/guides/environment-variables/).

## Android R8 e módulos nativos

Inspeção do `expo/template.tgz` instalado confirma
`android.enableMinifyInReleaseBuilds=true` e preset proguard-android-optimize.
**R8 não foi desabilitado**; nenhuma keep rule customizada adicionada sem evidência.

| Grupo | Inspeção local | Limite |
| --- | --- | --- |
| Location / Task Manager / Notifications | consumerProguardFiles declarados; Task Manager tem reflexão e regras de consumidores | Validar tarefa/notificação em APK release otimizado. |
| Expo / expo-modules-core | Regras gerais de autolinking, módulos e JNI fornecidas pelas bibliotecas | Não prova comportamento de todo módulo do app. |
| react-native-maps1.29.11 | Reflexão de DraweeView.onAttachedToWindow em MapMarker.java; integração Maps preservada | Revalidar marcador/câmera/gestos e imagens no release; não supor keep rule necessária sem falha. |
| SecureStore / Crypto | Busca dirigida não encontrou Class.forName; continuam módulos oficiais | Validar sessão persistida/RNG/PKCE após fechar/reabrir release. |
| Supabase JS / URL polyfill | JavaScript, fora do shrinker Java/Kotlin | Cobertos por testes/export; Auth real não executado. |
| Gesture Handler / Reanimated / Worklets / Screens / Safe Area / AsyncStorage / demais Expo | Versões alinhadas, Doctor e export aprovados | Compilação Android/JNI e execução nativa ainda não comprovadas. |

Não há pastas android/ios versionadas novas nem alteração manual de projeto nativo.
Fontes: [SDK58](https://expo.dev/changelog/sdk-58),
[R8/keep rules](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview).

## Background / notifications / SecureStore / Maps

- Mantida API **estável** expo-location; nenhum import de location/next.
  300m, mínimo60s, Balanced, cooldown30min, OFF default e posição apenas em RAM.
  Task global, foreground service Android visível e permissões separadas preservados.
- Handler foreground explícito: banner/lista true, som/badge false. SDK58 mudou
  defaults e timeout; handler permanece pequeno, sem I/O. Canal somnull/vibraçãofalse,
  conteúdo local, sem chamada de registro/get push token nem nova configuração FCM.
  Eventos vazios/erro de task não consultam dados. Testes executam adapter real com OS fake.
- Introspecção confirmou location background/foreground service/POST_NOTIFICATIONS
  no Android e WhenInUse/Always + UIBackgroundModes location no iOS. Merge final de
  manifest, permissões reais, bateria/force-stop e entrega só no aparelho.
- Sessão/PKCE verifier continuam SecureStore segmentado, escrita atômica e remoção
  no logout; RNG e S256 oficiais preservados. Testes SDK Auth usam transporte fake;
  não configuram Supabase real nem alteram token de usuário.
- Package **com.cuidadoai.app**, scheme **cuidadoai**, plugin Maps e configuração da
  chave preservados. Introspecção com chave artificial confirmou inserção nativa.
  Maps atualizado somente para versão recomendada SDK58. Teste do RegionMap real
  com MapView fake verifica camera/marker/gestos após remount e recenter sem reconsulta.
  Os testes de sessão preservam consulta/câmera ao sair/voltar; identidade visual,
  guidance, Risk API e fluxos DEV/DEVICE não foram redesenhados.

Fontes versionadas: [Location](https://docs.expo.dev/versions/v58.0.0/sdk/location/),
[Task Manager](https://docs.expo.dev/versions/v58.0.0/sdk/task-manager/),
[Notifications](https://docs.expo.dev/versions/v58.0.0/sdk/notifications/),
[SecureStore](https://docs.expo.dev/versions/v58.0.0/sdk/securestore/),
[Crypto](https://docs.expo.dev/versions/v58.0.0/sdk/crypto/),
[Maps](https://docs.expo.dev/versions/v58.0.0/sdk/map-view/).

## Enrollment e lifecycle local

Migration candidata `20261105000100_alpha_accounts.sql` revisada; nunca aplicada
remotamente. [Desenho e evidências](../../docs/security/alpha-enrollment-v1.md).
Tabela privada nasce vazia: cinco slots, email normalizado único, enabled e UUID.
Hook Before User Created INVOKER, search_path vazio, SELECT/EXECUTE só para
supabase_auth_admin (owner administrativo gerencia convites); sem lista no mobile.
Email/Google passam pelo mesmo hook, e falhas negam criação.

Trigger de vínculo UUID atômico fecha corrida e nega usuário sem convite mesmo se
hook for omitido; não dispensa configurar o hook. RLS consulta email confirmado
**atual**, convite habilitado e UUID vinculado. Mudança de email/revogação bloqueiam
perfil/preferências mesmo com subject de JWT antigo. Autoexclusão de conta confirmada
revogada permanece possível; não promete invalidação instantânea de todos os JWTs.

10 testes PostgreSQL de contas passaram (incluídos nos193): cinco slots, malformed,
email/Google, normalização/unique, roles, erro de leitura, concorrência (um sucesso),
conta prévia, vínculoUUID, revogação, emailchange, cascades e staleJWT. auth.uid é um
stand-in de testes; ownership real, hook/GoTrue/identity-linking, SMTP, Storage e
renovação de sessões exigem futura validação remota autorizada.

## Evidências e pendências de revisão

Logs sanitizados e JSONs ignorados: `mobile/build/sprint292/` (baseline/final,
versions, audit, explain, doctor, bundle/map hashes, native config, templateR8).
Python: `data-pipeline/local/sprint292-python-before.log` e `...-after.log`.
Novo comando repetível: `npm run test:runtime-dependencies` após export com sourcemaps.

Warnings: Node MODULE_TYPELESS_PACKAGE_JSON, depreciação Starlette/httpx, aviso de
suporte eslint9.39.5; nenhum bypass/upgrade fora de escopo para silenciá-los.
O gate runtime foi atendido no export analisado. Restam advisories moderate de
tooling, validação do APK R8/Maps/background no aparelho e gates operacionais de Auth,
SMTP e enrollment remoto. **Parar para revisão humana local.** Nenhuma autorização
de build remoto, implantação ou testers foi inferida deste resultado.
