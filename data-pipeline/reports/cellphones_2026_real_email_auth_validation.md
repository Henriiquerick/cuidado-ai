# Sprint 2.9.3B — Real Email Auth Validation

Estado atual em 06/11/2026: terceira tentativa concluída com signup aceito e email
recebido, conforme confirmação do responsável. Reconciliação posterior às 19:26
de São Paulo confirmou um usuário pendente de confirmação e enrollment correto.
Nenhum link consumido pelo agente. Confirmação, sessão, profile e recovery pendentes.
As seções de falhas e preparação abaixo são histórico dos checkpoints anteriores.

| Evidência | Estado |
|---|---|
| Convite interno criado | Sim |
| Slot utilizado | 1; outros quatro vazios |
| Signup elegível | Aceito na tentativa 3; confirmação pendente |
| Hook aceitou signup elegível | Signup permitido com hook previamente reconfirmado habilitado |
| Email enviado / recebido | Envio registrado no Auth; recebido confirmado pelo responsável |
| Confirmação | Pendente |
| Profile / preferences | Não criados |
| Logout/login | Pendente |
| Recovery email / concluído | Pendente |
| Senha antiga rejeitada / nova aceita | Não testado |
| Signup não convidado | Rejeição comprovada na Sprint 2.9.3; não repetida nesta etapa |
| Auth users | 1, ainda não confirmado |
| Enrollments | 1 |
| Profiles / notification_preferences | 0 / 0 |
| Rate limits | Preservados, nenhuma alteração; valores do Dashboard previamente informados |
| Invariantes de risco e feedback | Preservadas antes/depois do convite e após falha do signup |

## Pós-signup bem-sucedido — checkpoint atual

Leitura remota em 06/11/2026 19:26:04 de São Paulo: **1 Auth user, 1 identidade,
1 enrollment no slot 1 habilitado e vinculado ao usuário correspondente**. O UUID
é comparado dentro do banco, sem ser impresso ou incluído no relatório. Email
normalizado corresponde ao enrollment. `email_confirmed_at` ainda ausente;
`confirmation_sent_at` preenchido. **0 sessions, 0 refresh_tokens, 0 profiles,
0 notification_preferences**. Nenhuma conta duplicada ou vínculo divergente.

Snapshot completo e ativo com 1.475 células/soma 87.493, hashes/versões/conteúdo
reconciliados, feedback original intacto e Storage vazio. Nenhum novo signup,
resend, envio de email, consumo de link ou escrita remota nesta reconciliação.

Responsável confirmou recebimento, remetente esperado “Cuidado Aí”, presença do
link e que ainda não o abriu. Entrega SMTP funcional comprovada por esse relato
mais envio registrado no Auth; não foi inspecionado log SMTP bruto nem conteúdo
do email. Evidência sanitizada em
`data-pipeline/local/alpha/sprint293b/post-signup-success-reconciliation.json`.

**Limite do helper:** o verifier PKCE foi gerado em memória e descartado quando o
processo terminou. Ele não está no aplicativo e não pode ser reconstruído do link.
Portanto este signup comprova cadastro elegível e entrega, não troca PKCE nem sessão
mobile. Abrir o link pode efetuar a verificação do email no servidor, mas não prova
login/callback e não resolve o verifier ausente. Não orientar esse clique como
teste completo do app. A confirmação de sessão fica para um fluxo iniciado e
concluído no cliente adequado, com nova confirmação da **mesma conta existente**
quando necessário, respeitando rate limits; nunca criar outro usuário ou convite.

