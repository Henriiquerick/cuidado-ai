# Sprint 2.6 — deploy privado validado

Concluído em **30/10/2026**, America/Sao_Paulo. Esta etapa termina no deploy
privado validado com **snapshot inativo**, aguardando aprovação para ativação.

## Serviço e imagem

- URL: https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app
- Projeto/região: `cuidado-ai` / `us-east4`.
- Revisão: `cuidado-ai-alpha-00001-fdl`.
- Imagem: `us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:f66f3d018a5497e0466a8e4a8461ab1447bac6de4662567cb6b927a1f4179ed1`.
- Tamanho no registry: **60.277.607 bytes**, aproximadamente 57,5 MiB.
- IAM de invocação habilitado. Sem `allUsers` ou `allAuthenticatedUsers` no
  serviço/projeto. Requisição anônima testada: **403**.

| Guardrail efetivo conferido | Valor |
| --- | --- |
| Instâncias mínimas / máximas | 0 / 1 |
| CPU / memória | 1 / 512 MiB |
| Concorrência / timeout | 8 / 20 segundos |
| CPU | Por requisição; startup boost desabilitado |
| Processo | Um worker Uvicorn, UID 10001, sem access logs |
| Startup/liveness | `/health`, independente da ativação do snapshot |

## Recursos e credenciais

Criados: service account `cuidado-ai-alpha-runtime@cuidado-ai.iam.gserviceaccount.com`,
Artifact Registry `projects/cuidado-ai/locations/us-east4/repositories/alpha`,
serviço Cloud Run privado e três secrets com réplica em `us-east4`:

| Secret | Destino no runtime | Versão |
| --- | --- | --- |
| `cuidado-ai-alpha-reader-dsn` | `RISK_READER_DATABASE_URL` | 1, ENABLED |
| `cuidado-ai-alpha-feedback-dsn` | `FEEDBACK_DATABASE_URL` | 1, ENABLED |
| `cuidado-ai-alpha-supabase-ca` | `/var/run/secrets/supabase/prod-ca-2021.crt` | 1, ENABLED |

Secret Accessor concedido à conta de runtime apenas nesses três recursos.
Nenhum grant no nível do projeto foi encontrado para essa identidade.
Os logins `cuidado_ai_risk_reader` e `cuidado_ai_feedback_writer` foram validados
antes do deploy via Session Pooler 5432, `verify-full` e CA aprovado: identidade
SQL correta, sem privilégios administrativos, memberships ou acesso direto às
tabelas privadas. Teste da função de feedback revertido, sem persistir linha.

Senhas geradas em memória, verificadores SCRAM calculados no cliente, upload dos
valores diretamente ao Secret Manager. Nenhum DSN/senha em arquivos locais,
argumentos CLI, relatórios, imagem, mobile ou EAS. `RISK_ALPHA_ADMIN_DSN` não foi
enviada ao Google Cloud/runtime.

Não foram criados load balancer, domínio, VPC connector, banco adicional, Cloud
SQL, pool privado de build ou instância mínima. Identidades gerenciadas dos
serviços Google são infraestrutura do provedor, distintas das contas do projeto.

## Build único e auditoria real

Build `7d72adc3-1db9-48b0-bcf6-cdedc9e31c85`: **SUCCESS**, `us-east4`,
`E2_STANDARD_2`, timeout 600 s, duração aproximada **24,81 segundos**.
Uma submissão anterior foi rejeitada por tamanho de argumento antes de criar
qualquer build; a listagem confirmou zero builds naquele momento. Foi executado
**um único build**, sem retry após sua execução.

Conta temporária `cuidado-ai-alpha-build`: somente Artifact Registry Writer no
repositório Alpha e Logs Writer no projeto. **Grants removidos e conta excluída**
após a conclusão, com ausência conferida novamente. Runtime nunca recebeu
permissão de build/escrita no registry.

Contexto de 14 arquivos/23.609 bytes, allowlist explícita e hashes individuais.
Fonte inline, sem bucket adicional. Dockerfile sem secrets ou build arguments de
credenciais. A terceira etapa executou a imagem real e confirmou `image_audit: PASS`:

- Arquivos em `/app` idênticos aos arquivos aprovados por SHA-256.
- Nenhum raw, Parquet, Excel SSP, loader administrativo, `.env`, mobile ou relatório
  no conteúdo da aplicação.
- UID não-root 10001 e nenhuma variável de credencial incorporada à imagem.
- Importação do runtime/H3 e conjunto de quatro rotas esperadas.

Build referenciado por tag de hash da fonte; deploy usa exclusivamente o digest.
Nenhuma tag `latest` foi usada para o runtime.

## Smoke com snapshot inativo

