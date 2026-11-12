# Sprint 2.9.3B — validação controlada de Email Auth

**Checkpoint atual (06/11/2026, 19:26 São Paulo):** signup da tentativa 3 aceito,
email recebido confirmado pelo responsável, um usuário não confirmado e enrollment
corretamente vinculado; zero profiles/preferences/sessions/refresh_tokens. Não
reexecutar os comandos de signup abaixo: são histórico operacional. Não criar
outro convite. Confirmação e sessão mobile permanecem pendentes pelo limite PKCE
do helper terminal descrito nesta página. Não enviar outra mensagem automaticamente.

Em 06/11/2026, o responsável confirmou Custom SMTP Gmail dedicado, porta 587 com
STARTTLS e App Password configurado exclusivamente no Dashboard. Isso substitui
o planejamento SMTP2GO da documentação anterior; não é autorização para mudar
provider, limites ou credenciais. Entrega real ainda depende do teste abaixo.

## Gates e convite

`preflight_email_validation.py` realiza somente leituras: snapshot aprovado completo
e ativo, hashes/versões, 1.475 células, soma 87.493, feedback original, Storage vazio,
grants/RLS, proteção anon e schema privado na Data API, health/ready/risco sintético.
Seu modo inicial exige zero contas e zero enrollments; não reexecutar após o convite
como se fosse um gate válido para banco vazio.

Hook Before User Created em `alpha_private.before_user_created` reconfirmado
manualmente. Exposed schemas continua somente `graphql_public` e `public`.

O script administrativo existente reservou somente o slot 1. A reconciliação
posterior confirmou um enrollment habilitado, sem user_id, e zero Auth users,
profiles e notification_preferences. Uma segunda execução acidental foi recusada,
conforme relato do responsável, e a contagem remota confirma ausência de duplicação.

## Signup único

Na raiz, em terminal interativo:

```powershell
$env:PYTHONPATH = 'data-pipeline/src'
& .\data-pipeline\.venv-spatial\Scripts\python.exe .\scripts\alpha\signup_internal_email.py --execute-single-signup
```

Email e senha somente nos prompts ocultos. O email é comparado com o enrollment;
nenhum endereço é retornado do banco ou incluído em evidências. Para este teste,
usar senha temporária forte de 16–128 caracteres, guardada pelo responsável fora
do código/chat. Não altera a política Auth mínima de 12 caracteres.

O helper:

- usa credencial administrativa apenas nas leituras SQL de reconciliação;
- usa **somente publishable key** na chamada GoTrue;
- mantém `cuidadoai://auth/callback` e PKCE S256;
- gera verifier em memória, sem salvar senha, verifier, resposta bruta ou tokens;
- cria marcador exclusivo antes da tentativa, impedindo retry após timeout/crash;
- exige exatamente um Auth user, um enrollment corretamente vinculado, confirmação
  pendente, envio registrado e zero profiles/preferences depois do signup;
- reconcilia novamente snapshot, feedback e Storage.

Se houver erro ou timeout, **não apagar o marcador nem executar novamente**. Primeiro
verificar os estados remotos por leitura. Nenhuma falha autoriza segundo signup.

### Exceção revisada após correção manual do SMTP — 06/11/2026

O responsável corrigiu a App Password no Dashboard e solicitou reconciliação antes
de uma única nova tentativa. Às 15:48 de São Paulo, a leitura confirmou zero Auth
users/identities/sessions/profiles/preferences, slot 1 habilitado sem vínculo,
Storage vazio, snapshot e feedback preservados. Isso não prova a causa do HTTP 500
anterior nem o funcionamento do SMTP corrigido.

Após essa reconciliação, foi preparada a opção explícita
`--execute-single-signup --retry-after-smtp-correction`. Ela mantém o marcador e o
resultado originais, usa novos arquivos com sufixo `after-smtp-correction` e permite
apenas essa segunda chamada. Exige reconciliação de até 24 horas, HTTP 500 anterior,
uma hora decorrida desde a tentativa anterior e revalidação SQL ao vivo antes do
envio, incluindo o email autorizado e as contagens. Não há retry automático, remoção
de guardrail ou terceira tentativa; erro/timeout mantém o novo bloqueio.

