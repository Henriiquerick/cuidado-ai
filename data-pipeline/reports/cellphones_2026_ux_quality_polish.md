# Sprint 2.9.3A — UX & Quality Polish

Revisão local concluída em 06/11/2026. Aguardando revisão humana. Nenhum APK ou publicação.

## Resultado e antes/depois

| Área | Antes | Agora |
|---|---|---|
| Hero | Título histórico comprido, com quebra ruim em fonte ampliada | Faixa em destaque, subtítulo histórico e período; mesma faixa e mesma descrição acessível |
| Guidance | Recomendações completas competiam com a leitura rápida | Até duas ações curtas com ícones; “Ver mais orientações” preserva todas as recomendações completas |
| Explicação | Misturada às orientações | “Entenda esta avaliação” inicialmente recolhido, depois das categorias; explicação, limitação e fundamentos completos |
| Categorias | Menor espaço disponível por card | Base de 180 dp com quebra de linha: empilham quando necessário |
| Loading | Área variável e spinner redundante para acessibilidade | Altura mínima de 132 dp, estado ocupado e spinner decorativo; sem skeleton artificial |
| Feedback enviado | Pergunta permanecia junto à confirmação | Confirmação compacta, sem pergunta e sem controles de envio |
| Privacidade | Todos os parágrafos abertos | Oito seções com resumo, ícone e disclosure; todos os parágrafos preservados literalmente |
| Conta | Borda de campo discreta e link pequeno | Borda com contraste de controle, altura mínima compartilhada e link de privacidade com área ampliada |

Fluxo de leitura: hero → orientações → furto/roubo → explicação → detalhes → feedback → privacidade. As datas exatas continuam nos detalhes; o período resumido permanece no hero. A ressalva histórica continua visível, inclusive com disclosures recolhidos. NULL permanece indisponibilidade, sem conversão para zero ou faixa baixa.

## Arquivos desta sprint

- `mobile/src/app/index.tsx`: copy de apresentação, rótulo de nova tentativa e reinicialização dos disclosures ao receber outra avaliação.
- `mobile/src/app/account.tsx`: somente estilo do link Privacidade.
- `mobile/src/app/privacy.tsx`: organização visual das oito seções, sem alteração dos parágrafos.
- `mobile/src/components/risk-panel.tsx`: hierarquia, hero, disclosure, loading, categorias e memoização.
- `mobile/src/components/guidance-panel.tsx`: apresentação resumida/expandida, sem modificar seleção.
- `mobile/src/components/disclosure.tsx` e `privacy-card.tsx`: componentes visuais reutilizáveis com estado de expansão local.
- `mobile/src/components/action-button.tsx`, `account-ui.tsx`, `feedback-form.tsx`: toque, contraste, leitura acessível e confirmação compacta.
- `mobile/src/design/tokens.ts`, `quick-guidance.ts`, `query-copy.ts`: dimensões e textos de apresentação.
- `mobile/scripts/render-ui.cjs`, `preview-polish.cjs`: renderização local com providers artificiais, bloqueio de imports de serviços e galeria.
- `mobile/tests/guidance.test.ts`, `design.test.ts`, `ux-polish.test.ts`: regressão de apresentação, contraste e acessibilidade.

O repositório já continha alterações das sprints anteriores. Esta lista não atribui essas alterações preexistentes à Sprint 2.9.3A.

## Galeria e evidências locais

Gerar novamente, a partir de `mobile/`: `node scripts/preview-polish.cjs`.

- [Índice da galeria](../../mobile/build/ux-polish/index.html).
- Galerias de 320, 393 e 600 px; variante de 320 px com fonte/entrelinha ampliadas 1,4×.
- 21 estados artificiais: início, loading, cinco faixas, parcial, sem suporte, offline, erro, guidance expandido, feedback inicial/Sim/Não/enviado, alerts OFF/ON, conta, perfil e privacidade.
- [Home 393 px](../../mobile/build/ux-polish/home-393.png).
- [Home 320 px com fonte ampliada](../../mobile/build/ux-polish/home-320-large.png).
- Galeria anterior preservada em `data-pipeline/local/sprint293a/before.html`.

Os HTMLs usam os componentes reais via React Native Web, sem `.env`, API, login, localização ou dados reais. Providers de conta/alertas são fixtures. Controles da galeria são estáticos; estados expandidos também são testados por renderização controlada. Assets e evidências permanecem ignorados pelo Git.

Screenshots são de conteúdo com largura fixa dentro de um canvas maior do Chrome headless, não de um Redmi. O primeiro render estreito apresentou corte causado pela largura mínima da janela headless; a captura final usa canvas de 800 px e conteúdo de 320/393 px. A revisão com fonte ampliada encontrou e corrigiu a quebra do título histórico, sem reduzir a fonte do usuário.

## Acessibilidade, responsividade e movimento

- Botões e disclosures usam alvo mínimo de 50 dp, labels e estados de expansão/seleção/ocupado. Alturas são mínimas, não fixas; textos podem quebrar.
- Ícones mantêm o conjunto existente e acompanham texto; nenhuma informação crítica depende apenas da cor.
- Guidance recolhido não anuncia parágrafos ocultos. O painel inteiro deixou de ser uma região viva; loading/erros continuam anunciáveis. Spinners decorativos ficam ocultos da árvore acessível.
- Contrastes de texto verificados a pelo menos 4,5:1 nos pares relevantes, inclusive estado pressionado; borda de campo/controle a pelo menos 3:1. Estados desabilitados conservam seu tratamento anterior.
- Categorias empilham em larguras pequenas; largura intermediária admite duas colunas. Fonte ampliada aumenta a altura do conteúdo, sem limitar linhas.
- SafeAreaView, scroll e `keyboardShouldPersistTaps` existentes preservados. Não alterado o tratamento de gestos do mapa. Teclado Android, foco TalkBack, barras do sistema e toque real ainda precisam de validação física; SSR não os comprova.
- Nenhuma animação nova. Pressionado usa alteração de superfície, sem reduzir contraste por opacidade. O tratamento de redução de movimento da câmera foi preservado.

