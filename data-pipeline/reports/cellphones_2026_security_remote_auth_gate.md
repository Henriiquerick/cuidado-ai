# Sprint 2.9.1 ? Security & Remote Auth Gate

Data: 2026-11-05. Resultado: **NO-GO para Auth externo**. Revisao e testes locais;
nenhuma migration remota, Dashboard, credencial, APK, EAS/Cloud Build ou commit.
Risk Engine, API, H3, snapshot, Maps e infraestrutura preservados.

## Audit e patch

`npm audit --json`: antes 23 (1 low, 16 moderate, 6 high); depois **22 (1 low,
16 moderate, 5 high)**. Contagem npm inclui dependentes afetados; nao representa
15 CVEs independentes HIGH. A tabela lista os 15 advisories moderate/high distintos
presentes antes da correcao, inclusive os removidos pelo patch.

Unica alteracao de dependencia: `npm update node-forge --ignore-scripts --no-audit
--no-fund`, **1.4.0 -> 1.4.3**, uma entrada de pacote atualizada no lockfile;
sem major, force, scripts de instalacao ou troca de SDK. Sem nova dependencia direta.

## Tabela completa de advisories

| GHSA / CVE | Severidade | Instalado antes/depois | Primeira correcao indicada pelo GHSA | Falha | Superficie |
| --- | --- | --- | --- | --- | --- |
| [GHSA-vcc3-ghjq-m6fr](https://github.com/advisories/GHSA-vcc3-ghjq-m6fr) / CVE-2026-45822 | moderate | decode-uri-component 0.2.2 | 0.5.0 | decode-uri-component: Denial of service via exponential decoding of malformed percent-encoded input | runtime; bloqueador |
| [GHSA-qr28-fpjm-wq7f](https://github.com/advisories/GHSA-qr28-fpjm-wq7f) / CVE-2026-118664 | high | decode-uri-component 0.2.2 | 0.5.1 | decode-uri-component vulnerable to denial of service via quadratic replacement of percent-encoded runs | runtime; bloqueador |
| [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) / CVE-2026-118773 | moderate | glob 13.0.6 | 14.0.2 | Glob: AbortSignal cancellation bypass allows post-timeout filesystem traversal | tooling; ver superficie abaixo |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) / CVE-2026-118764 | moderate | minimatch 10.2.6 | 11.0.1 | minimatch has potential denial of service via globparts amplification | tooling; ver superficie abaixo |
| [GHSA-86w9-cpqp-85rv](https://github.com/advisories/GHSA-86w9-cpqp-85rv) / CVE-2026-85393 | high | node-forge 1.4.0 -> 1.4.3 | Nao declarada no GHSA; range npm <=1.4.0, ausente no audit 1.4.3 | node-forge RSA PKCS#1 v1.5 signature verification accepts extra nested DigestAlgorithm elements | tooling; ver superficie abaixo |
| [GHSA-6wvx-3r32-xmcg](https://github.com/advisories/GHSA-6wvx-3r32-xmcg) / CVE-2026-118777 | moderate | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: Prototype Pollution in forge.http cookie handling via a malicious Set-Cookie | tooling; ver superficie abaixo |
| [GHSA-525v-9gp9-w22h](https://github.com/advisories/GHSA-525v-9gp9-w22h) / CVE-2026-118778 | moderate | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: TLS client crash when the server sends no certificate | tooling; ver superficie abaixo |
| [GHSA-7wch-p9px-956x](https://github.com/advisories/GHSA-7wch-p9px-956x) / CVE-2026-118779 | high | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: Regular expression denial of service in PEM decoding (pem.decode) | tooling; ver superficie abaixo |
| [GHSA-5cwg-6vw7-rj6p](https://github.com/advisories/GHSA-5cwg-6vw7-rj6p) / CVE-2026-119186 | moderate | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: AES-GCM authentication bypass via unvalidated tagLength option | tooling; ver superficie abaixo |
| [GHSA-jc66-7q78-782g](https://github.com/advisories/GHSA-jc66-7q78-782g) / CVE-2026-118782 | high | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: PKCS#12 MAC forgery and constant-key PBE via zero iteration count | tooling; ver superficie abaixo |
| [GHSA-8hrf-8g6f-7xwp](https://github.com/advisories/GHSA-8hrf-8g6f-7xwp) / CVE-2026-119188 | high | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: Denial of service in TLS record processing via a record interleaved with a fragmented handshake message | tooling; ver superficie abaixo |
| [GHSA-hqq3-7jhf-c5jx](https://github.com/advisories/GHSA-hqq3-7jhf-c5jx) / CVE-2026-119187 | high | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: Denial of service in TLS record processing via call stack exhaustion | tooling; ver superficie abaixo |
| [GHSA-5x38-2vff-x55p](https://github.com/advisories/GHSA-5x38-2vff-x55p) / CVE-2026-119190 | high | node-forge 1.4.0 -> 1.4.3 | 1.4.1 | Forge: X.509 basicConstraints bypass in verifyCertificateChain() via deprecated extension OIDs 2.5.29.10 and 2.5.29.13 | tooling; ver superficie abaixo |
| [GHSA-w5hq-g745-h8pq](https://github.com/advisories/GHSA-w5hq-g745-h8pq) / CVE-2026-41907 | moderate | uuid 7.0.3 | 11.1.1, 12.0.1, 13.0.1 | uuid: Missing buffer bounds check in v3/v5/v6 when buf is provided | tooling; ver superficie abaixo |
| [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) / CVE-2023-54404 | high | zod 3.25.76 | 4.6.6 | Zod can exhaust memory while validating oversized constrained collections | tooling; ver superficie abaixo |

A API publica GitHub e o npm registry nem sempre apresentam a mesma metainformacao:
para GHSA-86w9-cpqp-85rv nao ha first_patched_version declarado. A ausencia no audit
apos 1.4.3 e evidencia do range do registry, nao certificacao criptografica independente.

## Runtime, explorabilidade e impacto por pacote

- **decode-uri-component**: inclui `/node_modules/decode-uri-component/index.js`
  no sourcemap Android release. Cadeia Router -> query-string -> decoder. URLs e
  deep links sao input externo; custos de parsing permitem DoS. Callback limitado
  e native-intent sanitizado reduzem superficie, mas nao demonstram que todos os
  caminhos do Router passam por essa protecao. HIGH continua bloqueador.
- **node-forge**: ausente no sourcemap; CLI Expo/certificados de desenvolvimento.
  Nao implementa a criptografia PKCE do app. RSA/X509/PEM, PKCS12, TLS, cookies e
  AES-GCM do advisory seriam relevantes se ferramentas processassem material
  malicioso. Patch 1.4.3 dentro do range existente, sem impacto de API observado.
- **glob**: ausente do bundle, descoberta de arquivos em build/CLI. Padroes ou
  arvores adversarias podem consumir recursos do processo de desenvolvimento.
  Correcao 14.0.2 exige major de 13; nao aplicada.
- **minimatch**: ausente do bundle; glob/lint/config. Padroes adversarios podem
  consumir CPU. Copias 3.1.5 nao pertencem ao range >=7 deste advisory; cadeias abaixo
  restringem-se a 10.2.6 afetado. Correcao 11.0.1 exige major; nao aplicada.
- **uuid**: pacote npm uuid7 ausente do bundle; xcode gera IDs de projeto durante
  tooling. Falha em APIs v3/v5/v6 com buffers; nao e o UUID interno do Expo no bundle.
  Ausencia do pacote reduz superficie mobile, nao garante seguranca de todo tooling.
  Primeiro patch aplicavel de linha moderna 11.1.1; major desde7, nao aplicado.
- **zod**: ausente no bundle; Expo CLI e lint validam estruturas/configuracoes.
  Colecoes grandes controladas externamente podem causar DoS nessas ferramentas;
  nao participa do parsing Auth do aplicativo. 3.25.76 ->4.6.6 e major; nao aplicado.

Evidencia: export local Android `--no-bytecode --source-maps`, ambiente artificial
Supabase sem credenciais; busca de sources de pacotes exatos. Os paths de UUID em
`expo-modules-core/src/uuid` nao sao `node_modules/uuid`. Ausencia neste export nao
abrange web, dev-client nem todas as tarefas de build. Auditoria nao equivale a pentest.

## Por que nao forcar o decoder corrigido

Registry: Router57 mais recente consultado 57.0.30 ainda pede query-string^7.1.3;
query-string7.1.3 pede decoder^0.2.2 e usa require como funcao. Decoder0.5.1 e ESM.
Prova isolada com tarball oficial: `typeof require(decoder0.2.2) = function`,
`typeof require(decoder0.5.1) = object`, `.default = function`. Trocar override
quebra o contrato do consumidor; numeracao 0.x nao garante compatibilidade minor.
Nao aplicado override nem patch artesanal de criptografia/decoder.

Alternativas para revisao humana: (1) manter Auth fechado e aguardar backport
CommonJS/Router57 compativel; (2) autorizar estudo de adaptacao revisada do consumidor,
com testes Metro/Hermes/deep-link e sem presumir que override resolve; (3) avaliar
upgrade maior em sprint separada. SDK58 nao foi instalado nem apresentado como cura
comprovada. Recomendacao atual: opcao1 enquanto nao houver correcao validada.

## Cadeias completas

Geradas por `npm explain --json` antes do patch; todas as arestas prod/dev ate a raiz,
sem repetir enlaces peer/peerOptional (nao sao uma nova instalacao). node-forge agora
1.4.3 no mesmo local; demais versoes inalteradas. Cada advisory herda as cadeias do
respectivo pacote, sem omissao das rotas transitivas afetadas.

### decode-uri-component

```text
mobile@root -> expo-router@57.0.26 -> query-string@7.1.3 -> decode-uri-component@0.2.2
```

### glob

```text
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/inline-modules@0.1.8 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/cli@57.0.29 -> glob@13.0.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> glob@13.0.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> glob@13.0.6
mobile@root -> expo-splash-screen@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/config@57.0.10 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/fingerprint@0.20.14 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/local-build-cache-provider@57.0.9 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6
mobile@root -> expo@57.0.28 -> @expo/local-build-cache-provider@57.0.9 -> @expo/config@57.0.10 -> glob@13.0.6
```

### minimatch

```text
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/inline-modules@0.1.8 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/cli@57.0.29 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
expo@57.0.28 -> @expo/metro-config@57.0.13 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> eslint-config-expo@57.0.2 -> @typescript-eslint/eslint-plugin@8.72.0 -> @typescript-eslint/type-utils@8.72.0 -> @typescript-eslint/typescript-estree@8.72.0 -> minimatch@10.2.6
mobile@root -> eslint-config-expo@57.0.2 -> @typescript-eslint/eslint-plugin@8.72.0 -> @typescript-eslint/type-utils@8.72.0 -> @typescript-eslint/utils@8.72.0 -> @typescript-eslint/typescript-estree@8.72.0 -> minimatch@10.2.6
mobile@root -> eslint-config-expo@57.0.2 -> @typescript-eslint/eslint-plugin@8.72.0 -> @typescript-eslint/utils@8.72.0 -> @typescript-eslint/typescript-estree@8.72.0 -> minimatch@10.2.6
mobile@root -> eslint-config-expo@57.0.2 -> @typescript-eslint/parser@8.72.0 -> @typescript-eslint/typescript-estree@8.72.0 -> minimatch@10.2.6
mobile@root -> eslint-config-expo@57.0.2 -> eslint-plugin-expo@1.2.1 -> @typescript-eslint/utils@8.72.0 -> @typescript-eslint/typescript-estree@8.72.0 -> minimatch@10.2.6
mobile@root -> expo-splash-screen@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/fingerprint@0.20.14 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/fingerprint@0.20.14 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/local-build-cache-provider@57.0.9 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
mobile@root -> expo@57.0.28 -> @expo/local-build-cache-provider@57.0.9 -> @expo/config@57.0.10 -> glob@13.0.6 -> minimatch@10.2.6
```

### node-forge

```text
mobile@root -> expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/code-signing-certificates@0.0.6 -> node-forge@1.4.0
mobile@root -> expo@57.0.28 -> @expo/cli@57.0.29 -> node-forge@1.4.0
```

### uuid

```text
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/inline-modules@0.1.8 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/cli@57.0.29 -> @expo/prebuild-config@57.0.18 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
expo@57.0.28 -> @expo/metro-config@57.0.13 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
mobile@root -> expo-splash-screen@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
mobile@root -> expo@57.0.28 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
mobile@root -> expo@57.0.28 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
mobile@root -> expo@57.0.28 -> @expo/local-build-cache-provider@57.0.9 -> @expo/config@57.0.10 -> @expo/config-plugins@57.0.10 -> xcode@3.0.1 -> uuid@7.0.3
```

### zod

```text
mobile@root -> eslint-config-expo@57.0.2 -> eslint-plugin-react-hooks@7.1.1 -> zod@3.25.76
mobile@root -> expo@57.0.28 -> @expo/cli@57.0.29 -> zod@3.25.76
```

## Operacao, migration e privacidade

[Revisao detalhada e checklists](../../docs/security/alpha-remote-auth-gate-v1.md):
SMTP2GO Free recomendado para aprovacao (sem conta criada), alternativa Resend,
enrollment privado de cinco slots com hook cobrindo Google/email, Google OAuth e
Email Auth com redirects exatos, ownership/RLS, exclusao e tokens residuais,
background preflight e tratamento de dados pessoais.

Migration revisada localmente; somente comentarios de preflight adicionados.
Novo teste consulta owner/search_path/ACL e nega execucao anon/unverified.
Metadados Supabase reais, GoTrue/Storage e comportamento de dois aparelhos continuam
pendentes: nao foram simulados como se fossem evidencia remota. UX de privacidade
agora explica que exclusao nao faz logout instantaneo em outro aparelho.

## Evidencias locais

Arquivos ignorados em `mobile/build/sprint291-*`: audit antes/depois, JSON oficial
GitHub com 15 advisories, cadeias npm explain, export, testes. Export em mobile/dist.
Fontes de cada vulnerabilidade estao vinculadas na tabela. Dependencias/registro
podem mudar; repetir audit antes de qualquer decisao de release futura.

## Validacao

- Mobile: **85 testes passaram**, zero falhas/skips; inclui Auth real SDK com
  transporte simulado, PKCE S256, callback/deep-link, storage seguro, alerts e OS fake.
- Python: **187 testes passaram**, zero falhas/erros/skips em PostgreSQL local
  descartavel. Inclui novo teste SECURITY DEFINER/ACL e lifecycle/RLS existente.
- TypeScript e ESLint: passaram. Export Android local release JS + sourcemap e
  `test:bundle`: passaram, sem DSNs ou metadados internos. Nao e APK assinado.
- Audit posterior: 22 (1 low,16 moderate,5 high), correspondendo a dois advisories
  HIGH distintos remanescentes: decoder runtime e zod tooling, mais propagacao.
- Warnings: Node MODULE_TYPELESS_PACKAGE_JSON e deprecacao Starlette/httpx;
  nao foram instaladas dependencias para silenciar warnings fora do escopo.
- Preflight encontrou texto de permissao iOS com acentos substituidos por `?`;
  tres mensagens pt-BR corrigidas, sem mudar permissoes ou comportamento.
- Introspeccao nativa com chave Maps artificial confirmou package com.cuidadoai.app,
  scheme cuidadoai, iOS fetch/location e textos WhenInUse/Always, Android coarse/fine,
  background e foreground-service/location. POST_NOTIFICATIONS vem do manifest da
  biblioteca expo-notifications; o merge final ainda exige auditoria do futuro APK.
- Uma repeticao da suite com EXPO_PUBLIC_APP_ENV=preview herdado do comando de
  export rejeitou corretamente os endpoints HTTP artificiais de tres testes de
  desenvolvimento (CONFIGURATION). Reexecucao em ambiente unitario limpo:
  85/85. Nenhum guardrail HTTPS foi relaxado para fazer o teste passar.

**Parada para revisao humana.** SMTP, allowlist e validacao GoTrue/Storage continuam
pendentes; nao autorizar Auth externo enquanto o HIGH de URL permanecer no runtime.
