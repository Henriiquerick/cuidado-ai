# Sprint 2.8 — Visual Identity & Alpha Polish

Atualização: a revisão local foi aprovada para UM Preview físico. Acompanhar o
[relatório do build e instalação](cellphones_2026_sprint28_preview_validation.md).
As verificações abaixo registram a entrega local anterior à autorização.

Estado em 04/11/2026: implementação local concluída e testes aprovados. **Aguardando
revisão humana antes de EAS Build ou Closed Alpha.** Não houve commit, publicação,
OTA, instalação de dependências ou alteração do APK 2.7 instalado no Redmi.

## Mudanças e estados para revisão

| Estado | Apresentação |
| --- | --- |
| Início | Marca petróleo com detalhe ciano, mapa em moldura branca, CTA de localização e convite curto para consultar |
| Loading | Indicador discreto e Consultando sua região…; cancelar continua disponível |
| Muito baixa | Azul informativo, uma barra sólida, faixa histórica explícita; guidance mantém ressalva de ausência de garantia |
| Baixa | Teal, duas barras sólidas e faixa por extenso |
| Moderada | Âmbar, três barras sólidas |
| Alta | Coral, quatro barras sólidas; hero com período histórico resumido |
| Muito alta | Coral profundo, cinco barras sólidas; nenhum alerta de perigo pessoal |
| Parcial | Cada categoria mantém sua própria faixa ou Dados insuficientes, sem herdar suporte do geral |
| Sem suporte | Ícone informativo, superfície neutra; NULL permanece indisponível |
| Sem registros | Mensagem de dados insuficientes para avaliar a região; não é rotulada como erro ou segurança |
| Offline | Mensagem de nova tentativa; sem reapresentar assessment anterior |
| Guidance | Bloco teal, bússola, até três recomendações numeradas; mesmas regras e textos |
| Feedback inicial | Somente convite, Sim/Não e indicação de opcionalidade |
| Feedback escolhido | Motivos positivos ou negativos e seleção com check; comentário aberto por ação explícita |
| Feedback recebido | Confirmação verde discreta com check, formulário recolhido |
| Privacidade | Cinco seções com ícones, parágrafos curtos e conteúdo anterior preservado |

Galeria local: `mobile/build/visual-review/index.html`, ignorada pelo Git.
Regerar com `node scripts/preview-identity.cjs` dentro de `mobile`. Contém dados
artificiais e não faz consultas nem envios. Referência detalhada de tokens e
decisões: [Identidade visual v1](../../docs/product/visual-identity-v1.md).

## Componentes e arquivos

- Novos: `design/tokens.ts`, `design/period-label.ts`, `brand-icon.tsx`,
  `concentration-mark.tsx`, `feedback-form.tsx`.
- Atualizados: `app/index.tsx`, `app/privacy.tsx`, `action-button.tsx`,
  `risk-panel.tsx`, `guidance-panel.tsx`, `feedback-panel.tsx`, `alpha-onboarding.tsx`,
  `region-map.tsx` e `region-map.web.tsx`.
- Apoio local: `scripts/render-ui.cjs`, `scripts/preview-identity.cjs`.
- Testes: `design.test.ts`, `ui-render.test.ts`, `experience.test.ts`,
  `feedback.test.ts`.

## Verificação

- **56 testes mobile aprovados**, zero falhas/skips.
- **182 testes Python aprovados**, zero falhas/skips.
- TypeScript estrito e lint aprovados.
- Exportação JavaScript Android local concluída (sem EAS/Gradle/APK) e auditoria
  `npm run test:bundle` aprovada: sem credenciais de banco ou metadados internos
  espaciais/modelo. Ícones/fontes locais resolveram no Metro.
- Componentes renderizados: cinco faixas, NULL, parcial, loading sem guidance
  antigo, feedback progressivo, seleção, campo recolhido/aberto, envio bloqueado,
  confirmação, erro e labels acessíveis.
- Testes de contraste dos tokens de texto ≥ 4,5:1; período resumido determinístico,
  incluindo mudança de ano. Testes anteriores de limiares, guidance, cancelamento,
  contrato e taxonomia preservados.
- A primeira execução de banco foi recusada pela revisão automática por não
  comprovar destino local. Após inspeção sanitizada das DSNs, a suíte rodou com
  bloqueio explícito a hosts remotos e banco base temporário exclusivo; não acessou
  Supabase nem alterou `cuidado_ai_dev`.

Warnings: Node MODULE_TYPELESS_PACKAGE_JSON e avisos de dependências existentes
na suíte Python, sem upgrade. O navegador automatizado estava indisponível:
**não foram obtidos screenshots nem concluída revisão visual em Android**.
SSR verifica estrutura/conteúdo, não substitui TalkBack, fonte ampliada ou inspeção
visual. A galeria e esta descrição são a entrega para revisão anterior ao build.

## Preservação e próximo limite

Risk Engine, scores, H3, snapshot, API, Cloud Run, Supabase, secrets, budget,
configuração Maps, taxonomia, catálogo/regras de guidance e thresholds não foram
alterados. Mudanças no mapa são de estilo; a semântica de localização é a mesma.

Nenhum EAS Build ou Cloud Build executado. Nenhum tester externo incluído.
Parar para revisão humana da identidade visual. Um próximo build depende de nova
autorização explícita; o teste físico aprovado da Sprint 2.7 não aprova o visual 2.8.
