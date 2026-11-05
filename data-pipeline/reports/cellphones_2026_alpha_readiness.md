# Sprint 2.9 — Alpha Readiness: implementação local

Data: 05/11/2026. **Fases 1–2: implementação e relatório para revisão humana.**
Não é uma liberação do Closed Alpha. Sem migrations remotas, configuração de Auth
remota, EAS, Cloud Build, instalação, convites ou commit nesta sprint.

## Arquitetura entregue

| Camada | Responsabilidade |
| --- | --- |
| mobile/src/account/ | Auth controller/adapter, PKCE, storage seguro, perfil minimizado |
| mobile/src/alerts/policy.ts | Decisão explicável, suporte por categoria, cooldown |
| mobile/src/alerts/monitor.ts | Distância/throttle, concorrência, cancelamento e posição volátil |
| mobile/src/alerts/runtime.ts | Task Expo global, permissões e notificações locais |
| mobile/src/app/account.tsx e auth/callback.tsx | Cadastro, confirmação, recuperação, login, perfil e exclusão |
| mobile/src/app/alerts.tsx e alert-context.tsx | Opt-in, desligamento, permissões e contexto do aviso |
| Home/GuidancePanel/Privacy | Estado → ação → detalhes; disclosure progressivo e copy atualizada |

[Especificação detalhada](../../docs/product/alpha-accounts-alerts-v1.md) e
[etapas remotas futuras](../../docs/security/alpha-auth-setup-review.md).

Consulta manual continua disponível sem conta. Perfil confirmado/adulto é exigido
para alertas. Separação de identidade mantida: nem consulta de risco nem feedback
recebem token Auth/user_id/email/faixa etária/CEP. A sessão visual da Sprint 2.8.1
continua volátil; logout/troca de conta limpa consulta/câmera/feedback em memória.

## Migration proposta

Arquivo: [20261105000100_alpha_accounts.sql](../../supabase/migrations/20261105000100_alpha_accounts.sql).

- `profiles`: FK auth.users.id, age_range adulto, prefixo CEP de **3 dígitos** opcional,
  timestamps. Sem email duplicado, senha, token, endereço ou localização.
- `notification_preferences`: somente user_id, quatro booleanos e timestamps.
  Monitoring/notifications default false. As preferências da conta não iniciam
  automaticamente serviço em outro aparelho; o opt-in local é obrigatório.
- RLS: própria linha + conta confirmada existente. Grants por coluna impedem
  alteração de user_id/timestamps; anônimo sem acesso. Sem DELETE genérico.
- Exclusão explícita pela função restrita `delete_my_alpha_account('EXCLUIR')`,
  SECURITY DEFINER, search_path vazio e subject exclusivamente auth.uid().
  Cascade profile/preferences; feedback e risco não são tocados. Não requer
  introduzir chave administrativa no runtime/mobile.
- Testada somente em PostgreSQL local descartável, com auth.uid/users artificiais.
  Antes do deploy, revisar ownership, grants e dependências reais do Auth Supabase.
  Não executar rollback destrutivo automaticamente.

## Auth e Google

Email/senha: cadastro → confirmação dedicada → perfil → Home. Resend, correção de
email não confirmado, recuperação/redefinição, logout e sessão restaurada incluídos.
Senhas novas 12–128 caracteres. Mensagens de cadastro/recuperação não confirmam
existência de conta. O servidor deverá exigir confirmação e política de senha.

Google: browser de autenticação do sistema, Supabase OAuth, PKCE S256 e retorno
`cuidadoai://auth/callback`. Provider secret fica fora do app. Expo Crypto fornece
RNG nativo/SHA-256: o app falha fechado se faltar suporte, em vez de recorrer a
PKCE plain. Código e flow ID opcional são validados; não habilitamos extensões
experimentais do SDK. Router recebe só a rota, sem parâmetros de autenticação.

Sessão em SecureStore segmentado, sem AsyncStorage para tokens. Código de verificação
do PKCE e sessão não são logados. Link de email deve ser iniciado/aberto no mesmo
aparelho. Login Google real e entrega de emails **não testados remotamente**.

## Permissões e monitoramento

Opt-in explícito depois da consulta manual e de uma explicação. Solicitação em
ordem: notificações, localização foreground, localização background. Se negar,
o app permanece manual. Permissões não são pedidas na abertura.

- Android: coarse/fine, background location, foreground service/location;
  notificações usam POST_NOTIFICATIONS pelo módulo nativo no Android aplicável.
  Serviço visível, com caminho de desligamento na copy e sem polling JS de GPS.
- iOS: mensagens WhenInUse/AlwaysAndWhenInUse, background mode location; o conjunto
  Expo também declara fetch, sem registrar rotina de background fetch própria.
  Permissão de avisos solicitada separadamente; sem push remoto.
- Config introspect manteve `com.cuidadoai.app` e scheme `cuidadoai`. Não foi
  gerado projeto Android/iOS manualmente ou novo APK.
- Política 1.0.0: 300 m, mínimo 60 s, Balanced, posição com precisão ≤150 m e
  idade ≤120 s, timeout 15 s, cooldown 30 min. Só o último ponto do batch é usado.
- Um único ponto e horário de consulta ficam em RAM, sem histórico. Processo novo
  aguarda 60 s antes da primeira consulta; não persiste timestamp de consulta.
- Estado persistido de antispam: última faixa/categoria/timestamp/versão. Preferências
  são booleanos. Não há coordenadas, H3, device ID ou trajetos em tabelas/storage.
- OFF/logout cancela chamada em andamento e para tarefa; callback atrasado não
  notifica. Revogação é verificada na task e retorno ao foreground. Não reativa
  sozinho uma tarefa que parou; o usuário precisa ativar novamente.

