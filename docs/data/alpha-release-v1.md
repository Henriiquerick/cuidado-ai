# Alpha Release v1 — validação do Preview

Estado atual em 31/10/2026: comentário validado na nova revisão privada e API
reaberta após os testes. Snapshot e escala preservados. Novo Preview auditado,
instalado e aberto no Redmi; teste standalone pelo usuário pendente. Sem testers.
[Evidências atuais](../../data-pipeline/reports/cellphones_2026_alpha_preview_validation.md).
As seções abaixo descrevem fases anteriores.

Estado atualizado em 30/10/2026: snapshot ativado por aprovação humana explícita;
smoke privado com health/ready/assessment 200 e igualdade exata com o baseline.
Cloud Run continua privado e sem testers ou Preview APK.
[Relatório de ativação](../../data-pipeline/reports/cellphones_2026_alpha_activation.md).
Os registros de snapshot inativo abaixo são históricos.

Atualização de 30/10/2026: backend **implantado privadamente por IAM**, com imagem
auditada por digest, guardrails conferidos e smoke validado com snapshot inativo.
Ativação/publicação/testers/Preview APK não autorizados nesta etapa.
[URL e evidências](../../data-pipeline/reports/cellphones_2026_alpha_private_deploy_validation.md).
As referências abaixo à ausência de deploy descrevem o planejamento anterior.

Atualização de 29/10/2026: projeto Google `cuidado-ai`, Cloud Run preparado para **us-east4**, próximo ao Supabase Free **Cuidado-Ai-Alpha / East US–North Virginia**. Snapshot reconciliado e inativo, com 1.475 células e soma sample_size 87.493. Alerta R$ 10/mês criado com destinatários padrão; não é autorização de despesa. Meta de custo adicional R$ 0, sem upgrade Pro. Recursos com custo recorrente exigem aprovação explícita. Consulte a [preparação revisável](alpha-cloud-run-preparation.md).

## Fronteiras

Preview APK → HTTPS Cloud Run → `assess_location` → função PostgreSQL aprovada.
O mesmo `location_to_serving_cell` e a projeção mobile são reutilizados. O container não inclui Risk Engine, loaders, dados, schemas analíticos ou administração. Development continua no transporte GET local; preview exige HTTPS e POST JSON. Não há conversão H3 no HTTP/mobile.

## Contrato HTTP

- `POST /v1/risk/location`, JSON com exatamente `latitude` e `longitude`, numéricos finitos e limites globais. Retorno mobile v1 e status existentes (200/400/503).
- `POST /v1/feedback`, JSON com `helpful` boolean, `reason_code` nullable, `app_version` (1–32 caracteres numéricos, ponto/hífen), `platform` android/ios, `assessment_status` conhecido. Resposta 201 `{"status":"RECEIVED"}`.
- Motivos: NOT_UNDERSTOOD, INCORRECT_DATA, MORE_DETAILS, MAP_UNHELPFUL, USEFUL, OTHER. Explicação opcional por motivo; comentário livre não suportado (rejeitado), para minimizar coleta acidental de dados pessoais.
- `GET /health`: processo. `GET /ready`: banco e snapshot ativo.
- Sem GET de localização, docs, OpenAPI ou rotas administrativas no Alpha. Querystrings são rejeitadas. Corpo máximo 2048 bytes, leitura em até 10 s, limite global por processo de 120 requisições/minuto (sem coletar IP). Não é proteção forte contra abuso; múltiplas instâncias multiplicam o limite.

## Banco remoto e lifecycle

Supabase exclusivo Alpha Free (East US–North Virginia), ref `mfhwvdpowqmhypugaplr`. Quatro migrations aplicadas em transação; snapshot completo e inativo reconciliado. Nenhuma migration antiga foi alterada. As roles `cuidado_ai_risk_reader` e `cuidado_ai_feedback_writer` existem com NOLOGIN; credenciais mínimas de runtime ainda precisam ser provisionadas fora do Git. Runtime não recebe owner.