Executado aproximadamente às 12:26 BRT. Token IAM somente em memória; localização
sintética `(-23.559, -46.615)` enviada em POST JSON.

| Teste | HTTP | Resultado |
| --- | --- | --- |
| GET `/health`, anônimo | 403 | Acesso privado confirmado |
| GET `/health`, IAM | 200 | `ALIVE` |
| GET `/ready`, IAM | 503 | `NOT_READY` |
| POST `/v1/risk/location`, IAM | 503 | `NO_ACTIVE_SNAPSHOT` |

Resposta de risco:

```json
{
  "contract_version": "1.0.0",
  "status": "NO_ACTIVE_SNAPSHOT",
  "reference": {"start": null, "end": null},
  "overall": null,
  "theft": null,
  "robbery": null,
  "disclaimer": "Índices representam concentração histórica relativa. Não representam probabilidade de crime ou chance de vitimização."
}
```

Os 503 são o resultado deliberado do lifecycle. A resposta semântica do POST
confirma leitura do banco sem snapshot ativo; indisponibilidade permanece NULL.

## Logs e privacidade

Exclusão `cuidado-ai-alpha-request-metadata` no sink `_Default`, limitada aos
request logs automáticos desse serviço. `_Required` é audit-only e não foi
alterado. O projeto não possui ancestral com sinks agregados a revisar.

Consulta paginada após o smoke: **zero request logs automáticos retidos**.
Os logs da aplicação dos três requests contêm exatamente os quatro campos
esperados, sem coordenadas, body, headers, IP, DSN ou feedback:

```json
{"request_id":"2689d5e1-1002-4248-95ce-3984a84b9fb9","endpoint":"health","status":200,"duration_ms":0.77}
{"request_id":"c89033dd-6d7d-41da-8a4b-73b05d237c42","endpoint":"ready","status":503,"duration_ms":354.45}
{"request_id":"2106149c-c75f-4e86-89de-d25c0ceafbf4","endpoint":"location","status":503,"duration_ms":62.82}
```

Durações internas de três requests sintéticos, não benchmark de produção ou
latência end-to-end. Auditoria administrativa obrigatória do Google é preservada;
a exclusão não promete ausência de metadados em todo sistema interno do provedor.

## Snapshot preservado

Revalidação pós-deploy: **1.475 células**, soma `sample_size` **87.493**,
`is_complete=true`, `is_active=false`, **zero snapshots ativos**. Conteúdo integral,
versões e hashes idênticos ao bundle aprovado:

- `snapshot_id`: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`.
- `contract_version`: `1.0.0`.
- `model_version`: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`.
- `data_version`: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`.

Risk Engine, índices, snapshot, presentation policy e H3 r9 → parent r8 não foram
alterados ou regenerados.

## APIs, custos e testes

APIs habilitadas: `artifactregistry.googleapis.com`, `iam.googleapis.com`,
`run.googleapis.com`, `secretmanager.googleapis.com`, `cloudbuild.googleapis.com`
e `cloudresourcemanager.googleapis.com` (necessária à verificação IAM).
APIs preexistentes, inclusive Maps e budget, preservadas. Sem scanning pago de
imagens ou serviço adicional de banco.

Budget **R$ 10/mês** preservado; meta operacional próxima de R$ 0. O orçamento é
alerta, não bloqueio. Build em configuração elegível à franquia promocional:
24,81 s equivaleriam a cerca de **US$ 0,0025 antes de franquias**, a US$ 0,006/min.
Imagem 57,5 MiB e três versões de secrets abaixo das franquias nominais de 0,5 GiB
e seis versões. Cloud Run usado apenas no smoke privado, min instances 0.
Outros projetos compartilham franquias; fatura liquidada em BRL não verificada.
Não se declara custo efetivo zero.

Fontes: [Cloud Build](https://cloud.google.com/build/pricing),
[Artifact Registry](https://cloud.google.com/artifact-registry/pricing),
[Secret Manager](https://cloud.google.com/secret-manager/pricing),
[Cloud Run](https://cloud.google.com/run/pricing).

- Suíte Python completa: **162 testes passaram**, sem skips.
- Após ajuste da paginação de logs: **3 testes focados passaram**, incluindo
  regressão para página vazia com nextPageToken.
- Três etapas do build real passaram, incluindo auditoria da imagem.
- Smoke privado e verificações remotas de IAM, logs e secrets passaram.
- Warning preexistente: depreciação HTTPX/Starlette no TestClient; sem falhas.
- Evidências sanitizadas em `data-pipeline/local/alpha/`, ignoradas pelo Git.

**Parado antes da ativação, aguardando aprovação humana explícita.** Sem
allUsers, Preview APK, testers, nova feature ou commit. A Sprint 2.6 completa tem
etapas posteriores; o deploy privado com snapshot inativo está validado.
