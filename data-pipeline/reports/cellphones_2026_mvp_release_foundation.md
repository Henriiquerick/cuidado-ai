# Sprint 2.6 — MVP Release Foundation (em andamento)

## Abertura Alpha autorizada — 31/10/2026

Backend com comentário validado privadamente e reaberto. Único build adicional
concluído, conta temporária removida e snapshot preservado. Preview atualizado
auditado e instalado; primeiro Preview obsoleto não utilizado. Teste físico pendente.
[Validação atual](cellphones_2026_alpha_preview_validation.md).
Nenhum tester incluído; fases privadas abaixo são históricas.

## Ativação humana aprovada — 30/10/2026

Snapshot autorizado ativado pelo lifecycle existente após reconciliação atômica.
Exatamente um ativo, 1.475 células e soma sample_size 87.493, sem mudança de
conteúdo. Health/ready/POST autenticados retornam 200; índices e reasons iguais
ao baseline local. IAM privado e configurações preservados; anônimo 403.
[Evidências de ativação](cellphones_2026_alpha_activation.md).
Esta etapa está encerrada para revisão antes de publicação ou Preview APK.

## Deploy privado — 30/10/2026

Build único auditado e deploy IAM concluídos em us-east4. Health 200; readiness
503 NOT_READY; POST sintético 503 NO_ACTIVE_SNAPSHOT; anônimo 403. Snapshot
reconciliado continua inativo. Conta temporária de build e grants removidos.
Nenhum allUsers, APK preview ou tester. [Evidências completas](cellphones_2026_alpha_private_deploy_validation.md).
Esta etapa está encerrada antes da ativação, aguardando aprovação humana.

## Estado consolidado — verificado em 29/10/2026

Setup administrativo concluído e revalidado. Quatro migrations aplicadas no
Supabase Alpha; snapshot aprovado completo e **inativo**, com **1.475 células**
e soma de **87.493 eventos**. Conteúdo integral, versões e hashes reconciliados;
retry idempotente confirmado. Risk Engine, índices e H3 preservados.

Faturamento Google agora habilitado; alerta **R$ 10/mês criado e conferido** com
destinatários padrão. Cloud Run continua apenas preparado, sem deploy, secrets
ou recursos pagos criados. 158 testes Python e dois testes adicionais do
manifesto passaram. Warning de depreciação HTTPX/Starlette permanece.

Resultado completo: [persistência Alpha](cellphones_2026_alpha_persistence.md).
Próximos passos: [preparação Cloud Run](../../docs/data/alpha-cloud-run-preparation.md).
Ativação depende de revisão humana; provisionamento faturável depende de
aprovação explícita. Nenhum commit realizado. Sprint ainda não concluída.

**As seções abaixo são registros históricos das etapas anteriores; afirmações
de conexão ausente, budget pendente ou banco ainda vazio foram superadas pelo
estado consolidado acima.**

## Validação TLS administrativa — 27/10/2026

CA fornecido localmente em `data-pipeline/local/certs/prod-ca-2021.crt`, ignorado/não rastreado e carregável pelo parser TLS. Setup ajustado para CA explícito por padrão, `verify-full`, Session Pooler 5432, postgres e login postgres.mfhwvdpowqmhypugaplr. Seis testes artificiais passaram. Reexecução sem prompt encontrou ausência de RISK_ALPHA_ADMIN_DSN salva; validação TLS remota e salvamento ainda dependem da senha digitada localmente. Nenhuma credencial impressa, nenhum downgrade TLS e nenhuma alteração no snapshot.

## Atualização de infraestrutura — 24/10/2026

Atualização posterior: Project Ref **mfhwvdpowqmhypugaplr** registrado. Google Cloud autenticado; projeto ACTIVE, moeda BRL, mas conta vinculada **fechada** e billing **desabilitado**. Somente a API administrativa de budgets foi habilitada. Criação do alerta retornou INVALID_ARGUMENT, e listagem posterior confirmou **zero budgets correspondentes**. Nenhum serviço/runtime pago criado, conta reaberta ou vínculo alterado. Scripts de configuração local segura e interrupção do budget em conta fechada preparados; passos manuais de Billing e conexão Supabase solicitados. Detalhes atualizados no guia de infraestrutura.

O usuário confirmou Google Cloud `cuidado-ai` e Supabase **Cuidado-Ai-Alpha Free** existente em East US–North Virginia. Planejamento Cloud Run alterado para **us-east4**, sem upgrade de plano. Meta de custo adicional R$ 0; alerta preventivo autorizado R$ 10/mês, destinatários padrão da conta de faturamento, sem solicitar e-mail. Isso não autoriza consumo pago, add-ons ou recursos recorrentes.

CLI Google 590.0.1 preparado em pasta ignorada, archive oficial com SHA-256 verificado; não havia sessão autenticada. Login manual e Project Ref Supabase solicitados. Script de budget e configuração versionada preparados, sintaxe/valores verificados; orçamento **ainda não aplicado**. Nenhum recurso remoto criado. Detalhes e passos manuais: [infraestrutura Alpha](../../docs/data/alpha-infrastructure-setup.md). Os itens abaixo registram a etapa anterior e permanecem pendentes salvo atualização explícita acima.

## Estado

**Sprint não concluída e Alpha não distribuível ainda.** Implementação local preparada; nenhuma infraestrutura remota criada, nenhum deploy, snapshot remoto ou APK preview gerado. Dependemos da identificação/configuração dos projetos, orçamento, credenciais locais e revisão de ativação. Não foi feito commit.

