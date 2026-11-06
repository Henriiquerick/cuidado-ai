# Contas e alertas locais — Alpha v1

Sprint 2.9, fase local, 05/11/2026. Não implantado. Requer revisão antes de
configurar Auth, aplicar migration, gerar Preview ou convidar participantes.

## Fronteiras

`account/` contém domínio/validação, controller testável, adapter Supabase e storage
seguro. `alerts/` contém política determinística de notificação, coordenador
testável e adapter Expo. Nenhum deles calcula índices ou células H3.

A consulta manual continua anônima e independente de Auth. Conta confirmada e
perfil adulto são necessários para ativar alertas. Risk API e feedback não recebem
JWT, email, user_id, idade ou CEP. A task consulta o mesmo POST HTTPS já existente.
Não houve alteração de backend, Risk Engine, snapshot, H3, presentation policy,
taxonomia de feedback ou regras de seleção de guidance.

## Auth e perfil

- Supabase Auth: email/senha, confirmação, resend, recuperação, redefinição,
  Google OAuth e sessão persistente. Mensagens genéricas para cadastro/recuperação
  evitam afirmar existência de conta. Senhas novas: 12–128 caracteres no cliente;
  a mesma política deverá ser configurada no Auth após aprovação.
- OAuth usa navegador de autenticação do sistema, `signInWithOAuth` e PKCE.
  Retorno em `cuidadoai://auth/callback`, incluindo `sb_flow_id` quando fornecido
  pelo SDK. Expo Crypto fornece RNG nativo e SHA-256 para PKCE S256; ausência de
  recursos criptográficos falha fechada, sem fallback plain/Math.random.
  Somente `code` válido é trocado por
  sessão; fragmentos com tokens, outro destino e códigos/flow IDs duplicados são rejeitados.
  `+native-intent` remove query parameters do estado de navegação; Linking entrega
  o URL original exclusivamente ao validador Auth, com limite de tamanho.
  Nenhum Google Client Secret no app. O código verifier permanece no SecureStore.
- Email/recuperação PKCE devem ser iniciados e abertos no mesmo aparelho. Link
  expirado ou iniciado noutro dispositivo exige solicitar novo link; não há código
  de confirmação inventado. `PASSWORD_RECOVERY` vem do SDK após troca válida.
- Tela de confirmação permite reenviar, corrigir email e entrar após confirmação.
  Corrigir um cadastro ainda não confirmado inicia outro cadastro; não modifica
  um email arbitrário no servidor. Registros não confirmados seguem retenção do Auth.
- Perfil obrigatório para alertas: faixa 18–24, 25–34, 35–44, 45–54, 55–64 ou 65+.
  É autodeclaração de adulto, não verificação documental. CEP opcional validado
  como 3 dígitos ou 8 dígitos, com hífen opcional, reduzido a **3 dígitos antes do
  transporte**. Não consulta serviço de CEP, não coleta nascimento/endereço.
- Google pode fornecer nome/avatar nos metadados do Auth; o app não os copia ao
  perfil nem os usa no risco. Email não é duplicado em `profiles`.
- Storage seguro segmentado: chunks até 400 code points, ponteiro gravado por
  último e remoção dos chunks antigos. Sem fallback para AsyncStorage. iOS usa
  `AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY`, permitindo refresh em background após o
  primeiro desbloqueio. Não exige biometria a cada avaliação.
- Supabase gerencia refresh; o provider inicia/paralisa auto-refresh conforme
  AppState. Background pode obter uma sessão pelo SDK. Nunca logar objetos Auth.
- Configuração ausente deixa contas indisponíveis, mantendo consulta manual. Só
  aceita `sb_publishable_...` e URL HTTPS Supabase. Valores privados são proibidos.

## Migration e exclusão

[20261105000100_alpha_accounts.sql](../../supabase/migrations/20261105000100_alpha_accounts.sql)
é independente das migrations anteriores e contém BEGIN/COMMIT.

| Tabela | Campos de domínio | Acesso cliente |
| --- | --- | --- |
| profiles | user_id, age_range, cep_prefix, created_at, updated_at | SELECT próprio; INSERT próprio; UPDATE apenas faixa/prefixo |
| notification_preferences | user_id, monitoring_enabled, notifications_enabled, high_enabled, very_high_enabled, created_at, updated_at | SELECT próprio; INSERT próprio; UPDATE apenas preferências |

FK para `auth.users` com cascata. RLS exige `auth.uid()` próprio e conta existente
com email confirmado. Sem grants de UPDATE em user_id ou timestamps; sem DELETE
genérico. Defaults: monitoramento/notificações OFF, faixas alta/muito alta habilitadas.

`delete_my_alpha_account('EXCLUIR')` é uma função SECURITY DEFINER restrita:
search_path vazio, sem argumento user_id, execução só para authenticated, valida
confirmação e conta verificada, exclui exclusivamente `auth.uid()`. Profile e
preferences são removidos em cascata. Não acessa feedback ou tabelas de risco.
Não há novo secret administrativo ou backend necessário para essa abordagem.
Antes de aplicar remotamente, revisar ownership (migration owner confiável),
dependências reais de auth.users e políticas existentes no projeto.

Token previamente emitido não recria perfil após exclusão: RLS consulta existência
da conta. Logout/exclusão interrompem monitoramento no aparelho e limpam sessão
visual/local. Outros aparelhos dependem do lifecycle de expiração/revogação do
Supabase; não foi criado canal push para desligamento instantâneo remoto.
Sem rollback destrutivo automático: desativar funcionalidades/revogar execução
preserva os novos registros; remoção das tabelas requer decisão humana separada.

