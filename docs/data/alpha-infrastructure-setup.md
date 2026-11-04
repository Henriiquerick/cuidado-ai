# Infraestrutura Alpha — decisões de 24/10/2026

## Estado atual — 31/10/2026

Comentário opcional validado remotamente com IAM na nova revisão
`cuidado-ai-alpha-00002-4nh`; invocação pública reaberta depois da validação.
Único build adicional autorizado concluído; conta/grants temporários removidos.
Escala, secrets e snapshot preservados. Preview atualizado auditado e instalado
no Redmi; teste funcional sem cabo/PC ainda pendente.
[Evidências](../../data-pipeline/reports/cellphones_2026_alpha_preview_validation.md).
As seções seguintes registram fases anteriores.

## Estado após ativação autorizada — 30/10/2026

Snapshot `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`
ativo, único e integralmente reconciliado. Cloud Run permanece privado. Health,
ready e consulta sintética retornam 200, com índices/reasons iguais ao baseline.
[Relatório](../../data-pipeline/reports/cellphones_2026_alpha_activation.md).
Não executar novamente o preflight que exige zero ativos; usar a operação
somente leitura `activate_approved_snapshot.py verify` quando necessário.
Nenhuma publicação/tester/Preview APK autorizada nesta etapa.

## Deploy privado concluído — 30/10/2026

Provisionamento mínimo autorizado, único build E2_STANDARD_2 concluído e conta
temporária removida. Serviço privado em us-east4 validado com snapshot inativo.
Secrets versão 1 e TLS verify-full conferidos; runtime sem grants no projeto.
[Evidências finais](../../data-pipeline/reports/cellphones_2026_alpha_private_deploy_validation.md).
Não repetir provisionamento/build, publicar ou ativar sem a aprovação aplicável.

## Estado consolidado — 29/10/2026

Conexão administrativa salva e validada com TLS completo. Migrations e carga
remota concluídas: 1.475 células, soma sample_size 87.493, versões e todo o
conteúdo idênticos ao bundle aprovado; snapshot completo e **inativo**.
O runner offline `scripts/alpha/prepare_supabase.py` não possui operação de
ativação. Histórico de migrations com hashes em schema privado próprio.

Conta Google agora aberta, faturamento habilitado em BRL. Orçamento mensal
R$ 10 criado e relido com escopo cuidado-ai, alertas 50/80/100% e destinatários
padrão, sem canal personalizado. Nenhum runtime pago foi criado.

Consulte o [relatório remoto](../../data-pipeline/reports/cellphones_2026_alpha_persistence.md)
e a [preparação Cloud Run](alpha-cloud-run-preparation.md).
As seções seguintes preservam o histórico; não repetir setup de credenciais
ou criação de budget já concluídos.

## Histórico: verificação autenticada inicial

Project Ref confirmado: **mfhwvdpowqmhypugaplr**. Login gcloud concluído e acesso a `cuidado-ai` verificado (projeto ACTIVE, número 316236777381). A conta vinculada usa **BRL**, porém retorna **open=false** e o projeto **billingEnabled=false**. Nenhuma conta foi reaberta, substituída ou vinculada pelo agente.

Foi habilitada somente `billingbudgets.googleapis.com`, API administrativa necessária ao alerta autorizado. A listagem de budgets funciona com quota project explícito. A criação retornou `INVALID_ARGUMENT`; nova listagem confirmou zero budgets `cuidado-ai-alpha-preventivo`. **R$ 10 ainda não está configurado**. O script agora interrompe diante de conta fechada. É necessária revisão manual em Billing; a causa específica do INVALID_ARGUMENT não foi confirmada e não deve ser apresentada como diagnóstico definitivo.

Não foram habilitadas APIs de runtime nem criados Cloud Run, Artifact Registry, Secret Manager ou recursos pagos. Planejamento permanece us-east4 e Supabase Free, sujeito à meta R$ 0 e aprovação explícita de recursos recorrentes.

### Conexão Supabase local

**Correção confirmada em 27/10/2026:** a causa de `UNEXPECTED_VALIDATOR_ERROR` era
`AttributeError: 'ConnectionInfo' object has no attribute 'ssl_in_use'`. O validator
acessava `conn.info.ssl_in_use`; psycopg 3.3.6 expõe esse estado em
`conn.pgconn.ssl_in_use`. A chamada foi corrigida. Os mocks permissivos anteriores
não detectavam o atributo inexistente; a regressão agora usa `ConnectionInfo` real
na conexão artificial. Esta constatação substitui a hipótese anterior de que
bastaria repetir o setup sem corrigir o validator.

Erros passam a incluir classe, código, etapa, mensagem estática sanitizada e SQLSTATE
quando disponível, sem traceback, senha, DSN ou mensagem bruta do provedor.
O PowerShell verifica explicitamente o código de saída antes de persistir a variável.
Oito testes passaram: username completo, encoding, CA absoluto com espaços,
rejeição de downgrade, estado TLS, identidade SQL, diagnósticos e saída do processo.