Sem APK autorizado nesta sprint: parar nesse limite, manter PKCE e redirect, sem
callback web improvisado, sem confirmação administrativa forçada ou transferência
de verifier. Login/RLS com sessão real, preferences, recovery e link reutilizado
continuam não validados. Referência: [PKCE e exigência de verifier](https://supabase.com/docs/guides/auth/sessions/pkce-flow).

## Checkpoint atual — guard consumido e nenhuma conta parcial

Reconciliação somente leitura de 06/11/2026 16:23:48 de São Paulo:

| Item | Resultado |
|---|---|
| Auth users totais / correspondentes ao enrollment | 0 / 0 |
| Enrollment | 1, slot 1, habilitado, sem user_id |
| Profiles / notification_preferences | 0 / 0 |
| Identities / sessions / refresh_tokens | 0 / 0 / 0 |
| Objetos relacionados ao enrollment | Todos os agregados iguais a zero |
| Storage | Vazio |
| Snapshot / feedback original | Preservados, 1.475 células e soma 87.493 |
| SMTP mais recentemente corrigido | Sucesso ainda não comprovado |

Ledger local: tentativa 1 em 11:58:53, HTTP 500; tentativa 2 em 16:17:36,
HTTP 500 com categoria de envio de confirmação. Ambos os marcadores estão
presentes. `SIGNUP_ALREADY_ATTEMPTED_NO_RETRY` é um bloqueio local anterior ao
envio, não um novo erro do SMTP. O registro de tentativa é gravado antes da chamada;
as duas respostas salvas comprovam os retornos HTTP desses envios.

Não há usuário para reenviar confirmação ou recuperar nesta reconciliação.
Preparado `scripts/alpha/retry_reviewed_email_signup.py`, exclusivamente para a
tentativa número 3. Exige flag explícita e frase `AUTORIZO UMA TENTATIVA 3` no
terminal; não aceita números arbitrários nem ciclos de retry. Não apaga ou
sobrescreve o ledger anterior. Valida os hashes desse ledger, reconciliação de até
24 horas, uma hora desde a segunda chamada e o estado remoto ao vivo, inclusive
vínculo/email, objetos relacionados e invariantes. Qualquer usuário/estado parcial
impede signup. Envio ou timeout consome o novo marcador exclusivo.

Primeiro horário permitido pelo guard conservador: **06/11/2026 17:17:37,
São Paulo**. Esse horário não comprova disponibilidade de quota externa; nenhum
limite foi aumentado. Execução depende de confirmação humana, não foi iniciada.

Testes desta preparação: **8 novos + 15 existentes = 23 aprovados**, todos com
dados artificiais, sem chamadas remotas. Cobrem confirmação explícita, uso único,
preservação do ledger, janela temporal, reconciliação antiga, timeout e bloqueio
quando usuário/objetos parciais aparecem. Evidência sanitizada e hashes locais em
`data-pipeline/local/alpha/sprint293b/reviewed-retry-reconciliation.json`.

Ponto de parada: apresentar estado e comando; não executar signup/resend, excluir
usuário, criar convite, trocar configurações ou remover guardrails.

Pré-verificação: snapshot aprovado completo e ativo, conteúdo/hashes/versões
reconciliados, **1.475 células / soma 87.493**; feedback original preservado;
Storage **zero buckets e objetos**. Data API rejeita schema privado e acesso anon
às tabelas de conta. Hook reconfirmado manualmente, sem configuração alterada.

Health/ready/risco sintético: **200 / 200 / 200**, baseline idêntico. Roundtrips locais
observados contra remoto: **5.489,08 / 402,67 / 257,23 ms**, sem inferir latência
de produção ou causa do primeiro tempo. Nenhum POST de feedback foi executado.

O responsável relatou segunda execução acidental do convite recusada. O banco
confirma exatamente um enrollment no slot 1, habilitado e ainda não vinculado.

## Investigação do signup HTTP 500

A primeira execução do helper parou em `STRONG_TEMPORARY_PASSWORD_REQUIRED`,
antes da chamada HTTP de signup e antes do marcador exclusivo. Após correção local
da senha, ocorreu **uma única requisição real**, às 11:58:53 de São Paulo
(14:58:53 UTC). Status salvo: `SIGNUP_NOT_CONFIRMED`, HTTP 500, retry automático false.

O helper original descartava toda a mensagem/código GoTrue. Essa limitação impede
recuperar o detalhe dessa resposta depois que o processo termina. **HTTP 500 não
comprova sozinho falha SMTP, Gmail, hook ou trigger.** Foi solicitado o erro
sanitizado do Auth Logs nesse instante, e Postgres Logs somente se indicado pelo erro.

Reconciliação posterior por leitura: zero Auth users, um enrollment habilitado no
slot 1 sem vínculo, zero profiles/preferences, nenhum `confirmation_sent_at`
persistido em usuários, Storage vazio, snapshot e feedback idênticos. Isso comprova
ausência de usuário persistido; não prova que nenhuma interação SMTP ocorreu antes
da falha/rollback.

O helper passou a registrar somente códigos GoTrue conhecidos e categorias fixas
de erro, sem reter a mensagem arbitrária do provedor. Mudança testada com respostas
artificiais, **não executada contra Auth**. Não recupera retroativamente a resposta
perdida. Marcador da tentativa preservado; nenhum retry, resend ou novo convite.
Testes específicos atualizados do signup: **11/11 aprovados**, incluindo descarte
de detalhes sensíveis dentro de mensagens SMTP e códigos desconhecidos.

## Reconciliação após correção manual do SMTP

Em 06/11/2026 às 15:48 (São Paulo), verificação remota somente leitura confirmou:
**0 Auth users, 0 identities, 0 sessions, 1 enrollment no slot 1 habilitado e sem
vínculo, 0 profiles e 0 notification_preferences**. Storage vazio; snapshot completo
ativo de 1.475 células/soma 87.493 e feedback original preservados. Não foi enviado
email nem executado signup. Evidência sanitizada:
`data-pipeline/local/alpha/sprint293b/after-smtp-correction-reconciliation.json`.

As pré-condições do banco para uma única nova tentativa estão satisfeitas; a entrega
SMTP continua não comprovada. O helper ganhou opção explícita para essa tentativa,
mantendo intactos os arquivos do primeiro HTTP 500 e criando outro marcador exclusivo.
Revalida banco/email antes do envio e exige janela conservadora de uma hora desde
o primeiro envio, além de reconciliação recente. Nenhum terceiro envio automático.

Testes específicos após essa mudança: **15/15 aprovados**, incluindo preservação
da primeira evidência, bloqueio da terceira tentativa, janela de envio, divergência
de contagens e timeout que não libera repetição. Nenhuma configuração SMTP, limite,
secret ou variável de ambiente foi alterada pelo agente.

Ferramentas: `preflight_email_validation.py` (leitura), `invite_internal_alpha.py`
(existente, reserva única), `signup_internal_email.py` (única tentativa explícita).
Entrada sensível somente no terminal; arquivos de evidência guardam status/contagens,
nunca email, senha, tokens, URLs de confirmação/recovery ou verifier.

Testes artificiais específicos: **5 do preflight + 10 de operações existentes + 9
de signup = 24 aprovados**. Cobrem divergências, convite correto, entrada interativa,
S256, redirect fixo, uma tentativa, timeout sem retry, sanitização de evidências,
confirmação pendente/vínculo correto e rejeição de sessão inesperada.

Suíte Python completa descoberta: **218 testes, 170 aprovados e 48 ignorados**
por exigirem banco de testes; zero falhas. Nenhuma migration foi aplicada para
executar esses testes. Log sanitizado em `data-pipeline/local/alpha/sprint293b/python-tests.log`.

Limite deliberado: nenhum build/install autorizado. O helper terminal testa signup
e envio pendente, não sessão mobile/browser→app. Confirmação PKCE completa, RLS
com sessão real, login e recovery permanecem pendentes; não improvisar callback
web, transferir verifier ou forçar confirmação. Ver
[procedimento](../../docs/security/alpha-email-auth-validation-v1.md).

Risk Engine, H3, snapshot, índices, feedback original, API, Cloud Run, Maps, budget,
secrets, guidance e taxonomy não foram modificados. Sem migrations, deploy, builds,
usuários adicionais, Google OAuth, exclusão, testers externos ou commit.