## Notificações

Somente resultados disponíveis com faixa HIGH/VERY_HIGH e suporte MEDIUM podem
notificar. Categoria suportada furto/roubo/ambos tem copy específica; indisponível
não é inferida por overall. Uma mensagem combinada evita duplicação.

Faixa equivalente e mudança de categoria respeitam cooldown. Escalada HIGH →
VERY_HIGH na mesma categoria pode antecipar aviso. Baixa/moderada/sem dados são
silenciosas. Som, vibração e badges desativados; foreground SDK57 configurado.
Toque abre contexto informativo sem recuperar/coletar localização automaticamente.

Não é previsão individual. Não há push service, token de push, score novo ou
modificação de índices. Cooldown reservado antes da entrega evita bursts em falha;
um erro do OS pode perder um aviso, limitação aceita e documentada.

## UX e privacidade

Home mantém faixa em destaque, até duas recomendações curtas, categorias e
explicação recolhida. Ressalvas estatísticas e guidance completo continuam acessíveis.
Conta é acesso discreto; alertas têm status textual e controles explícitos de OFF.

Privacy agora explica conta, metadados OAuth, localização manual/background,
armazenamento seguro, preferências, avisos locais e como desligar. A afirmação
anterior “somente consulta pontual” foi substituída porque não descreve a nova
feature. O OS pode manter notificações/buffers temporários próprios; não existe
histórico de trajeto da aplicação ou tela administrativa de deslocamento.

## Dependências necessárias adicionadas

Via `expo install`, mantendo Expo ~57.0.28:

- @supabase/supabase-js ^2.119.0;
- react-native-url-polyfill ^4.0.0;
- expo-task-manager ~57.0.21;
- expo-notifications ~57.0.24;
- expo-secure-store ~57.0.4;
- expo-crypto ~57.0.4.

expo-location, expo-web-browser e expo-linking já existiam. Nenhum framework novo,
nenhuma migração para SDK58, nenhum serviço novo provisionado.

## Validação local

| Verificação | Resultado |
| --- | --- |
| Mobile completo | 85 testes, 85 passaram, zero skips |
| Python completo | 186 testes, 186 passaram, zero skips |
| TypeScript estrito | passou |
| ESLint | passou |
| Exportação Android JS local | passou, 3,2 MB; não é APK |
| Auditoria do bundle | passou: sem credenciais DB, SSP ou metadados internos do risco |
| Introspecção da configuração nativa | package/scheme/permissões conferidos |

Auth testado com controller/ports artificiais e SDK real com fetch simulado,
incluindo S256/redirect, confirmação, senha incorreta, duplicidade, recuperação,
logout, exclusão, cancelamento Google e storage segmentado. Nunca chamou Auth remoto.

Testes nativos usam adapter real com respostas artificiais do sistema: OFF inicial,
ordem de permissões, negativa, foreground-only, background, revogação, preferências
sem ativação implícita e handler silencioso. Domínio cobre distância, throttle,
cooldown, suporte/categorias, posição obsoleta/imprecisa, offline e cancelamento.

RLS executado de verdade no PostgreSQL localhost, em bancos aleatórios criados e
removidos: A acessa A, não B; anônimo não lê; não altera user_id; conta não confirmada
não grava; defaults/constraints; exclusão própria/cascata e JWT antigo sem perfil.
Dados de Auth são fixtures, não uma instalação local completa do Supabase Auth.

Evidências ignoradas: `mobile/build/sprint29-*.log/json`, export em `mobile/dist/`,
`data-pipeline/local/sprint29-python-tests.log`. Export usa configuração Supabase
artificial; nenhuma chave real foi necessária nesta fase.

## Warnings e limites antes do Alpha

1. npm audit: **27 avisos** (2 low, 19 moderate, 6 high), zero critical. Principais
   cadeias high: expo-router → query-string/decode-uri-component; @expo/cli →
   node-forge/zod. Não classificar tudo como tooling: Router participa do runtime.
   Guard de native intent reduz superfície dos parâmetros de links, mas não equivale
   a corrigir as dependências. Revisão de patches compatíveis é pendência antes de
   liberar Auth externo. `npm audit fix --force` sugeriu mudanças de major, não aplicado.
2. Avisos anteriores MODULE_TYPELESS_PACKAGE_JSON, Starlette/httpx e normalização
   LF/CRLF permanecem; não afetam resultados. npm também avisou sobre script de
   instalação unrs-resolver não aprovado; lint/export passaram sem liberar script.
3. SMTP padrão Supabase é restrito e não garante envio aos testers. Não configurar
   provedor, credencial ou custo novo sem aprovação. Google consent/provider e
   redirects também aguardam fase manual após revisão.
4. No máximo cinco adultos convidados; ainda não existe allowlist técnica/cap de
   cinco contas no servidor. Revisar enrollment antes de expor cadastro externo.
5. Background e bateria não medidos no Redmi. Android/iOS, force-stop e fabricante
   podem interromper tarefas. Não prometer funcionamento contínuo nem alertas exatos
   a cada 300 m. Reinício frequente do JS pode impedir consulta pelo throttle conservador.
6. Exclusão é testada localmente; dependências reais do Auth e revogação em outros
   aparelhos precisam ser verificadas antes de publicar. Nenhum usuário real foi criado.

**Parar aqui para revisão humana.** Próximas autorizações são separadas: migration,
configuração Auth/Google/email, eventual ajuste de dependências, Preview, teste
físico e somente depois distribuição externa. O APK instalado continua sendo 2.8.1.
