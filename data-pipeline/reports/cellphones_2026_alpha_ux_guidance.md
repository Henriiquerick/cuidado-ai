# Sprint 2.7 — Alpha UX & Guidance

O Preview foi instalado no Redmi em 04/11/2026 às 09:16 BRT, com hash conferido e
abertura confirmada. O usuário concluiu a validação física standalone sem erro
funcional relatado, incluindo dados insuficientes e feedback Sim/Não.

Estado em 04/11/2026: implementação, testes, migração compatível e backend concluídos.
O usuário confirmou DEVICE, assessment e feedback no APK antigo. O único Preview
autorizado foi gerado, auditado e instalado; teste físico concluído. Aguardando
revisão humana antes de qualquer distribuição externa.
Sem testers externos ou commit. Evidências no [relatório de publicação](cellphones_2026_sprint27_backend_release.md)
e na [validação do Preview](cellphones_2026_sprint27_preview_validation.md).

As seções de preparação abaixo registram as decisões antes da publicação; seus
limites de autorização foram atendidos pela aprovação posterior do usuário.

## Base aprovada

O pedido da Sprint 2.7 confirma que a Sprint 2.6 foi validada pelo usuário no Redmi
standalone, sem Metro, API local ou PC: DEVICE, mapa, assessment, detalhes,
privacidade e feedback. Essa confirmação refere-se à versão anterior, não à 2.7.

## Resultado preparado

- Catálogo de orientações `1.0.0`, puro e determinístico, alimentado somente por
  faixa, disponibilidade e confidence de cada escopo da apresentação pública.
- Explicação histórica e duas ou três dicas antes das categorias. Sem nova
  classificação, alteração de limiares, inferência por localização/horário ou IA em runtime.
- Geral baixo explicita a ausência de garantia de segurança; categorias NULL
  continuam indisponíveis; suporte geral não é herdado pelas categorias.
- Detalhes organizados em leitura simples, dados históricos, limitações e
  metodologia. Índices ficam nessa área secundária.
- Feedback Sim/Não com seis opções próprias em cada grupo; somente OTHER é comum.
  Motivo e comentário seguem opcionais. Trocar Sim/Não limpa o motivo anterior.
- Bloqueio síncrono de envio duplicado durante a requisição e após sucesso,
  controles desabilitados e indicação de envio. Confirmação destacada por oito
  segundos, depois confirmação curta permanente sem remover o card.
- Confirmação de recebimento não reenvia automaticamente em falhas. Um timeout
  pode ocorrer depois do servidor receber o envio; uma repetição manual ainda pode
  duplicá-lo, pois não foi adicionado identificador/idempotência ao contrato.
- Privacidade reorganizada visualmente, sem mudança de claims. Mapa, consulta
  DEVICE/DEV, centralização e tratamento de localização preservados.

Regras e matriz: [Orientações Alpha v1](../../docs/product/alpha-guidance-v1.md).

## Compatibilidade do feedback e limite remoto

Após a revisão humana, a proposta incompatível foi substituída por uma fase
temporária legacy + v2. `contracts/feedback.v1.schema.json` aceita legacy nas duas
escolhas e exige coerência de `helpful` para códigos v2. A rota continua
`/v1/feedback`; somente o payload de feedback evolui. Códigos desconhecidos e
pares v2 inválidos recebem 400 antes do writer. O Preview continua emitindo apenas
v2 e agora marca `taxonomy_version: 2`. Comentário e guardrails permanecem iguais.

A função e o CHECK do banco publicado na Sprint 2.6 aceitam apenas códigos antigos.
Por isso foi preparada `20261103000100_feedback_reason_taxonomy.sql`, **não aplicada
remotamente nem adicionada à lista de execução automática do bootstrap existente**.
Foi exercitada apenas no PostgreSQL local, inclusive com commits reais e rollback
operacional posterior em bancos temporários com dados artificiais.

A migração mantém registros históricos e amplia o domínio da coluna para preservar
seus códigos antigos. A função aceita legacy + v2. Todos os CHECKs são plenamente
validados e permitem legacy explicitamente, inclusive combinações da UI anterior.
Nenhuma linha antiga fica incompatível. Coluna de versão nullable mantém o histórico
sem backfill; novos envios recebem versão 1/2. Não há renomeação, reclassificação,
UPDATE/DELETE do histórico ou mudança de grants. O rollback restaura exatamente a
função anterior, mantendo registros v2, coluna e domínio compatíveis.

**Não instalar/publicar o Preview 2.7 contra o backend atual:** seus motivos novos
seriam recusados. A publicação exige autorização específica para a alteração de
feedback no Supabase, registro no ledger existente, imagem backend e Preview EAS.
O pedido proíbe alterar a infraestrutura e exige nova autorização para consumo;
as autorizações anteriores de build foram consumidas. Nada disso foi executado.

Sequência proposta após aprovação: registrar/aplicar somente a migração de feedback
com reconciliação do snapshot antes/depois; publicar backend compatível; smoke de
Sim/Não e pares inválidos; gerar Preview; instalar no Redmi e validar standalone.
O APK antigo continua aceito durante a transição e depois do backend novo.
Motivos null/OTHER permanecem aceitos; não há mapeamento silencioso. O rollback
operacional exige retornar o backend v1 antes da função SQL v1. Depois dele, a
consulta de risco e o feedback do APK antigo continuam; feedback v2 exige reativação.
Detalhes, testes e limites: [compatibilidade e rollback](cellphones_2026_feedback_compatibility.md).

## Validações executadas

- **50 testes mobile passaram**, incluindo matriz de 512 combinações de
  faixa/disponibilidade/confidence, NULL, categorias independentes, baixo geral,
  limite de dicas e ausência de frases proibidas.
- Testes de motivos positivos/negativos, incompatibilidade, comentário opcional,
  bloqueio de toques concorrentes, sucesso e retry manual após falha.
- Renderização dos componentes reais via React Native Web/React DOM já instalados:
  loading sem dica anterior, hierarquia do sucesso parcial, detalhes e estrutura
  acessível do feedback inicial. Nenhuma dependência nova.
- **TypeScript e lint passaram**.
- **179 testes Python passaram, sem skips**, com PostgreSQL local e dados
  artificiais; nenhuma conexão Supabase usada pela suíte. Testes incluem coerência
  schema/backend/HTTP, todas as combinações de motivos, rejeição antes do writer,
  preservação histórica na migração, permissões mínimas, simulações de ambos os
  APKs via HTTP/banco e rollback pós-commit sem perda de registros v1/v2.
- `git diff --check` sem erros de whitespace; avisos de normalização LF/CRLF.

## Limitações e revisão pendente

A ferramenta de revisão visual interrompeu a sessão por não conseguir verificar
a URL atual do navegador com segurança. Não houve contorno do bloqueio nem captura
de tela da nova UX. Existe prévia HTML local em `mobile/build/sprint27-review/`,
ignorada pelo Git e alimentada exclusivamente por dados artificiais. Os testes de
renderização não comprovam layout Android, TalkBack nem texto ampliado no Redmi.

Avisos existentes: Node MODULE_TYPELESS_PACKAGE_JSON e depreciação do adaptador
HTTPX no TestClient. Não houve instalação/upgrade para suprimir esses avisos.
As limitações de detecção de dados pessoais em comentário livre por padrões
permanecem documentadas em [Feedback v1](../../docs/data/feedback-v1.md).

Risk Engine, modelos, índices, snapshot, H3, APIs de consulta, escala, secrets,
budget e serviços remotos não foram alterados. Novo Preview e teste físico são
pendências explícitas. Parar para revisão humana; não abrir para testers.