## Erros, indisponibilidade e interação

| Estado auditado | Tratamento |
|---|---|
| Offline / serviço indisponível / timeout | Mensagem humana com tentativa posterior/verificação da conexão; sem status HTTP ou stack; CTA de nova tentativa usa o fluxo existente |
| Permissão negada | Copy orienta conferir permissões do app no sistema; remove referência ao ponto DEV da mensagem para o usuário |
| Localização indisponível | Mensagem existente de tentar novamente preservada |
| Resposta inválida | “Não conseguimos apresentar esta avaliação agora” |
| Mapa demorando | Aviso e recarregamento existentes preservados; consulta continua disponível |
| Dados insuficientes / célula não observada | Superfície neutra e texto explícito; não equivalem a ausência de ocorrências |
| Feedback inválido / envio incerto | Validação e aviso existentes preservados, inclusive possibilidade de recebimento anterior; sem mudança de payload |
| Permissão de alertas revogada | Estado, aviso e controles existentes preservados; nenhuma mudança no monitoramento |

O adaptador `queryCopy` muda somente apresentação de mensagens conhecidas. Classificação de erros, pedidos, permissões, cancelamento e fluxo DEV/DEVICE permanecem iguais. Durante nova consulta, resultado anterior continua identificado como anterior até a conclusão.

## Performance, tokens e dívida técnica

`RiskPanel` recebe estado, detalhes e callback estáveis durante movimentação da câmera; `memo` evita reconstruir a árvore da avaliação nesses updates. Não houve profiling em aparelho nem alegação de ganho percentual. A chave por revisão reinicia os disclosures apenas ao trocar a avaliação.

Extraídos apenas componentes visuais. Tokens existentes de cor, tipografia, espaçamento e raio foram reutilizados; adicionadas dimensões nomeadas para categoria/loading. Não foi espalhado useMemo/useCallback. Nenhum fallback ou código aparentemente legado foi removido sem evidência de inutilidade.

## Testes executados

| Verificação local | Resultado |
|---|---|
| `npm test` | **100/100 aprovados** |
| `npm run typecheck` | Aprovado |
| `npm run lint` com Expo offline e sem dotenv | Aprovado |
| Python unittest discovery | **204 descobertos: 156 aprovados, 48 ignorados**, zero falhas |
| Export Android local, offline, sem dotenv | Aprovado; somente bundle, não APK |
| `npm run test:bundle` sobre export JS atual | Aprovado: 2 assets, sem marcadores de credencial de banco/metadados internos verificados pelo gate |
| `npm run test:runtime-dependencies` | Aprovado: sourcemap JS de 1.869 fontes, nenhum pacote proibido detectado |
| Comparação dos arquivos protegidos | **124 hashes idênticos** ao início da sprint |
| Comparação dos parágrafos de privacidade | **8/8 seções idênticas** ao conteúdo inicial |

Primeiro export produziu Hermes bytecode; o gate existente `test:bundle` exige JavaScript e recusou esse formato. Reexportado localmente com `--no-bytecode` para executar o gate sem mudar o script de segurança ou dependências. A auditoria do sourcemap Hermes também passou. Nenhum arquivo de configuração de build foi alterado.

Os 48 testes de banco foram ignorados pelo gate existente, deixando `RISK_TEST_ADMIN_DSN` ausente somente no processo de teste: eles aplicariam migrations em bancos de teste, proibido pelo escopo desta sprint. O teste de integração com API real **não foi executado**, pela proibição de chamadas remotas. Não houve reconfiguração de variáveis persistidas ou do banco. Logs locais: `data-pipeline/local/sprint293a/`.

Novos testes cobrem disclosure recolhido/expandido, duas ações resumidas e recomendações completas, privacidade resumida/expandida, copy humana, loading ocupado, ausência de anúncio duplicado, alvos e hipóteses de fonte. Testes existentes continuam cobrindo cinco faixas, partial/NULL, feedback inicial/selecionado/sucesso/erro, recenter e domínio.

## Critério de cinco segundos e limites

Revisão heurística, não estudo de usabilidade: nas cinco faixas, o nome da faixa, natureza histórica e primeiras ações têm hierarquia explícita; os botões de explicação/detalhes têm nomes claros. Em 320 px com fonte ampliada é necessário rolar mais para alcançar os detalhes; isso foi preferido a reduzir fonte ou cortar texto.

Sugestões não implementadas: animações de expansão, skeleton, reorganização funcional de navegação, alterações de mapa, autenticação ou alertas. Próxima revisão física deve conferir TalkBack, teclado no comentário, fonte ampliada nativa e preservação de foco ao expandir/recolher. Não há aprovação física inferida desta galeria.

## Preservação e ponto de parada

Auth, Supabase, SMTP, infraestrutura, Risk Engine, H3, snapshot, índices, thresholds, contratos, taxonomy, regras de guidance, alertas/300 m/60 s/cooldown, dependências, SDK e `.env.local` **não foram alterados nesta sprint**. Nenhuma chamada a serviços remotos, migration, usuário, convite, APK, EAS, Cloud Build, deploy ou commit. A Sprint 2.9.3 de Auth continua pausada. Parar para revisão humana.