Também foi executado um handshake TLS real com
`aws-0-us-east-1.pooler.supabase.com:5432` e o CA local aprovado: certificado e hostname
verificados com sucesso. Esse teste não enviou senha nem realizou login SQL.
O usuário já confirmou login direto `VERIFY_FULL_OK`; a credencial administrativa
não está disponível ao agente no ambiente Process/User. O salvamento final continua
dependendo da execução interativa do setup corrigido abaixo. Host, senha, CA e
configuração do Supabase não foram alterados. Não houve fallback de `verify-full`.

**Confirmação posterior do usuário:** teste direto com psycopg, CA local e `sslmode=verify-full` retornou `VERIFY_FULL_OK`. TLS completo foi confirmado pelo usuário. A inspeção posterior ainda encontrou `RISK_ALPHA_ADMIN_DSN` ausente tanto no processo quanto no ambiente de usuário Windows; o teste direto não executa o salvamento do script. O caminho padrão do CA e a sequência validar → salvar já estão implementados. Falta executar o setup interativo até a mensagem `Saved in your Windows user environment...`; não é necessário repetir o teste direto nem alterar novamente o TLS.

**CA explícito — atualização posterior de 27/10/2026:** localizado `data-pipeline/local/certs/prod-ca-2021.crt`, informado pelo usuário como CA oficial baixado do Supabase. Confirmado ignorado pelo Git e não rastreado. O arquivo foi carregado pelo parser TLS local sem erro; isso não constitui handshake com o servidor. O script agora o resolve a partir da raiz do repositório como padrão, exige arquivo existente e mantém `sslmode=verify-full`. Não há fallback para `require` nem `sslrootcert=system` neste fluxo. `-SslRootCert` continua disponível para outro arquivo explícito. Em `-UseSavedConnection`, o CA escolhido também é aplicado à conexão temporária antes de validar; a variável persistente só é substituída após sucesso.

Seis testes artificiais passaram, incluindo montador PowerShell, caminho de certificado com espaços, preservação do username completo e senha com caracteres especiais, rejeição de downgrade e checagens de SSL/role. A tentativa real com `-UseSavedConnection` parou por ausência de credencial salva; nenhuma conexão TLS remota nem salvamento foi declarado bem-sucedido. Solicitada execução interativa para digitar a senha localmente.

Atualização de 27/10/2026: o usuário confirmou conexão com psycopg, Session Pooler porta 5432, login `postgres.mfhwvdpowqmhypugaplr` e sslmode `require`. Isso confirma conectividade relatada pelo usuário, mas não testa a verificação de certificado/hostname exigida por `verify-full`.

A URI original já continha `postgres.<project-ref>`; o rótulo `postgres` do PSCredential não determinava o login da URI. Para eliminar ambiguidade, o montador `supabase-connection.ps1` agora usa o username completo também no PSCredential, e o validador Python confere esse valor antes de conectar por argumentos explícitos. A role SQL esperada dentro do banco continua `postgres`; o sufixo é roteamento do Pooler, não parte dessa role.

Erros agora recebem códigos sanitizados: INVALID_POOLER_USERNAME, AUTHENTICATION_FAILED, POOLER_TENANT_OR_USER_NOT_FOUND, TLS_CERTIFICATE_VALIDATION_FAILED, CONNECTION_TIMEOUT e outros. Senha, DSN e mensagem bruta do provedor não são impressos. Sem fallback automático para require. Caso o código indique certificado, fornecer CA confiável com `-SslRootCert '<caminho-local-do-CA.pem>'`; não desativar verificação como correção de username.

Cinco testes artificiais passaram, incluindo execução real do montador PowerShell com caracteres especiais na senha. Reexecução `-UseSavedConnection` em 27/10 encontrou ausência de RISK_ALPHA_ADMIN_DSN no ambiente de usuário. Por isso a conexão real e o salvamento permanecem dependentes da entrada local pelo usuário; nenhum sucesso remoto foi inferido dos testes artificiais.