Decisão inicial: **Session Pooler IPv4 porta 5432**, com conexão curta por consulta, sem pool local, `prepare_threshold=None`. O adapter existente valida identidade de sessão e usa SET; Transaction Pooler não é intercambiável com essas premissas. A string de login Supavisor usa `role.project-ref`; validar que `current_user/session_user` retornam a role esperada em teste remoto. SSL `verify-full`, com CA confiável (`sslrootcert` configurado localmente/secret ou trust store apropriado); nunca sslmode disable/prefer. Validar com servidor remoto antes do deploy.

Usar o loader existente offline com variável de owner exclusiva Alpha. Não enviar diretório processed inteiro: somente export serving agregado e manifest. Sequência: migrate → load inativo → reconcile → revisão humana → activate. Exigir 1.475 células, soma sample_size 87.493, snapshot_id/versões/hash lógico idênticos ao bundle aprovado. Não ativar antes da revisão. Não há owner/loader no container.

## Container e Cloud Run

Dockerfile não-root, Python 3.12, Uvicorn 1 worker, PORT, shutdown gracioso 8 s. Não publicar `http.server`. `.dockerignore` e `.gcloudignore` usam allowlist para excluir dados/secrets também do upload de build.

Parâmetros iniciais propostos (ainda NÃO aplicados): min instances 0, max instances 1, concurrency 8, timeout 20 s, 1 CPU, memória 512 MiB, cobrança por requisição. Limites de instâncias e budgets não são teto financeiro absoluto; acompanhar solicitações, build, banco, Maps e tráfego. Definir orçamento e destinatários com o proprietário antes de configurar alertas 50/80/100%. Sem aumento automático de recursos.

Service account exclusiva sem permissões administrativas; somente Secret Accessor sobre as duas versões de secrets necessárias: `RISK_READER_DATABASE_URL` e `FEEDBACK_DATABASE_URL`. Não transportar secrets em argumentos de shell, imagem ou EAS. IAM público apenas para invocação dos endpoints Alpha após revisão do deploy.

Uvicorn sem access logs; log da aplicação contém somente request_id gerado no servidor, endpoint lógico, HTTP status e duração. Não body, query, headers, DSN, SQL ou comentário. **Antes de liberar acesso remoto, excluir os request logs automáticos `run.googleapis.com/requests` de todos os sinks/buckets relevantes**, pois podem conter URL/IP enviados por clientes. Não habilitar captura de corpo/tracing. Verificar efetivamente Cloud Logging no smoke test; a aplicação sozinha não controla logs do provedor.

## Preview

EAS `preview`: APK interno, developmentClient false, ambiente preview, `EXPO_PUBLIC_APP_ENV=preview`. Configurar URL pública HTTPS Alpha e Secret Maps no ambiente preview; não presumir herança do development. Credenciais PostgreSQL nunca vão ao EAS. Desenvolvimento diário permanece no perfil development.

Após build, conferir package e SHA-1 do APK real, comparar com restrição Google; adicionar fingerprint preview se diferente, sem remover development. Preview inclui onboarding persistente (somente indicador visto), privacidade e feedback. Novo módulo AsyncStorage exige novo binário; development atual não carrega o módulo enquanto APP_ENV não for preview.

## Gates ainda pendentes

Infra/SSL/roles remotas; migration feedback em banco real; reconciliation e revisão/ativação; budgets e filtros reais de logs; build de container; smoke remoto sintético (-23.559, -46.615); audit do bundle preview; APK real/SHA-1; teste com Metro/API local desligados; instalação externa. Não considerar Sprint 2.6 concluída antes desses gates.

## Referências consultadas

- [Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Prepared statements](https://supabase.com/kb/troubleshooting/disabling-prepared-statements-qL8lEL)
- [FastAPI containers](https://fastapi.tiangolo.com/deployment/docker/)
- [Cloud Run container contract](https://docs.cloud.google.com/run/docs/container-contract)
- [Cloud Run maximum instances](https://docs.cloud.google.com/run/docs/configuring/max-instances-limits)
