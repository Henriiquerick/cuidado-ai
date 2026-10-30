# Sprint 2.6 — persistência Alpha e preparação Cloud Run

Verificação de 29/10/2026 (America/Sao_Paulo). Supabase Free existente:
`mfhwvdpowqmhypugaplr`, East US / North Virginia. O snapshot está completo e
**inativo**, aguardando revisão humana. Nenhum endpoint remoto foi publicado.

## Resultado remoto

| Verificação | Resultado |
| --- | --- |
| Migrations SQL | 4 aplicadas, arquivos existentes preservados |
| Células persistidas | 1.475 / 1.475 |
| Soma de `sample_size` | 87.493 / 87.493 |
| Comparação de todos os campos do contrato | Idênticos ao bundle aprovado |
| `is_complete` | `true` |
| `is_active` | `false` |
| Snapshots ativos | 0 |
| Retry de carga | `already_loaded`, sem duplicação |
| Consulta operacional com snapshot inativo | Zero linhas |
| Acesso direto às tabelas por roles de runtime/mobile | Negado nos checks de privilégios |

87.493 é a soma dos eventos agregados representados pelo serving. Não foram
carregados eventos individuais, BOs, coordenadas SSP, endereços ou dados brutos.
Índices, reasons, NULLs, versões e semântica H3 foram preservados.

## Identidade reconciliada

- `snapshot_id`: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`
- `contract_version`: `1.0.0`
- `reasons_version`: `1.0.0`
- `model_version`: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`
- `data_version`: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`
- Referência: `2026-01-01` a `2026-08-31`.
- Geração do snapshot: `2026-10-16T22:50:36Z`.
- SHA-256 lógico: `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f`.
- SHA-256 Parquet: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`.

## Migrations e segurança

Aplicadas em uma transação, na ordem:

1. `20261021000100_risk_persistence.sql`
2. `20261021000200_risk_snapshot_lifecycle.sql`
3. `20261022000100_location_risk_query.sql`
4. `20261023000100_product_feedback.sql`

O runner offline `scripts/alpha/prepare_supabase.py` registra nome/hash em
`alpha_operations.migration_history`, privado e com RLS. Esse registro não é o
histórico nativo do Supabase CLI; não misturar runners sem reconciliar históricos.
Retry com hashes iguais não reaplica SQL; histórico divergente ou schemas
preexistentes sem registro interrompem o processo.

As roles `cuidado_ai_risk_reader` e `cuidado_ai_feedback_writer` continuam
`NOLOGIN`, sem superuser, CREATEDB, CREATEROLE, INHERIT ou BYPASSRLS. Logins e
secrets de runtime ainda não foram provisionados. `anon`, `authenticated` e
`service_role` não possuem USAGE nos schemas privados verificados. As roles de
runtime não possuem acesso direto às tabelas; usam funções estreitas.

## Precisão do transporte

O servidor remoto apresentou `extra_float_digits=0`. Isso arredondava a
representação textual de float8 devolvida ao cliente: 832 índices overall, 442
theft e 473 robbery divergiam na reconciliação exata. A tentativa foi revertida
integralmente e o banco permaneceu sem snapshot parcial.

O runner e o adapter Alpha passaram a executar `SET extra_float_digits = 3`
somente nas suas sessões. Isso preserva a representação integral dos valores
armazenados; não altera fórmulas, índices, migrations, configuração global do
banco ou snapshot. A carga seguinte passou na comparação integral. Teste
artificial reproduz o arredondamento, confirma rollback e verifica igualdade
exata com a precisão de transporte adequada.

O manifest original não era legível pelo usuário Windows do processo autorizado
de rede. Foram copiados somente manifest e Parquet de serving para uma pasta
local ignorada, com igualdade byte a byte e hashes aprovados conferidos. Nenhum
arquivo original foi modificado.

## Cloud Run e custos

Projeto `cuidado-ai`, região planejada `us-east4`. Em 29/10 o faturamento foi
confirmado habilitado, com conta aberta em BRL. O orçamento
`cuidado-ai-alpha-preventivo` foi criado e relido: R$ 10/mês, escopo apenas
`projects/316236777381`, alertas de gasto corrente em 50/80/100%, antes de créditos,
destinatários padrão habilitados e nenhum canal de e-mail personalizado.
Orçamento é alerta, não bloqueio de cobrança nem autorização para gastar.

`scripts/alpha/render_cloud_run.py` prepara localmente um manifesto com imagem
por digest, versões explícitas de secrets, service account dedicada, CA montado,
IAM de invocação habilitado, 0–1 instância, 1 CPU/512 MiB, concorrência 8 e timeout
20 s. Não executa build/deploy nem concede acesso público.

Não foram criados Cloud Run, Artifact Registry, secrets ou service account.
Não foram habilitadas APIs de runtime. A meta R$ 0 foi preservada como restrição;
recursos com possibilidade de cobrança exigem aprovação explícita. Detalhes em
[preparação Cloud Run](../../docs/data/alpha-cloud-run-preparation.md).

## Testes e limites

- Suíte Python: **158 testes passaram**, sem skips, incluindo PostgreSQL local
  isolado, migrations, rollback, idempotência e precisão float8.
- Dois testes adicionais do manifesto Cloud Run passaram: rejeição de tags
  mutáveis/destino incorreto e versões de secrets não fixadas; ausência de owner,
  credenciais inline e concessão pública.
- Revalidação remota somente leitura passou; evidência sanitizada em
  `data-pipeline/local/alpha/remote-reconciliation.json` (ignorada pelo Git).
- `git diff --check` passou. Avisos de conversão LF/CRLF em arquivos do workspace.
- Warning existente: depreciação de HTTPX no TestClient Starlette; sem falhas.
- Docker não encontrado no PATH; build/execução real do container não verificados.
- Sem nova execução de testes físicos mobile nesta etapa de persistência.

Pendentes: revisão/ativação explícita do snapshot, credenciais mínimas de runtime,
aprovação de provisionamento, build real, filtros de logs de infraestrutura,
smoke HTTPS, APK preview e validação física sem servidores locais.
Sprint 2.6 ainda não concluída. Nenhum commit realizado.
