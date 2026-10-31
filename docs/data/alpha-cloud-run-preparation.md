# Alpha — preparação revisável para Cloud Run

**Estado em 30/10/2026:** provisionamento autorizado e deploy privado validado.
Snapshot permanece inativo; não executar a ativação ou publicação sem nova
aprovação. [Relatório com URL, digest e evidências](../../data-pipeline/reports/cellphones_2026_alpha_private_deploy_validation.md).
Os passos abaixo foram a preparação usada; não recriar recursos ou repetir o
build (foi autorizado e executado apenas um).

Estado em 29/10/2026: persistência Supabase reconciliada e inativa; orçamento
preventivo criado. Este documento e o renderer são preparação local, não deploy.

## Configuração proposta

| Item | Valor |
| --- | --- |
| Projeto / região | `cuidado-ai` / `us-east4` |
| Serviço | `cuidado-ai-alpha` |
| Service account | `cuidado-ai-alpha-runtime@cuidado-ai.iam.gserviceaccount.com` |
| Imagem | `us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:DIGEST_REAL` |
| Escala | 0–1 instância no serviço e revisão |
| CPU / memória | 1 CPU / 512 MiB, CPU por requisição, startup boost desabilitado |
| Concorrência / timeout | 8 / 20 s |
| Processo | Uvicorn, um worker, usuário 10001, sem access logs |
| Transporte | HTTPS, POST JSON, sem latitude/longitude na URL |
| Acesso inicial | IAM de invocação habilitado; nenhuma concessão `allUsers` |

O Dockerfile inclui apenas o runtime. As allowlists `.dockerignore` e
`.gcloudignore` excluem dados, loaders, configuração administrativa e mobile.
Não há credencial owner no container.

## Secrets e TLS

Provisionamento ainda pendente. Criar credenciais distintas apenas para as roles
existentes `cuidado_ai_risk_reader` e `cuidado_ai_feedback_writer`, sem elevar
privilégios. Manter Session Pooler, porta 5432, database postgres e login
`<role>.mfhwvdpowqmhypugaplr`. Validar cada login com TLS e identidade SQL antes de
disponibilizar ao runtime. Não transportar `RISK_ALPHA_ADMIN_DSN`.

| Secret planejado | Destino |
| --- | --- |
| `cuidado-ai-alpha-reader-dsn` | `RISK_READER_DATABASE_URL` |
| `cuidado-ai-alpha-feedback-dsn` | `FEEDBACK_DATABASE_URL` |
| `cuidado-ai-alpha-supabase-ca` | `/var/run/secrets/supabase/prod-ca-2021.crt` |

DSNs remotas precisam de `sslmode=verify-full` e `sslrootcert` apontando para esse
caminho Linux montado, usando o mesmo CA aprovado. Não copiar o caminho Windows
para o container. O CA não é senha, mas permanece fora do Git e da imagem como
solicitado. A service account recebe Secret Accessor apenas nesses recursos,
nunca no projeto inteiro. Versões de secrets são numéricas e fixadas, sem latest.
Senhas não devem ser digitadas em argumentos, chat, arquivos versionados ou EAS.

## Renderização local

Após existir uma imagem real e versões verificadas dos secrets:

```powershell
& data-pipeline/.venv-spatial/Scripts/python.exe scripts/alpha/render_cloud_run.py `
  --image 'us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:DIGEST_REAL' `
  --reader-version 1 --feedback-version 1 --ca-version 1
```

Substituir digest e versões pelos valores efetivos. O placeholder é rejeitado.
Saída: `data-pipeline/local/alpha/cloud-run-service.json`, ignorada pelo Git.
O script não acessa a cloud, não cria secrets e não faz deploy. JSON é uma
representação do manifesto YAML v1; conferir via validação do provedor antes de
aplicar quando o provisionamento estiver autorizado.

Startup/liveness usam `/health`. `/ready` confirma banco e snapshot ativo e retorna
503 enquanto o snapshot estiver inativo; não atrelar restart do processo à revisão
humana dos dados. A aprovação da ativação é uma etapa separada da carga.

## Etapas ainda necessárias

1. Revisar custos de Cloud Run, build, armazenamento da imagem, secrets e tráfego
   no contexto da meta R$ 0. Obter aprovação explícita antes de provisionar.
   O alerta R$ 10 não é teto nem autorização de despesa.
2. Preparar credenciais mínimas, APIs, registry com retenção limitada, build e
   service account. Não criar load balancer, domínio, VPC connector ou instância
   mínima para este Alpha.
3. Antes de qualquer smoke remoto, excluir request logs automáticos
   `run.googleapis.com/requests` dos sinks/buckets relevantes para evitar retenção
   de IP/URL. Não habilitar logging de corpo, headers ou tracing de localização.
4. Build real do Dockerfile e smoke isolado; renderer com digest/versões reais;
   validação do manifesto no provedor. Deploy inicial privado com IAM.
5. Testar `/health`, `/ready` e POST com localização sintética, logs sanitizados e
   leitura por role mínima. Sem ativação, esperar `NO_ACTIVE_SNAPSHOT`.
6. Ativar apenas após revisão do [relatório reconciliado](../../data-pipeline/reports/cellphones_2026_alpha_persistence.md).
   Revalidar assessment e permissões. Abertura para usuários Alpha também deve ser
   explícita; ausência de autenticação de produto não autoriza publicação imediata.
7. Gerar preview APK com URL HTTPS, conferir assinatura/Maps e testar no aparelho
   com Metro/API local desligados.

Referências oficiais consultadas: [manifesto Cloud Run v1](https://docs.cloud.google.com/run/docs/reference/yaml/v1),
[contrato do container](https://docs.cloud.google.com/run/docs/container-contract),
[CPU por requisição e startup boost](https://docs.cloud.google.com/run/docs/configuring/services/cpu).
