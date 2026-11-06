# Sprint 2.9.1 — gate de Auth remoto

Atualização Sprint 2.9.3: migration de enrollment aplicada remotamente e validada
em catálogo/SQL. O hook foi habilitado no Dashboard por confirmação manual; GoTrue/SMTP/OAuth
não estão aprovados. Ver [estado remoto atual](../../data-pipeline/reports/cellphones_2026_remote_auth_foundation.md).
As seções abaixo preservam a revisão histórica da Sprint 2.9.1.

Revisão local de 05/11/2026. **NO-GO para Auth externo** enquanto houver HIGH no
decoder de URLs do bundle. Nenhum procedimento abaixo foi executado no Dashboard.
Complementa e torna mais específico `alpha-auth-setup-review.md`.

Atualização posterior: a [Sprint 2.9.2](../../data-pipeline/reports/cellphones_2026_sdk58_security_migration.md)
removeu o decoder do export local SDK58 e implementou a candidata de enrollment.
O conteúdo abaixo registra a revisão 2.9.1; configurações remotas continuam pendentes.

## SMTP: decisão proposta, não configurada

O SMTP padrão do Supabase restringe destinatários aos membros da organização:
não atende cinco testers externos. Não convidar testers para a organização como
atalho. [Documentação oficial](https://supabase.com/docs/guides/auth/auth-smtp).

| Opção | Gratuito e SMTP | Entregabilidade e esforço |
| --- | --- | --- |
| SMTP2GO Free — recomendado para aprovação | 1.000/mês, 200/dia, sem cartão; SMTP | Aceita remetente individual verificado; domínio próprio recomendado. Validar entrega real nos provedores dos cinco testers. |
| Resend Free — alternativa com domínio já disponível | SMTP, 100/dia no Free | Exige domínio verificado para o fluxo SMTP; compra de domínio não está autorizada. SPF/DKIM e DMARC devem ser configurados no DNS. |

Fontes: [SMTP2GO Free](https://support.smtp2go.com/hc/en-gb/articles/223087947-Free-Plan),
[preços](https://www.smtp2go.com/pricing/),
[SPF/DKIM/DMARC](https://support.smtp2go.com/hc/en-gb/articles/28543815517209-SPF-DKIM-and-DMARC-Overview),
[Resend SMTP](https://resend.com/docs/send-with-smtp), [Resend Free](https://resend.com/pricing).
Nenhuma opção garante inbox. Remetente individual tem limitações de alinhamento;
não prometer DMARC próprio sem controlar o domínio. Antes de aprovar: confirmar
aceitação do remetente, limites, não contratação de add-ons e custo zero.
Desativar tracking de links/abertura: links Auth são sensíveis e podem ser
consumidos por scanners de email. Credenciais SMTP somente no Supabase Dashboard.

## Enrollment fechado: desenho para próxima aprovação

Usar **Before User Created**, hook PostgreSQL disponível no Free, para negar toda
criação cujo email não esteja convidado, inclusive OAuth Google. Testing do Google
sozinho não restringe email/senha e pode ter exceções para scopes básicos.
[Hook oficial](https://supabase.com/docs/guides/auth/auth-hooks/before-user-created-hook),
[disponibilidade e grants](https://supabase.com/docs/guides/auth/auth-hooks).

- Tabela em schema privado não exposto pela Data API, cinco slots: `slot smallint
  PRIMARY KEY CHECK (slot BETWEEN 1 AND 5)`, email normalizado `lower(trim(email))`
  UNIQUE e enabled. A PK/check limita concorrência a cinco entradas; não usar
  `count(*) < 5` sem serialização. Não remover pontos nem aliases `+` de emails.
- Admin preenche convites fora do Git/chat. Nunca transportar lista ou hashes para
  mobile. Limite significa cinco identidades convidadas; email+Google da mesma
  pessoa devem resultar na identidade aprovada, sem liberar cadastro adicional.
- Hook SECURITY INVOKER, search_path vazio, nomes qualificados; EXECUTE/USAGE e
  SELECT apenas para `supabase_auth_admin`; negar PUBLIC/anon/authenticated.
  Nenhum parâmetro do cliente pode escolher slot ou pular o hook.
- Resposta genérica de rejeição, sem repetir email ou dizer se está convidado.
  Não existe endpoint de consulta da allowlist. Limites de tentativa continuam
  necessários: sucesso de cadastro é um canal observável, não anonimato perfeito.
- Fail closed em erro, email ausente ou hook indisponível. Instalar/validar o hook
  antes de liberar signup; manter signup fechado até lá. Não criar Edge Function
  ou outro serviço para esse mecanismo.
- Hook de criação não revoga contas existentes. Antes de abrir: inventariar
  usuários existentes sem exportar PII e resolver qualquer conta fora dos cinco.
  Complementar autorização de perfil/preferências com vínculo privado ao UUID
  convidado e email confirmado; mudanças de email fora da allowlist devem perder
  esse acesso. Remoção de convite exige revogação de sessões e da autorização,
  não apenas apagar uma linha. A migration atual **ainda não implementa isso**.
- Testes exigidos na futura implementação: email/Google não convidado, sexto
  convite concorrente, normalização, email ausente, erro do hook, conta existente,
  mudança de email, revogação e ausência de leitura da lista por clientes.

## Migration de contas: revisão e condições de liberação

`20261105000100_alpha_accounts.sql` permanece local, sem mudanças de domínio nesta
revisão. Comentários de preflight adicionados; teste de ownership/ACL acrescentado.
`scripts/alpha/review_accounts_preflight.sql` contém somente consultas de metadados,
não executadas remotamente. Não lê emails, tokens nem registros de usuários.

| Controle | Evidência local / condição real |
| --- | --- |
| SECURITY DEFINER | Duas funções herdam o executor da migration. Esperado `postgres` administrativo confiável, nunca anon/authenticated/reader; confirmar owner real e SELECT/DELETE de auth.users antes de aplicar. Não supor superuser no Supabase. |
| search_path | Vazio nas funções; tabelas e auth.uid qualificados, sem SQL dinâmico nem UUID escolhido pelo cliente. |
| EXECUTE | Revogado PUBLIC/anon; authenticated somente verificação e autoexclusão. Trigger sem execução direta dos clientes. Teste de catálogos confirma ACL local. |
| RLS | SELECT/INSERT/UPDATE limitados ao próprio auth.uid e email_confirmed_at; UPDATE não inclui user_id/timestamps. Sem DELETE direto. |
| FK | Perfil/preferências referenciam auth.users PK com ON DELETE CASCADE. Não acoplam risco ou feedback. |
| JWT antigo | auth.uid continua identificando o token; função consulta existência atual e confirmação no banco. Após exclusão, perfil/preferências negados mesmo com subject antigo. |
| Email confirmado | Email/senha precisa confirmação; verificar Google real e linking antes da liberação. Claims de user_metadata não concedem autorização. |
| Enrollment | Ausente nesta migration: desenho acima é gate adicional, não considerar RLS atual uma allowlist. |
| Supabase real | PostgreSQL descartável simula auth.uid; não emula GoTrue, PostgREST, Storage, ownership e ACL da instalação remota. Preflight e lifecycle remoto aguardam aprovação. |

## Exclusão: limites explícitos

Supabase documenta DELETE direto de auth.users, mas um JWT emitido não desaparece
do outro aparelho: validade residual é `max(0, exp - agora)`, conforme TTL real do
projeto, ainda não consultado. Não afirmar logout instantâneo global.
[Exclusão e Storage](https://supabase.com/docs/guides/auth/managing-user-data),
[sessões e JWT](https://supabase.com/docs/guides/auth/sessions).

Expectativa a verificar no schema real: sessões vinculadas ao usuário e refresh
tokens vinculados às sessões deixam de servir para renovação; login da conta
excluída falha. A suíte local prova somente cascades de perfil/preferências, não
remoção de refresh tokens/identities/sessions de GoTrue. Antes de liberar, conferir
as FKs pelo preflight e testar refresh após exclusão em dois aparelhos, sem logs
de tokens. Um novo signup seria uma nova conta e deve passar novamente no hook.

Storage exige cuidado: excluir usuário com objetos de sua propriedade não é um
lifecycle validado aqui. Não há Storage no produto atual; confirmar ausência de
objetos/buckets próprios e proibir uploads enquanto esse desenho vigorar. Se houver
ownership, bloquear a release e definir transferência/remoção via serviço Storage
aprovado. Nunca deletar somente metadados de storage.objects como limpeza.

No aparelho que solicita exclusão, o controller limpa sessão visual e interrompe
monitoramento; isso não é push de logout para outros aparelhos. Um aparelho offline
pode manter sessão em cache e alertas até revalidação/expiração. A consulta de risco
anônima continua disponível independentemente da conta. Sem service role no mobile.

## Checklist manual Google — somente depois dos gates

1. Projeto existente **cuidado-ai**, Google Auth Platform/consent screen: External,
   Testing, branding e contatos reais preenchidos localmente, no máximo cinco test
   users correspondentes aos convidados. Scopes mínimos openid/email/profile.
2. Reusar/criar **OAuth Web application client** neste projeto. Authorized redirect
   URI exato: `https://mfhwvdpowqmhypugaplr.supabase.co/auth/v1/callback`.
   Não cadastrar `cuidadoai://` como redirect do Web Client Google.
3. Supabase Google Provider: Client ID desse Web Client e Secret somente no
   Dashboard, nunca chat/Git/EAS/mobile. Não alterar Maps key, SHA-1 ou package.
4. Supabase URL Configuration: Site URL proposto `cuidadoai://auth/callback` para
   Alpha exclusivamente nativo; Redirect URLs exatamente o mesmo, sem wildcard,
   localhost ou redirects de desenvolvimento. Validar aceite pelo Dashboard e
   fallback de template no aparelho antes de liberar; não inventar site HTTPS.
5. Mobile já usa esse callback e PKCE S256, navegador externo, código de uso único
   e verifier no aparelho. Não habilitar fluxo implicit ou append experimental de
   flow ID. Testar app frio/quente, cancelamento, URL inválida, reuso/expiração e
   retorno em outro aparelho. Custom scheme não prova propriedade exclusiva;
   PKCE reduz interceptação, mas não corrige o advisory do Router.
6. Testar usuário não convidado tanto Google quanto senha contra o hook, não apenas
   contra a tela. Nenhuma configuração foi aplicada nesta sprint.

Fonte: [Google no Supabase](https://supabase.com/docs/guides/auth/social-sign-in/auth-google).

## Checklist manual Email Auth

1. Email provider habilitado, **Confirm email ON**, senha mínima **12**, recovery
   disponível. Manter confirmação de mudança de email; não adicionar edição de email.
2. Configurar SMTP aprovado com TLS e remetente verificado no Dashboard. Testar
   destinatários externos convidados; não usar SMTP padrão para contornar aprovação.
3. Proposta inicial: até 10 emails/hora globais para cinco testers, cooldown mínimo
   de 60s por destinatário para signup/resend/recovery; manter limites de login,
   verificação e refresh padrão, registrar valores efetivos do Dashboard antes de
   ativar. Se painel não suportar o limite pretendido, revisar, não desabilitar.
4. Redirect/Site URL como acima. Templates distintos de confirmação e recuperação
   com mecanismo padrão `{{ .ConfirmationURL }}`, sem tokens em logs, sem tracking
   e sem trocar PKCE por link de access token. Testar encaminhamento e expiração
   configurada; não afirmar TTL não verificado.
5. Reenvio após cooldown, mensagem genérica para conta inexistente/não convidada,
   senha incorreta, link expirado/reutilizado; nunca desligar confirmação.
6. Abrir email no mesmo aparelho/app que iniciou PKCE; em outro aparelho o verifier
   não existe: orientar iniciar novamente, sem copiar tokens. Recovery só permite
   nova senha após sessão de recuperação validada.

Fontes: [limites](https://supabase.com/docs/guides/auth/rate-limits),
[templates](https://supabase.com/docs/guides/auth/auth-email-templates).

## Background e privacidade

Preflight de código/configuração: task global em `alerts/runtime.ts`; foreground
service Android visível; pedidos separados de notification, foreground e background;
iOS WhenInUse/Always e UIBackgroundModes location; OFF por padrão; Balanced; 300m;
60s mínimo entre consultas; cooldown 30min. Coordenada apenas em RAM. Persistência
local: preferências, sessão segura e último aviso reduzido (faixa/categoria/horário/
versão). Sem token de push, H3 ou histórico de movimento. Testes usam OS simulado.

Somente aparelho/build pode provar: permissões mescladas no manifest final, tarefa
após minimizar, entrega de notificação, restrições Redmi/bateria, tela bloqueada,
force-stop, reboot, revogação externa, distância real, consumo de bateria e iOS.
Nenhum EAS Build, APK ou teste físico novo nesta etapa. Não prometer intervalo exato
de 60s: é throttle, não garantia de agendamento do sistema operacional.

Dados pessoais: email e metadata Google permanecem em Auth; app mapeia apenas UUID,
email e confirmação; perfil guarda faixa adulta e CEP de 3 dígitos opcional;
preferências usam UUID/RLS. Não há join de identidade com risk request, feedback,
coordenadas ou H3. Clientes HTTPS de risco/feedback não anexaram token Auth/UUID.
CEP é truncado antes do envio. Não foi adicionado analytics. Metadados técnicos de
rede e tratamento independente do Google Maps continuam sendo limites declarados,
não uma promessa de anonimato absoluto.
