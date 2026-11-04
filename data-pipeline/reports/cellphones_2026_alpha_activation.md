# Sprint 2.6 — ativação aprovada e smoke privado

Concluído em **30/10/2026**, aproximadamente 22:03 BRT. Ativação humana
explicitamente autorizada apenas para o snapshot abaixo. Cloud Run permanece
privado; esta etapa não autoriza Preview APK, testers ou publicação.

## Identidade e transição

`snapshot_id`: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`

| Verificação | Antes | Após commit |
| --- | --- | --- |
| `is_complete` | true | true |
| `is_active` | false | true |
| Snapshots ativos | 0 | 1, somente o ID autorizado |
| Células | 1.475 | 1.475 |
| Células distintas | 1.475 | 1.475 |
| Soma `sample_size` | 87.493 | 87.493 |
| Conteúdo integral reconciliado | Idêntico ao aprovado | Idêntico ao aprovado |

Versões e hashes conferidos antes e depois:

- `contract_version`: `1.0.0`.
- `reasons_version`: `1.0.0`.
- `model_version`: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`.
- `data_version`: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`.
- Hash lógico: `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f`.
- SHA-256 Parquet: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`.

Usada a função existente `risk_private.activate_snapshot`, sem mudar migrations
ou lifecycle. As pré-condições e a reconciliação integral foram repetidas dentro
da mesma transação, sob o lock de ativação e lock da tabela de snapshots.
Depois da chamada, constraints e reconciliação foram verificadas antes do commit;
uma leitura independente após commit reconfirmou o estado.

**Único campo alterado: `is_active`.** Comparação do cabeçalho completo confirmou
que nenhum outro metadado, inclusive `created_at`, mudou. Assessments, reasons,
NULLs e demais campos permanecem idênticos. Nenhum INSERT, carga, regeneração,
recálculo ou duplicação ocorreu nesta etapa.

## Smoke remoto autenticado

URL: https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app

Revisão preservada: `cuidado-ai-alpha-00001-fdl`.
POST JSON com o ponto sintético aprovado; token IAM somente em memória.
Não foram registrados request body ou coordenadas nos logs/artefatos de execução.

| Chamada | HTTP | Resultado | Roundtrip observado | Duração interna no log |
| --- | --- | --- | --- | --- |
| GET `/health`, IAM | 200 | ALIVE | 5.514,66 ms | 1,27 ms |
| GET `/ready`, IAM | 200 | READY | 416,76 ms | 223,36 ms |
| POST `/v1/risk/location`, IAM | 200 | ASSESSMENT_AVAILABLE | 265,10 ms | 76,16 ms |
| GET `/health`, anônimo | 403 | IAM exige autenticação | Não usada na comparação | — |

A primeira chamada teve latência maior. Os valores são de uma única sequência
sintética, incluem rede/TLS no roundtrip e não são benchmark representativo de
produção. Não foi atribuído esse atraso a uma causa sem medição adicional, nem
alterada a escala para reduzi-lo.

## Comparação com o baseline local

Baseline obtido do **bundle local aprovado**, usando o serviço de consulta e a
função canônica H3 r9 → parent r8 existentes. Nenhuma fórmula foi reexecutada.
A comparação entre a projeção mobile local e o JSON remoto foi exata, não apenas
arredondada. Os valores aproximados fornecidos na aprovação também conferem.

| Escopo | Baseline local | Resposta remota | Diferença | Confidence |
| --- | --- | --- | --- | --- |
| Overall | 85.49618320610686 | 85.49618320610686 | 0 | MEDIUM |
| Theft | 76.2448132780083 | 76.2448132780083 | 0 | MEDIUM |
| Robbery | 52.176015473887816 | 52.176015473887816 | 0 | MEDIUM |

Contrato mobile `1.0.0`, referência `2026-01-01` a `2026-08-31`, status
`ASSESSMENT_AVAILABLE`. Disclaimer preservado: índices representam concentração
histórica relativa, não probabilidade de crime ou chance de vitimização.

Os reasons não atravessam a projeção mobile. Foram comparados separadamente
através da role mínima de leitura e do serviço interno: **igualdade exata**,
incluindo snapshot_id, versões e reasons `[]` nos três escopos deste ponto.
Nenhuma razão foi recalculada ou transformada em texto de apresentação.

## Segurança e logs

Hashes das especificações Cloud Run, annotations, políticas IAM do projeto/serviço
e políticas dos sinks são idênticos antes/depois. Mesma imagem, revisão, env refs,
escala e política de logs. Sem allUsers/allAuthenticatedUsers; teste anônimo 403.
Guardrails preservados: 0–1 instância, 1 CPU, 512 MiB, concorrência 8, timeout 20 s.
Nenhum novo recurso, API, secret, build, deploy ou alteração de IAM nesta etapa.

Consulta paginada após o smoke confirmou **zero request logs automáticos retidos**.
Os logs efetivos dos requests contêm somente os campos permitidos:

```json
{"request_id":"14f3cea0-1ea7-4bb5-821d-e669208d28c1","endpoint":"health","status":200,"duration_ms":1.27}
{"request_id":"20a11291-8bbc-4683-9618-6ea29f657dee","endpoint":"ready","status":200,"duration_ms":223.36}
{"request_id":"1a221aea-f004-4859-b87d-b39b0d46d4c8","endpoint":"location","status":200,"duration_ms":76.16}
```

Sem coordenadas, body, headers, DSNs ou dados de usuário nesses logs. Políticas
existentes de auditoria administrativa do provedor não foram alteradas.

## Testes, evidências e revisão

- **25 testes de persistência passaram** em PostgreSQL local isolado, com dados
  artificiais. Incluem ativação protegida, rejeição de conteúdo divergente,
  rejeição de nova ativação quando o estado inicial diverge e rollback se a
  checagem pós-ativação falhar antes do commit.
- Revalidação real antes/depois e smoke remoto passaram.
- `git diff --check` passou; aviso de normalização LF/CRLF no arquivo de testes.
- Evidências sanitizadas ignoradas pelo Git: `snapshot-activation-*.json`,
  `activation-cloud-preflight.json`, `active-snapshot-smoke.json`,
  `active-snapshot-logs.json`, sob `data-pipeline/local/alpha/`.
- **Nenhuma divergência** de conteúdo, índices, reasons, contrato ou configuração.

Risk Engine, H3, presentation policy e mobile preservados. Nenhum commit.
**Parado para revisão humana antes de qualquer abertura de acesso ou Preview APK.**
