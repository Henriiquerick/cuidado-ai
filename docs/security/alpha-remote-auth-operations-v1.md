# Sprint 2.9.3 — operação de Auth remoto

Estado em 05/11/2026: migration de contas aplicada; hook habilitado no Dashboard
por confirmação manual, grants revalidados. Rejeição real GoTrue sem convite e
proteções HTTP da Data API aprovadas. Signup elegível/SMTP/OAuth ainda pendentes.
Não gerar APK nem distribuir.
Evidências no [relatório](../../data-pipeline/reports/cellphones_2026_remote_auth_foundation.md).

## 1. Habilitar o hook já criado

**Concluído pelo usuário**, seguido de revalidação SQL dos grants/RLS. Instruções
abaixo preservadas para revisão; não é necessário salvar novamente.

No projeto Alpha existente, Authentication → Hooks → Before User Created:

- Hook type: **Postgres**.
- Postgres Schema: **alpha_private**.
- Postgres function: **before_user_created**.
- Salvar e habilitar. O destino corresponde a
  `pg-functions://postgres/alpha_private/before_user_created`.
- Se o schema privado não puder ser selecionado, parar. Não expor o schema nem
  mover a função/tabela para public.
- Data API → Settings → Exposed schemas deve continuar somente com
  `graphql_public` e `public` (confirmados manualmente antes da migration).