A execução continua exclusivamente interativa, com email/senha ocultos. Nenhuma
nova requisição de signup foi executada na preparação dessa opção.

### Checkpoint posterior: tentativa 2 consumida, revisão explícita da tentativa 3

A segunda chamada retornou HTTP 500 com categoria `CONFIRMATION_EMAIL_DISPATCH_ERROR`.
O responsável corrigiu novamente o SMTP e pediu inspeção antes de qualquer envio.
`reconcile_email_attempts.py` confirmou zero usuários e objetos relacionados,
enrollment sem vínculo e invariantes preservadas. Não remover os marcadores.

Foi preparado um helper separado, de número fixo, **aguardando confirmação humana**:

```powershell
$env:PYTHONPATH = 'data-pipeline/src'
& .\data-pipeline\.venv-spatial\Scripts\python.exe .\scripts\alpha\retry_reviewed_email_signup.py --execute-reviewed-attempt-3
```

O terminal exige `AUTORIZO UMA TENTATIVA 3`, antes de solicitar email/senha ocultos.
Exige uma hora desde a chamada anterior e reconciliação de até 24h; refaz a leitura
do banco antes de enviar. Recusa se usuário, vínculo ou objetos relacionados
existirem. Ledger anterior é verificado por hash e preservado. Terceira tentativa
usa marcador exclusivo; erro ou timeout não libera quarta tentativa. Nenhum loop
de retry, resend ou limpeza automática de Auth.

Se a reconciliação encontrar um usuário não confirmado, parar e revisar recuperação
da confirmação desse usuário existente, mantendo enrollment e rate limits; não usar
esse helper para criar outra conta. Usuário já confirmado deve seguir revisão do
login, nunca signup duplicado. Inconsistência de vínculo exige diagnóstico, não
exclusão automática.

## SMTP e limite do contexto atual

HTTP de sucesso e `confirmation_sent_at` comprovam aceitação pelo fluxo Auth e
registro do envio, mas não comprovam entrega na caixa postal nem, isoladamente,
aceite SMTP independente. O responsável deve informar somente sim/não para recebimento,
nome Cuidado Aí, endereço remetente esperado e presença do link; não enviar conteúdo,
endereço ou URL. Se não chegar, conferir spam e diagnosticar erro SMTP/rate limit
sem criar outra conta ou repetir email automaticamente.

O terminal não é o cliente mobile. Não implementa interceptação de URI, callback
web ou troca de código. O verifier não é persistido para transferência a outro
contexto; portanto o helper **não comprova a sessão PKCE nem permite continuá-la
no APK antigo**. Não abrir o link como tentativa de validar o callback mobile
nesta etapa. Manter confirmação/callback completo explicitamente pendentes até
o contexto adequado, sem desabilitar PKCE ou mudar Site URL. Isso não impede
registrar separadamente um eventual estado remoto confirmado, caso o responsável
já tenha aberto o link; tal estado não equivaleria à sessão mobile validada.

Referências: [signup com confirmação e PKCE](https://supabase.com/docs/reference/javascript/auth-signup)
e [fluxo PKCE](https://supabase.com/docs/guides/auth/sessions/pkce-flow).
Payload também conferido no SDK instalado, sem atualização de dependências.

Profile/RLS próprio, preferences, logout/login, recovery e senha antiga rejeitada
só podem ser declarados aprovados após autenticação real no contexto adequado.
Não substituir isso por usuário administrativo, confirmação forçada, alteração
de senha administrativa ou JWT forjado. Limites permanecem 2 emails/h e intervalo
de 60s por usuário; não há resend automático. Nenhum APK, Google OAuth, exclusão,
convite adicional ou distribuição está autorizado nesta etapa.
