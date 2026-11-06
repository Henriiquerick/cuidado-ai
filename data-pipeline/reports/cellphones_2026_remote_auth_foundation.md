# Sprint 2.9.3 — Remote Auth Foundation

Execução em 05/11/2026. **Migration remota concluída; Auth real ainda não liberado.**
Hook habilitado no Dashboard por confirmação manual posterior; grants/RLS foram
revalidados após salvar. Email Auth/callbacks confirmados manualmente; configuração
pública local validada. **Rejeição real GoTrue sem convite e proteção HTTP da Data API
aprovadas**. Próximo gate: SMTP gratuito configurado pelo usuário.
Não houve build, APK, convite real, envio de email ou distribuição externa.

## Preflight e reconciliação

Conexão administrativa existente: Session Pooler, identidade completa do projeto,
TLS verify-full e CA local preservados. Nenhum DSN ou dado de Auth exportado.

- Executor `postgres`; USAGE auth, CREATE public/schema, SELECT/DELETE/REFERENCES/
  TRIGGER em auth.users confirmados. Tabelas Auth pertencem a supabase_auth_admin;
  auth.uid invoker/stable. A conta administrativa não é superuser.
- Roles anon/authenticated/supabase_auth_admin presentes, sem superuser/bypassrls.
  service_role possui bypassrls e não recebe acesso ao schema de enrollment.
- Doze FKs revisadas: identities, sessões, refresh tokens, MFA, OAuth, one-time
  tokens e passkeys. SCIM é dependência nativa com **ON DELETE SET NULL**, não cascade.
  A exclusão de auth.users não implica expurgar eventual recurso SCIM. Nenhum
  registro de Auth, email, token ou identidade foi consultado/exportado no preflight.
- Storage: **zero objetos e zero buckets**. Reconfirmar antes de testar exclusão.
- Histórico das seis migrations anteriores idêntico aos hashes locais.
- Dashboard confirmado manualmente pelo usuário: schemas expostos `graphql_public`
  e `public`; Before User Created/Postgres disponível, seletores schema/function.
  Hook ainda não havia sido salvo. Essa confirmação é evidência manual, não leitura
  automatizada da Management API.