Na raiz do repositório, executar:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/alpha/configure-supabase-local.ps1
```

O Bypass se limita ao processo do script revisado; não muda a política permanente. Em **Connect → Session pooler** do projeto mfhwvdpowqmhypugaplr, copiar somente hostname para o primeiro prompt; senha no prompt oculto. O script usa postgres.project-ref, porta 5432, sslmode verify-full e o CA local explícito, confirma SSL e identidade postgres e salva `RISK_ALPHA_ADMIN_DSN` somente após sucesso. Não imprimir ou compartilhar essa variável. Variáveis de usuário Windows não são cofre de segredos; este é armazenamento administrativo local, acessível ao usuário e seus processos, nunca apropriado para o mobile. Remover depois do lifecycle quando não necessária. Runtime terá credenciais mínimas próprias em secrets.

Depois de salvar, a revalidação pode usar `-UseSavedConnection`, sem redigitar senha. Falhas não sobrescrevem uma configuração anterior salva. O ambiente temporário do processo é restaurado ao encerrar.

Conexão, migrations e carga remota ainda não executadas. Nenhum registro SSP individual ou dataset foi enviado. Sintaxe do script foi validada; conexão real depende da execução manual.

## Decisões confirmadas

- Google Cloud: projeto `cuidado-ai`; Cloud Run planejado em **us-east4 (Northern Virginia)**.
- Supabase: manter **Cuidado-Ai-Alpha, Free**, provisionado pelo usuário no grupo Americas / East US–North Virginia. Project Ref ainda pendente. Não criar segundo projeto nem migrar para Pro para obter São Paulo.
- Proximidade entre backend e banco é um compromisso do Alpha de 5–10 usuários. Dados primários ficarão fora do Brasil; região não é declaração de conformidade. Futuro uso, latência ou requisitos de residência podem justificar migração.
- Meta de custo adicional: **R$ 0**. Orçamento preventivo autorizado: **R$ 10/mês**, destinatários padrão da conta de faturamento. Não é autorização para gastar R$ 10.
- Sem upgrades, add-ons, aumento de capacidade ou recursos com custo recorrente sem aprovação explícita. Cloud Run, build, registry, secrets, Maps e tráfego devem ser avaliados em conjunto; free tier não garante fatura zero.

## Ferramentas e acesso

Google Cloud CLI portátil **590.0.1**, extraído em `data-pipeline/local/tools/google-cloud-sdk` (ignorado pelo Git), sem mudar PATH. Archive oficial verificado pelo SHA-256 `1a2891fe481b8e2f9c54db8e5aacfcd6b6d589688ecef0ca5d988631fa0ebcf0`. Python 3.12 do ambiente `.venv-spatial` usado pelo CLI. A verificação encontrou **nenhuma conta autenticada**; login manual solicitado.

Na raiz do repositório, PowerShell:

```powershell
$env:CLOUDSDK_PYTHON = (Resolve-Path .\data-pipeline\.venv-spatial\Scripts\python.exe).Path
& .\data-pipeline\local\tools\google-cloud-sdk\bin\gcloud.cmd auth login
```

Não colar tokens, códigos de login, senhas ou DSNs no chat. Autenticação ocorre no navegador local. Supabase já criado: informar somente o Project Ref público, disponível em Project Settings / General ou na URL do dashboard.

## Budget preventivo

`scripts/alpha/configure-budget.ps1` prepara ou aplica apenas o orçamento. Verifica billing existente e moeda BRL; não associa billing automaticamente, não muda plano e não cria serviço. Sem `-Apply`, é leitura/preflight. Com budget de mesmo nome, não duplica nem sobrescreve; exige conferir escopo e configuração efetivos.

Alertas: 50%, 80%, 100% do orçamento mensal, projeto cuidado-ai, antes de créditos, destinatários padrão (Billing Account Administrator/User). Não cadastrar endereço ou notification channel novo. Se faltarem permissão, API ou moeda BRL confirmada, usar **Google Cloud Console → Billing → Budgets & alerts** na conta vinculada ao projeto; valor 10 BRL, mês, escopo cuidado-ai. Se a conta usar outra moeda, parar para decidir o equivalente, sem conversão automática. Esse orçamento não bloqueia consumo nem cobre a fatura Supabase separada.

## Preparação remota seguinte

1. Login Google e Project Ref Supabase. Inspecionar apenas projeto/billing/APIs/recursos existentes, sem imprimir credenciais ou destinatários.
2. Configurar/verificar budget. Revisar custo e plano concreto de recursos antes de criar algo faturável.
3. No Supabase, obter conexão Session Pooler e CA pelo painel **Connect / Database Settings**, configurando credenciais exclusivamente no ambiente local protegido. Instruções detalhadas dependem do projeto real; não usar URI com senha em argumento, relatório ou chat.
4. Aplicar migrations versionadas, carregar somente serving agregado inativo e reconciliar. Revisão humana antes de ativar.
5. Deploy privado inicial, secrets restritos, exclusões de access logs e verificação de limites. Publicação/preview após validações. Nenhum recurso remoto foi criado nesta etapa de preparação.

Referências: [arquivo oficial do CLI](https://docs.cloud.google.com/sdk/docs/downloads-versioned-archives), [budgets e destinatários padrão](https://docs.cloud.google.com/billing/docs/how-to/budgets), [CLI budgets](https://docs.cloud.google.com/sdk/gcloud/reference/billing/budgets/create).