Informar somente status, sem capturas de páginas contendo chaves ou dados pessoais.
Depois de salvar, revalidar grants: o Dashboard pode aplicar permissões do hook.
Ver [modelo oficial](https://supabase.com/docs/guides/auth/auth-hooks).

## 2. Email Auth e callbacks

Configurações abaixo confirmadas manualmente pelo usuário. Rate limits registrados
sem alteração: email 2/h; SMS 30/h; refresh 150/5min; verificações 30/5min;
anônimos 30/h; signup/signin 30/5min; Web3 signup/signin 30/5min; intervalo por
usuário 60s. Limite configurado não significa provider habilitado.

Somente depois do hook salvo:

1. Authentication → Sign In / Providers → Email: habilitar email, manter
   **Confirm email ON**, senha mínima **12** e confirmação segura de mudança de
   email. Não desativar confirmação para testes.
2. Authentication → URL Configuration: Site URL e único redirect autorizado
   `cuidadoai://auth/callback`. Sem wildcard, localhost ou página web genérica.
3. Authentication → Rate Limits: conservar os limites conservadores existentes;
   registrar os valores sanitizados para revisão antes dos envios. Não aumentar
   limites para contornar erros de entrega.
4. Preservar os templates e a recuperação via fluxo Auth padrão. Recuperação e
   mudança de email exigem teste real posterior; configuração não prova entrega.

Zero convites persistidos implica zero cadastros elegíveis pela função instalada.
O GoTrue retornou HTTP 403 / ALPHA_ENROLLMENT_UNAVAILABLE para uma tentativa
sintética sem convite. Nenhum usuário foi criado. Isso não comprova OAuth nem
cadastro elegível/entrega de email.

## 3. Configuração pública do cliente

No Dashboard, obter a URL do projeto e a **publishable key** (`sb_publishable_...`).
Configurar localmente em `mobile/.env.local`, que permanece ignorado pelo Git:

```dotenv
EXPO_PUBLIC_SUPABASE_URL=<URL do projeto Alpha existente>
EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<publishable key>
```

Não usar service_role, secret key, JWT administrativo ou SMTP nesse arquivo.
Não enviar os valores no chat nem incluí-los em relatório. Nenhuma alteração no
EAS é necessária nesta fase, pois não há build autorizado.

Probe preparado: `scripts/alpha/probe_remote_auth.py`. Usa apenas a publishable
key, recusa redirects HTTP e verifica anon nas tabelas e schema privado na Data API.
Com `--signup-denial`, faz uma única tentativa sintética esperada como HTTP 403 com
mensagem genérica do hook, sem exportar email/senha/body/tokens. Recusa execução se
enrollment não estiver vazio, confirmação de email não estiver exigida ou hook não
tiver confirmação manual. Uma tentativa incerta não é repetida automaticamente.
Executado remotamente após o salvamento local: proteção anon das duas tabelas,
schema privado não exposto e rejeição de signup passaram. Não repetir o signup
automaticamente. A configuração anterior ausente foi resolvida pelo usuário.

Ferramenta opcional para um futuro setup local: `scripts/alpha/configure_public_auth.py`.
Pede publishable key em prompt oculto, valida acesso HTTPS ao projeto fixo e grava
somente as duas variáveis públicas, preservando outras configurações. Recusa chave
privilegiada, entrada sem TTY e alteração concorrente do arquivo. Foi testada com
dados artificiais; não foi necessária para configurar o ambiente real atual.

## 4. Gate humano de SMTP

Ainda não configurado. Antes de qualquer convite/cadastro real, a pessoa responsável
deve configurar a opção gratuita aprovada, SMTP2GO Free, diretamente nos painéis.
Nenhuma senha, chave SMTP ou Client Secret deve passar pelo chat, Git ou mobile.
Não contratar plano, add-on, domínio ou aumento pago.

Fluxo a executar quando a etapa Email Auth estiver confirmada:

1. SMTP2GO: escolher Free e verificar um remetente em **Sending → Verified Senders**.
   Usar remetente individual verificado se não houver domínio próprio disponível.
2. Em **Sending → SMTP Users → Add SMTP user**, criar um usuário dedicado ao Auth.
   Copiar suas credenciais diretamente para **Supabase → Authentication → Email →
   SMTP Settings**. Host: `mail.smtp2go.com`; porta **587 com TLS/STARTTLS**, conforme
   suporte do painel. Não selecionar conexão sem criptografia. Conferir os
   [parâmetros oficiais](https://support.smtp2go.com/hc/en-gb/articles/223087627-SMTP-Settings).
   Nunca compartilhar username/senha; nenhum desses valores pertence ao mobile.
3. Usar remetente verificado e nome do produto. Desabilitar tracking de aberturas
   e links em **Sending → SMTP Users → usuário dedicado → Tracking & Status**:
   Open Tracking OFF e Click Tracking OFF. Não habilitar arquivo de emails, cópia
   BCC/auditoria ou add-on. [Open Tracking](https://support.smtp2go.com/hc/en-gb/articles/360003124714-Open-Tracking),
   [Click Tracking](https://support.smtp2go.com/hc/en-gb/articles/900002237106-Click-Tracking).
4. Se qualquer campo exigir pagamento, parar antes de confirmar. Confirmar somente
   status do plano, remetente, SMTP e tracking; não o endereço de email.
5. Retomar teste controlado de signup/confirm/resend/recovery antes de declarar
   SMTP validado. Nenhum email foi enviado por estes scripts nesta etapa.

O Free documenta 1.000 emails/mês e 200/dia; remetente sem domínio verificado tem
limite adicional de 25/h. Esses limites não são uma autorização para ampliar os
rate limits Auth. [Fonte SMTP2GO](https://support.smtp2go.com/hc/en-gb/articles/223087947-Free-Plan).
[Custom SMTP no Supabase](https://supabase.com/docs/guides/auth/auth-smtp).

## 5. Ferramenta do único convite interno inicial

**Preparada e testada localmente; não executada no Alpha.** Só usar depois dos gates
hook/Email Auth/SMTP e da confirmação para o teste interno. Na raiz, terminal
interativo, com a conexão administrativa já configurada em ambiente:

```powershell
& .\data-pipeline\.venv-spatial\Scripts\python.exe .\scripts\alpha\invite_internal_alpha.py --auth-gates-confirmed
```

Digitar o email duas vezes no prompt oculto. A ferramenta falha se não houver TTY
ou se getpass tentar fallback com eco. Ela confere o hash da migration no ledger,
serializa a operação e exige enrollment vazio. Reserva somente slot 1, sem criar
auth.users. Qualquer convite existente impede nova execução; não sobrescreve
email/UUID nem preenche os outros quatro slots. Nenhum email ou DSN sai no stdout
ou é salvo em arquivo. Erros de banco são reduzidos a classe/SQLSTATE.

Revogação, mudança de email, JWT antigo e exclusão real continuam pendentes.
SCIM usa ON DELETE SET NULL: não prometer expurgo completo de dados SCIM.
Reconfirmar Storage vazio antes de exclusão; não apagar storage.objects.

## 6. Google e encerramento

Somente após Email Auth/SMTP: configurar OAuth no projeto Google existente,
External/Testing, scopes openid/email/profile, Web Application Client e redirect
Supabase aprovado. Client Secret somente nos painéis Google/Supabase; nenhum valor
no mobile/EAS. Não alterar Maps, package ou assinatura. Test users devem corresponder
ao enrollment (máximo cinco). Google ainda não configurado/validado nesta fase.

Teste browser → aplicativo depende de Preview futuro autorizado separadamente.
Não declarar Google aprovado sem teste físico. Não executar Cloud Build, EAS Build,
convites externos ou commit nesta sprint.