## Monitoramento

Sem permissões na inicialização. Após uma consulta manual, o usuário entra em
Alertas, lê explicação e confirma. Sequência: notificações → foreground location
→ background location → task nativa. No Android 11+, o último passo pode abrir
configurações; o app explica “Permitir o tempo todo” antes. Negar mantém modo manual.

Consentimento e preferências locais são a autoridade deste aparelho. Preferências
salvas na conta não iniciam tarefa automaticamente em outro aparelho. Falha de
sincronização é mostrada; configuração local já aplicada continua valendo. Não há
histórico de preferência/geolocalização por dispositivo no banco.

| Parâmetro versionado (alerts/policy.ts) | Valor inicial |
| --- | --- |
| Versão | 1.0.0 |
| Distância | 300 m |
| Intervalo mínimo de consulta | 60 s |
| Precisão solicitada | Balanced |
| Precisão máxima aceita do ponto | 150 m |
| Idade máxima de posição | 120 s |
| Cooldown | 30 min |
| Timeout da consulta | 15 s |

Task definida globalmente. Sem polling JavaScript permanente. Android recebe
timeInterval/distância, serviço foreground com aviso persistente e encerramento
do serviço ao destruir o app. iOS recebe deferred updates e pausa automática.
O sistema pode entregar intervalos maiores; não se promete pontualidade.

A task usa só a posição mais recente de um batch. Em memória conserva um único
ponto anterior para comparar distância, timestamp da última consulta e controle
de concorrência. Nada disso é persistido. Processo JS novo espera 60 s antes da
primeira consulta, evitando contornar throttle por reinício sem salvar timestamp
de consulta. Reinícios frequentes do processo podem impedir avaliações; é uma
limitação deliberada de privacidade a validar no Redmi.

Não há fila de consultas offline. Falhas não geram alerta; nova tentativa depende
de outra atualização elegível. Revogação, tarefa parada e falta de localização
do sistema são verificadas no retorno ao foreground e na task. Desativar invalida
callbacks, aborta request e para serviço; alterar preferências não reativa a task.

## Decisão de notificação

- Usa faixas HIGH/VERY_HIGH da política de apresentação existente e confidence
  MEDIUM com índice disponível. Muito baixa/baixa/moderada/sem dados ficam silenciosas.
- Categoria suportada prevalece: theft, robbery ou ambas em uma mensagem. Se
  categorias não estiverem elevadas/disponíveis, usa overall elevado, sem inferir
  furto/roubo a partir dele. Preferências de faixa são respeitadas.
- Faixa equivalente e troca de categoria não contornam 30 min. HIGH → VERY_HIGH
  pode antecipar aviso somente na mesma categoria, sem comparar índices entre
  referências diferentes. Não há ranking novo nem modificação de score.
- Persistência antispam: apenas última faixa, categoria, timestamp e versão.
  Reserva de cooldown precede entrega; falha do OS pode suprimir um aviso, mas
  não provocar tempestade de retries. Relógio retrocedendo falha silenciosamente.
- Notificação local, sem push token/dispositivo. Android usa um único identificador
  para substituir o aviso anterior; som/vibração desligados. Handler foreground
  SDK 58 declara explicitamente banner/lista, sem badge/som. Conteúdo é histórico e não preditivo.
- Payload: kind/category/band/version; nenhum ponto, perfil ou assessment completo.
  Toque abre explicação específica do aviso. Não reproduz ponto antigo nem consulta
  localização automaticamente; há ação explícita para nova consulta manual.

## Dados e privacidade

Novos dados pessoais: conta/email/senha sob Auth, metadados OAuth fornecidos pelo
Google, faixa etária, prefixo CEP e preferências. Token de sessão é armazenado só
no armazenamento seguro local, não em tabelas do produto ou analytics.

As telas Privacy/onboarding/Home foram atualizadas: a afirmação anterior de
“somente consulta pontual” não seria verdadeira com alertas opt-in. A nova copy
explica background, bateria, controles, storage seguro e ausência de histórico.
O OS pode manter buffers temporários de posição e notificações na central; isso
não equivale a histórico criado pelo Cuidado Aí. Maps/rede mantêm suas ressalvas.

## Limitações e revisão pendente

- Background/force-stop/bateria variam por Android/iOS/fabricante. Balanced +
  300 m + 60 s reduz trabalho, mas ainda não há medição física de consumo.
- Não houve envio real de email, OAuth Google, execução nativa nova, Preview ou
  aplicação de migration no Supabase. Testes de adapter não substituem o aparelho.
- No máximo cinco testers adultos. A candidata local agora contém
  [enrollment privado](../security/alpha-enrollment-v1.md); ainda não aplicada no servidor.
- [SDK58 migrou localmente](../../data-pipeline/reports/cellphones_2026_sdk58_security_migration.md)
  com revisão humana explícita; decoder ausente no bundle e zero HIGH. Auth remoto
  continua pendente de aprovação, assim como SMTP, hook e teste físico em release.

## Referências oficiais consultadas

- [Auth React Native](https://supabase.com/docs/guides/auth/quickstarts/react-native)
  e [PKCE](https://supabase.com/docs/guides/auth/sessions/pkce-flow).
- [Deep links Supabase](https://supabase.com/docs/guides/auth/native-mobile-deep-linking).
- [Location SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/location/) e
  [Task Manager](https://docs.expo.dev/versions/v57.0.0/sdk/task-manager/).
- [Notifications SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/notifications/).
- [SMTP Supabase](https://supabase.com/docs/guides/auth/auth-smtp): envio padrão
  restrito; não assumir entrega aos cinco testers sem configurar envio apropriado.