A dependência SCIM foi conferida no
[código oficial do Supabase Auth](https://github.com/supabase/auth/pull/2745/files).
Novos nomes/cascades inesperados fazem o preflight parar; não há allowlist genérica
para qualquer tabela auth.

| Invariante do snapshot | Antes e depois |
| --- | --- |
| snapshot_id | `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2` |
| Estado | completo, ativo; exatamente 1 ativo |
| Células / únicas | 1.475 / 1.475 |
| Soma sample_size | 87.493 |
| contract_version | 1.0.0 |
| model_version | `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296` |
| data_version | `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390` |
| content_sha256 | `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f` |
| parquet_sha256 | `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989` |

Todos os valores do contrato reconciliados, não apenas contagens. Nenhum snapshot
foi recalculado, regenerado ou reativado.

## Migration efetivamente aplicada

Arquivo único: `supabase/migrations/20261105000100_alpha_accounts.sql`.
SHA-256: `da3adf86a1701fd1b2230b16e9dcc6701508ea19cf16095b0cbd51309aa0b344`.
Commit confirmado em **2026-11-05T21:49:50Z**.

O runner específico remove somente o BEGIN/COMMIT externo do arquivo revisado e
usa uma transação psycopg para DDL, verificações e INSERT no ledger privado
`alpha_operations.migration_history`. Não mistura histórico do Supabase CLI.
Lock consultivo e locks de leitura estável protegem reconciliação. Qualquer erro
pré-commit reverte tudo; leitura separada confirmou estado pós-commit.

Migrations históricas não foram alteradas. Os **3 feedbacks preexistentes** tiveram
hash de todas as colunas preservado dentro da transação e após commit/smokes.
Os quatro feedbacks artificiais dos dois smokes foram removidos por marcador
exclusivo; nenhum feedback original sofreu UPDATE/DELETE/reclassificação.

## Grants, RLS e objetos reais

- Três tabelas pertencem a postgres e têm RLS: profiles, notification_preferences,
  alpha_private.enrollments. Todas vazias após instalação e após testes.
- Doze constraints validadas; sete policies e quatro triggers presentes/habilitados.
- Seis funções com owner postgres e search_path vazio. Hook invoker; binder,
  verificação de conta e autoexclusão definer, como no candidato revisado.
- anon não possui acesso às tabelas de conta. authenticated recebe SELECT e
  INSERT/UPDATE restritos a colunas; UPDATE user_id e DELETE direto negados.
- Schema privado, tabela e hook inacessíveis a anon/authenticated/service_role.
- supabase_auth_admin: USAGE privado, SELECT no enrollment e EXECUTE somente no
  hook; sem CREATE/INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER nesse domínio.
- Policy consulta auth.uid + estado atual de conta/enrollment; nada concede acesso
  com base em email alegado por cliente ou valor do Risk Index.
- O usuário confirmou após habilitar o hook que os schemas expostos continuam
  somente public/graphql_public. Grants/RLS revalidados por SQL em
  2026-11-06T02:09:42Z (05/11 no fuso de São Paulo). Probe HTTP posterior confirmou
  schema privado não exposto e acesso anon negado às duas tabelas públicas.

## Testes e limites da evidência

Última suíte Python completa: **201 testes, zero falhas/erros/skips**, incluindo
**11 testes de contas** e **7 testes de operações remotas**. Sem dependências adicionadas.
Após acrescentar diagnóstico de configuração ausente e setup local opcional,
os **10 testes de operações remotas** passaram, sem nova execução integral.
O setup preserva Maps/API, substitui apenas as duas variáveis públicas, recusa
chaves privilegiadas e mantém comportamento idempotente com fixtures artificiais.

Testes novos: wrapper transacional rejeita formatos não revisados; FK desconhecida,
ausente ou alterada falha fechada; normalização do email; ausência de fallback de
prompt sem TTY; convite reserva somente um slot, preserva aliases, não cria conta e
rejeita segunda execução. Probe recusa chave privilegiada/projeto errado e redirects.
RLS/lifecycle/concorrência local continuam aprovados.

Remotamente, 17 verificações SQL passaram: negações reais de acesso privado/hook,
anon sem profiles/preferences, subject ausente sem acesso/autoexclusão; lógica do
hook nega zero convites para payloads email/Google, aceita fixture e nega revogação.
Fixture sintética revertida integralmente; **zero convites e zero usuários criados**.

Limitação importante: postgres não pode SET ROLE supabase_auth_admin no serviço
gerenciado (SQLSTATE 42501). Não ampliamos grants/membership. ACL efetiva foi
verificada em catálogo; execução da lógica do hook ocorreu como postgres. As
negações anon/authenticated/service_role usaram essas roles reais. **Isso não prova
o dispatch GoTrue, OAuth, signup confirmado ou fail-closed interno do GoTrue.**
O probe HTTP posterior comprovou o dispatch GoTrue e a rejeição genérica sem
convite. Cadastro elegível, OAuth e falha interna do GoTrue continuam pendentes.
Falha interna do hook e lifecycle completo passaram no PostgreSQL local, não
no serviço Auth remoto.

## Probe real GoTrue / Data API

Executado em **2026-11-06T02:37:02Z** (05/11 local), com publishable key lida do
arquivo ignorado. Uma única tentativa sintética de signup foi enviada; as tentativas
anteriores pararam na configuração local, sem HTTP. Nenhuma credencial foi impressa.

| Verificação | Resultado |
| --- | --- |
| Provider Email / confirmação exigida | true / true, observados via Auth settings |
| Signup habilitado com enrollment obrigatório | true; hook efetivamente rejeita não convidado |
| Provider Google | false; OAuth não testado |
| anon → profiles / notification_preferences | acesso negado, SQLSTATE 42501 pela Data API |
| Accept-Profile alpha_private | HTTP 406 / PGRST106: schema não exposto |
| Signup sintético sem convite | **HTTP 403 / ALPHA_ENROLLMENT_UNAVAILABLE** |
| Contagem de usuários Auth | inalterada; nenhum usuário criado pelo teste |
| Convites, profiles e preferences | permanecem vazios |
| Feedback original | inalterado |

Nenhum email real enviado, token/session/body bruto armazenado ou leitura de PII.
Reconciliação pós-probe em 02:38:13Z confirmou snapshot idêntico, 1.475 células,
soma 87.493, grants/RLS e histórico de feedback preservados.

Rate limits confirmados manualmente, sem alteração:

| Tipo | Valor |
| --- | --- |
| Envio de emails | 2/h |
| Envio de SMS | 30/h |
| Token refresh | 150 requests/5min |
| Token verification | 30 requests/5min |
| Anonymous users | 30 requests/h |
| Sign-ups / sign-ins | 30 requests/5min |
| Web3 sign-ups / sign-ins | 30 requests/5min |
| Minimum interval per user | 60s |

Não confundir limites com habilitação de providers. Manter limites durante SMTP;
os testes de entrega/resend/recovery deverão respeitar janelas, sem aumentar quota.

Warning existente: depreciação Starlette/httpx no test client. Não houve instalação
ou troca de dependências por esse aviso.

## Smoke de risco e feedback

| Operação | Antes | Depois | Roundtrip depois |
| --- | --- | --- | --- |
| GET /health | 200 ALIVE | 200 ALIVE | 241 ms |
| GET /ready | 200 READY | 200 READY | 390 ms |
| POST risco sintético aprovado | 200 | 200, contrato idêntico | 247 ms |
| POST feedback legacy | 201 RECEIVED | 201 RECEIVED | 268 ms |
| POST feedback v2 | 201 RECEIVED | 201 RECEIVED | 269 ms |

Índices preservados: overall **85,4962**, theft **76,2448**, robbery **52,1760**,
todos MEDIUM. Comparação efetuada com valores completos, sem arredondar. Nenhum
índice representa probabilidade de vitimização. Body da requisição/coordenadas não são gravados
nos logs de teste; relatório contém somente resultado e latência observada.

Cloud Run permanece na revisão `cuidado-ai-alpha-00003-xgp`. Hash do spec, IAM,
política de logs, budget e políticas/versões dos três secrets iguais antes/depois.
Escala **0–1**, 1 CPU, 512 MiB, concorrência 8, timeout 20s; budget **R$ 10**.
Supabase Free preservado; nenhum novo recurso, plano, add-on ou secret criado.
Não houve alteração de API, imagem, H3, Maps, guidance ou presentation policy.
As requisições usam recursos existentes; custo faturado não foi medido nesta etapa.

## Pendências e próxima ação humana

Seguir [procedimento operacional](../../docs/security/alpha-remote-auth-operations-v1.md).

1. **Concluído manualmente:** Before User Created → Postgres → alpha_private →
   before_user_created salvo/habilitado. Grants revalidados. Não houve workaround.
2. **Confirmado manualmente:** Email habilitado, confirm ON, mínimo 12, secure email
   change ON, Site URL e único redirect `cuidadoai://auth/callback`, sem wildcard ou
   localhost. Rate limits recebidos e registrados na tabela acima.
3. **Concluído:** URL e publishable key locais validadas. `.env.local` continua
   ignorado pelo Git. Nenhuma chave privilegiada foi usada no cliente HTTP.
4. SMTP2GO Free exige ação humana com credenciais somente nos painéis. Ainda sem
   envio/recebimento, confirmação, resend, recovery ou link expirado testados.
5. Convite administrativo preparado, **não executado**; no máximo um convite interno
   inicial. Google OAuth e teste browser→app continuam pendentes; não declarar aprovados.
6. Lifecycle real (revogação/email/JWT/exclusão/identities/sessions/refresh tokens)
   ainda pendente; revalidar Storage antes de exclusão. JWT não perde validade
   criptográfica instantaneamente; não prometer logout global imediato.

Probe HTTP GoTrue/Data API em `scripts/alpha/probe_remote_auth.py` aprovado para
rejeição sem convite. O diagnóstico de variáveis ausentes foi refinado; a regra
de validação do projeto não foi relaxada. Só aceita publishable key/projeto correto, não segue
redirects com credenciais nem imprime raw responses. Uma tentativa sintética de
signup exige zero convites e não é repetida automaticamente.

Evidências sanitizadas, ignoradas pelo Git:
`data-pipeline/local/alpha/sprint293/{preflight,migration,sql-validation,smoke-before,smoke-after,final-reconciliation}.json`.
Confirmação do hook + revisão pós-save: `hook-dashboard-confirmation.json` nessa pasta.
Confirmação manual Email/callbacks: `email-dashboard-confirmation.json`.
Revalidação após configuração Email: `email-config-smoke.json`, em 2026-11-06T02:19:47Z
(05/11 local), health/ready/risco HTTP 200 com baseline idêntico. Snapshot completo
ativo 1.475/87.493, feedback original, Cloud Run, IAM, logs, secrets e budget iguais.
Roundtrips observados: health 5.630 ms, ready 553 ms, risco 274 ms. Não se atribui
a latência inicial a uma causa específica sem medição adicional. Nenhuma tentativa
de signup, usuário ou convite real criado.
Resultados posteriores: `public-auth-probe.json`, `signup-negative-attempt.json`,
`post-auth-probe-reconciliation.json` e `rate-limits-manual.json` na mesma pasta.
Log local da suíte: `data-pipeline/local/sprint293-python-tests.log`.
Nenhum commit, Cloud Build, EAS Build, APK ou tester externo nesta etapa.