## Implementado

- FastAPI/Uvicorn isolados em `alpha_api`, quatro endpoints: POST location, POST feedback, health, ready. Mesmo serviço/H3/projeção; sem recalcular índice ou reasons. Sem HTTP dev server no container.
- JSON limitado a 2048 bytes, rejeição de querystrings, respostas sanitizadas, limite global 120/min/processo sem coletar IP. Health/readiness não entram nesse limite. Sem login; proteção contra abuso limitada e não distribuída.
- Dockerfile não-root e allowlists Docker/Cloud Build; apenas runtime, sem pipeline analítico ou dados.
- Nova migration independente de feedback. Role estreita, função SECURITY DEFINER com search_path fixo, tabela privada com RLS. Não recebe localização, H3, snapshot, IP, nome, e-mail, identificador ou texto livre. Motivo opcional por código; nenhuma correlação precisa.
- Preview APK interno configurado sem developmentClient, URL HTTPS obrigatória, POST JSON. Development continua compatível com GET local.
- Onboarding de três telas, persistindo somente indicador visto via AsyncStorage 2.2.0; privacidade; feedback Sim/Não + motivo. Apresentação aprovada preservada. Validação visual e testes específicos de lifecycle do onboarding ainda pendentes.

## Snapshot aprovado local validado (não reconciliado remotamente)

- snapshot_id: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`
- contract_version: `1.0.0`
- model_version: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`
- data_version: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`
- células: **1.475**; soma sample_size: **87.493**
- hash lógico: `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f`
- SHA-256 Parquet: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`
- referência: 2026-01-01 a 2026-08-31; geração: 2026-10-16T22:50:36Z.

O bundle existente foi lido e revalidado, sem modificar arquivo ou índice. No remoto, carregar inativo, comparar linhas/metadata/hash/contagens, revisar, e só então ativar explicitamente.

## Testes executados

- Correção do setup Supabase (27/10/2026): oito testes passaram. Causa reproduzida:
  `AttributeError` ao acessar `conn.info.ssl_in_use`; corrigido para
  `conn.pgconn.ssl_in_use`. Diagnósticos incluem classe/código/etapa/mensagem
  sanitizada; persistência condicionada ao código de saída zero do validator.
  Handshake TLS real com host e CA aprovados passou, sem enviar senha. Login direto
  `VERIFY_FULL_OK` confirmado pelo usuário; login/salvamento pelo script corrigido
  ainda aguardam a entrada local da credencial. Nenhuma configuração Supabase mudou.

- Suíte Python existente + transporte Alpha: **146 testes passaram sem skips** usando PostgreSQL local isolado.
- Teste adicional da nova migration feedback: **1 passou**, incluindo escrita pela função, rejeição de latitude extra e bloqueio SELECT/UPDATE/DELETE diretos; toda a transação foi revertida.
- Mobile: **37 testes passaram**, typecheck e lint passaram. Inclui preview POST sem querystring, rejeição de HTTP antes de enviar coordenadas e primeira abertura/dismissal persistente do onboarding com armazenamento artificial.
- Ainda faltam cobertura dedicada de onboarding/persistência/privacidade em renderização, reconciliação remota, container executável, auditoria do bundle preview e fluxos físicos sem servidores locais. Não simular esses resultados.

## Dependências e segurança

FastAPI 0.162.0, Uvicorn 0.54.0 e HTTPX 0.28.1 (testes) foram adicionados após verificar ausência no ambiente. Requisitos Alpha separados dos requisitos analíticos. H3 4.5.0 e psycopg 3.3.6 preservados. AsyncStorage adicionado via Expo SDK 57; nenhum upgrade de SDK.

[Revisão npm](cellphones_2026_alpha_npm_security.md): 11 avisos atuais, 6 moderate/5 high; classificação inicial de runtime/toolchain, diretas/transitivas e correções reportadas. Patches compatíveis e revisão final de explorabilidade ainda pendentes; nenhum audit fix --force. Avisos adicionais: Node MODULE_TYPELESS_PACKAGE_JSON e depreciação HTTPX no TestClient Starlette; testes passaram, sem ocultar warnings.

## Infra e validação física pendentes

URL remota: **não disponível**. Supabase: **não provisionado nesta execução**. Cloud Run/secret bindings/budgets/log exclusions: **não configurados**. gcloud, Supabase CLI e Docker não encontrados no PATH. Solicitados ID do projeto Google Cloud, região, projeto Supabase Alpha, orçamento e destinatário de alertas, sem pedir segredos no chat.

[Plano técnico](../../docs/data/alpha-release-v1.md): Session Pooler com SSL verify-full e validação da role real; guardrails propostos 0–1 instância, concorrência 8, timeout 20 s, 1 CPU/512 MiB. Propostas não são recursos aplicados. Alertas de budget não são teto financeiro. Necessário excluir access logs automáticos da infraestrutura antes de publicar para não persistir URL/IP de clientes.

Configurar Secrets backend fora do EAS; Maps Secret e URL pública no ambiente EAS preview. Gerar APK preview somente após gates de backend/segurança; conferir SHA-1 real e preservar restrição development. Smoke sintético remoto/local, depois teste físico com Metro e API local desligados. Não foram desligados nesta etapa para não interromper desenvolvimento sem um preview utilizável.
