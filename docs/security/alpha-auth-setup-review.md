# Sprint 2.9 — configuração posterior à revisão

Estado posterior na Sprint 2.9.3: migration remota aplicada e reconciliada;
hook habilitado no Dashboard por confirmação manual, fluxos Auth reais pendentes. Seguir
[procedimento atual](alpha-remote-auth-operations-v1.md). O checklist abaixo
registra a preparação original e não autoriza novos builds.

O [gate da Sprint 2.9.1](alpha-remote-auth-gate-v1.md) complementa este checklist:
O [relatório da Sprint 2.9.2](../../data-pipeline/reports/cellphones_2026_sdk58_security_migration.md)
atualiza o gate: decoder ausente no export SDK58 e enrollment implementado apenas
na migration candidata local. Auth/SMTP remotos continuam não configurados e dependem
de revisão humana; nenhuma liberação automática.

Não executar nesta fase. Não enviar senha, DSN, token ou Client Secret no chat.
Supabase Free existente; nenhuma mudança de billing, Cloud Run, secrets ou budget.

1. Revisar migration de contas, RLS e exclusão com o owner apropriado. Aplicação
   remota exige nova aprovação; reconciliar snapshot antes/depois como nas releases.
2. Supabase Dashboard → Authentication → Providers → Email: confirmar emails
   obrigatório, senha mínima 12, recuperação e rate limits. Não desativar confirmação
   para contornar falha de envio. Avaliar captcha/enrollment para apenas cinco adultos.
3. Revisar provedor de envio. O SMTP padrão não é uma solução geral para testers
   externos. Se exigir novo serviço, custo ou credencial privilegiada, parar e
   solicitar autorização específica. Configuração de senha/chaves só no Dashboard.
4. URL Configuration: allowlist exata `cuidadoai://auth/callback`, sem wildcard.
   O SDK usa seu fluxo PKCE padrão; não habilitamos append experimental de flow ID.
   O parser preserva `sb_flow_id` válido caso o provedor passe a fornecê-lo.
   Confirmar templates de email/recuperação encaminhando pelo mecanismo padrão
   de confirmação do Supabase, preservando PKCE. Site URL deverá ser revisada, sem
   apontar para uma página inexistente. Testar expiração e link no mesmo aparelho.
5. Google Cloud → OAuth consent screen: aplicativo em testing, participantes adultos
   autorizados (até cinco). Criar/reusar OAuth client Web para Supabase, com redirect
   `https://mfhwvdpowqmhypugaplr.supabase.co/auth/v1/callback`.
   Esse fluxo browser + Supabase não é o login nativo Google por token Android.
6. Supabase Google Provider: Client ID e Client Secret configurados **somente no
   Dashboard**. Não confundir com chave Maps, package/SHA-1 ou criar outro projeto.
7. Mobile: configurar apenas `EXPO_PUBLIC_SUPABASE_URL` e
   `EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (`sb_publishable_...`) fora do Git.
   API HTTPS Alpha permanece igual. Não usar chave privilegiada ou JWT administrativo.
8. Depois de aprovação separada: um Preview compatível com novos módulos nativos,
   auditoria de package, assinatura, Maps, permissões e bundle antes de instalar.
   O APK 2.8.1 instalado não contém esses módulos; não tentar validar por OTA/Metro.
9. Testar Redmi standalone: signup, confirmação/resend/email incorreto, recuperação,
   nova senha, Google/cancelamento, logout/restauração, perfil, exclusão confirmada;
   negações e permissões separadas; caminhada, cooldown, toque no aviso, OFF,
   revogação, force-stop/reabrir e bateria. Relatórios sem coordenadas ou tokens.
10. Parar para aprovação humana antes de qualquer convite externo. Distribuição,
    cadastro fechado e custos são decisões separadas da implementação local.

Sem novo backend administrativo proposto: a exclusão usa uma função SQL restrita à
própria conta, sob RLS/lifecycle documentados. Se revisão rejeitar esse desenho e
exigir serviço privilegiado, não criar secrets nem publicar antes de aprovação.
