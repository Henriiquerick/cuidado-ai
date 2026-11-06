# Enrollment fechado — candidata local da Sprint 2.9.2

Atualização Sprint 2.9.3: esta candidata foi aplicada remotamente em 05/11/2026.
Hook no Dashboard habilitado por confirmação manual; fluxos Auth reais pendentes; ver
[relatório remoto](../../data-pipeline/reports/cellphones_2026_remote_auth_foundation.md)
e [próximas etapas](alpha-remote-auth-operations-v1.md). O texto abaixo registra o
desenho e a evidência local originalmente revisados.

Implementação local em `supabase/migrations/20261105000100_alpha_accounts.sql`.
Nenhuma migration, convite, usuário ou configuração foi aplicada remotamente.
Esta candidata substitui o desenho pendente da Sprint 2.9.1; não declara Auth liberado.

## Modelo e permissões

- `alpha_private.enrollments`: cinco slots possíveis (PK e CHECK 1–5), email
  normalizado único, enabled e UUID vinculado opcional. Normalização é lower/trim
  de espaços externos, sem retirar pontos ou aliases `+`. Emails inválidos são
  rejeitados. A tabela nasce vazia; nenhum email real está no código ou no bundle.
- Schema privado fora dos exposed schemas da Data API. PUBLIC, anon e authenticated
  não possuem USAGE nem acesso à tabela/hook; service_role também recebe REVOKE
  explícito nesse schema. RLS adicional na tabela permite
  SELECT somente a `supabase_auth_admin`. Essa role não recebe INSERT/UPDATE/DELETE.
  O owner administrativo confiável gerencia convites; nenhuma função pública faz isso.
- O limite físico de cinco slots não depende de contagem sujeita a corrida. UUID
  UNIQUE impede uma conta ocupar dois convites. Admin também está sujeito à PK/CHECK;
  privilegio de superuser capaz de alterar schema não é uma ameaça contida por RLS.

## Criação e concorrência

`alpha_private.before_user_created(event jsonb)` é SECURITY INVOKER com search_path
vazio e EXECUTE apenas para `supabase_auth_admin`. Usa o payload documentado:
`user.email`, `user.app_metadata.provider` e `user.is_anonymous`. A conta ainda não
existe em auth.users nesse momento. Email e Google obedecem à mesma regra; outro
provider, anonimato, payload inválido, email ausente, convite desabilitado ou já
vinculado são negados. Falhas de banco propagam erro e nunca permitem cadastro.

Permissão retorna `{}`; rejeição retorna código HTTP 403 e mensagem genérica
`ALPHA_ENROLLMENT_UNAVAILABLE`, sem indicar qual email está convidado. Não há
endpoint para consultar a lista. Sucesso de cadastro ainda é observável, portanto
rate limits e controle de convites continuam necessários.

Fonte do protocolo: [Before User Created](https://supabase.com/docs/guides/auth/auth-hooks/before-user-created-hook).
Privilégios seguem o [modelo oficial de hooks SQL](https://supabase.com/docs/guides/auth/auth-hooks).

Um trigger AFTER INSERT em auth.users vincula atomicamente o UUID novo ao slot
habilitado e ainda livre. A cláusula UPDATE e o bloqueio de linha impedem duas
criações concorrentes de consumir o mesmo convite; a criação perdedora é revertida.
O trigger também rejeita criação sem convite caso o hook esteja ausente: defesa
adicional, não autorização para omitir a configuração do hook.

O binder é SECURITY DEFINER, com owner administrativo, search_path vazio, SQL
qualificado e sem EXECUTE para roles de aplicação/Auth. Executa somente pelo
trigger, sem parâmetro de UUID controlado via RPC. A FK já encontra o auth.users
inserido na mesma transação; erro reverte usuário e vínculo. Essa escolha precisa
de revisão de ownership e integração GoTrue real antes da publicação. Não é um
novo endpoint administrativo nem permite que o mobile reserve convites.

## Conta existente, mudança de email e revogação

RLS de profiles/preferences chama `alpha_verified_account`, que consulta **estado
atual no banco**: auth.uid existente, email confirmado, convite enabled, UUID igual
e email atual normalizado igual ao convidado. Claims de email/user_metadata não
concedem acesso. JWT antigo não mantém acesso depois da revogação ou troca de email.

Uma conta preexistente não é automaticamente vinculada só porque o email aparece
na lista. Admin precisa revisar e vincular explicitamente o UUID. Trocar email
para o email de outro convite também não funciona: o UUID vinculado deve coincidir.
Desabilitar ou remover convite bloqueia profile/preferences na próxima operação
de banco. Não apaga perfil, não revoga JWT por mágica e não interrompe imediatamente
um aparelho offline; revogar sessões reais continua sendo procedimento separado.

Autoexclusão requer auth.uid confirmado existente e texto EXCLUIR, mas não convite
ativo: conta revogada não deve ficar impedida de excluir seus dados. Cascades apagam
perfil/preferências; convite conserva email/enabled e perde apenas user_id por
ON DELETE SET NULL. Convite habilitado permite recadastro posterior do mesmo email;
se a intenção for encerrar o acesso, admin deve desabilitá-lo. Nenhum histórico de
movimento, risco ou feedback é associado ou removido nessa operação.

## Gate remoto futuro — não executado

1. Revisar owner das três funções SECURITY DEFINER e privilégios reais em auth.users.
2. Garantir que `alpha_private` não seja exposto. Aplicar migration somente após
   aprovação; inserir convites reais fora de logs/Git/chat.
3. Revisar usuários já existentes e bindings antes de habilitar signup.
4. Configurar hook PostgreSQL Before User Created apontando para
   `pg-functions://postgres/alpha_private/before_user_created`. Confirmar que o
   Dashboard aceita schema privado; não mover tabela para public como contorno.
5. Testar email/Google e identity linking no GoTrue real, erro do hook, criação
   concorrente, conta prévia, confirmação, mudança de email, revogação e exclusão.
6. Manter gates SMTP, dependências runtime e testes físicos anteriores. Os testes
   locais não emulam GoTrue, assinatura JWT, callbacks OAuth, Storage ou sessões.

## Evidência local

`test_alpha_accounts.py` executa a migration real em PostgreSQL descartável local,
com roles exclusivas e auth.uid simulado. Abrange cinco slots, normalização/unique,
email e Google, entrada inválida, falha de leitura, grants, binder, concorrência,
usuário existente, email alterado, revogação com subject antigo, autoexclusão,
cascades e preservação da separação dos dados pessoais.

Resultado local: **10 testes passaram**, zero falhas/skips, em 05/11/2026.
Log sanitizado ignorado: `data-pipeline/local/sprint292-enrollment-tests.log`.
