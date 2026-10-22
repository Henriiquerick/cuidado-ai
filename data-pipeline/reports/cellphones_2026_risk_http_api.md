# Internal Risk Query HTTP API — Sprint 2.3

Validação local em **22/10/2026**, benchmark às **13:13:07 (America/Sao_Paulo)**. Python 3.12, h3 4.5.0 e psycopg 3.3.6 existentes. Nenhuma dependência instalada. Código em [risk_http](../src/risk_http/), [documentação operacional](../../docs/data/risk-query-http-v1.md) e [contrato mantido](../../contracts/location-risk-query.v1.schema.json).

## Endpoint e demonstração

```http
GET http://127.0.0.1:8080/v1/risk/location?lat=-23.559&lon=-46.615
```

Resposta real **HTTP 200**, `Content-Type: application/json`, `Cache-Control: no-store`, com `X-Request-ID` gerado pelo servidor:

```json
{
  "contract_version": "1.0.0",
  "serving_contract_version": "1.0.0",
  "reasons_version": "1.0.0",
  "snapshot_id": "767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2",
  "h3_cell": "88a8100c29fffff",
  "h3_resolution": 8,
  "reference_start": "2026-01-01",
  "reference_end": "2026-08-31",
  "status": "ASSESSMENT_AVAILABLE",
  "overall": {"index": 85.49618320610686, "confidence": "MEDIUM", "reasons": []},
  "theft": {"index": 76.2448132780083, "confidence": "MEDIUM", "reasons": []},
  "robbery": {"index": 52.176015473887816, "confidence": "MEDIUM", "reasons": []},
  "model_version": "risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296",
  "data_version": "sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390"
}
```

O ponto é sintético, o mesmo teste de borda da Sprint 2.2.1. A API consultou o parent r8 canônico por meio do serviço existente. Não retornou r9 intermediário, SQL, credenciais, dados de amostra ou eventos individuais. **Os índices são avaliações históricas relativas, não probabilidades de vitimização.**

`GET /health` retornou **200 / ALIVE** e `GET /ready` retornou **200 / READY**. Health não consulta PostgreSQL; readiness usa a função restrita via serviço para verificar conexão e snapshot ativo, sem retornar seus detalhes.

Foi iniciado um processo local em segundo plano para revisão em `127.0.0.1:8080`. PID da execução: **22468**, registrado em `data-pipeline/local/risk-http/server.pid`; logs somente locais em `requests.log`, ambos ignorados pelo Git. Não há serviço de autostart nem porta pública. O benchmark utiliza outro servidor efêmero e o encerra ao terminar.

## Política HTTP

| Status de domínio | HTTP |
| --- | ---: |
| ASSESSMENT_AVAILABLE | 200 |
| ASSESSMENT_PARTIAL | 200 |
| CELL_NOT_OBSERVED | 200 |
| INVALID_LOCATION | 400 |
| NO_ACTIVE_SNAPSHOT | 503 |

Respostas de domínio preservam integralmente o contrato. Célula não observada é resultado normal e não implica segurança. Falhas de banco usam 503/SERVICE_UNAVAILABLE e erros inesperados 500/INTERNAL_ERROR em envelope genérico `error.code`, sem fingir ausência de snapshot. Rotas desconhecidas: 404; métodos de escrita: 405; origem CORS não permitida: 403.

## Benchmark local

100 chamadas sequenciais por cenário, alternando três pontos sintéticos, incluindo célula não observada. Banco aquecido. Toda resposta HTTP foi comparada integralmente ao resultado do serviço para a mesma localização e snapshot; nenhuma divergência.

| Cenário | Mediana | p95 | Máximo |
| --- | ---: | ---: | ---: |
| Serviço, conexão PostgreSQL já aberta | 0,278 ms | 0,414 ms | 0,677 ms |
| Serviço, nova conexão PostgreSQL por chamada | 33,294 ms | 142,091 ms | 145,559 ms |
| Roundtrip HTTP, nova conexão HTTP e PostgreSQL | 33,962 ms | 143,587 ms | 150,101 ms |

O ciclo de conexão da API corresponde à segunda linha, não à primeira. A diferença de medianas entre HTTP e serviço com nova conexão foi aproximadamente 0,668 ms nesta execução; não é uma medição isolada e universal do overhead HTTP. O p95 alto da abertura de conexão permaneceu visível, sem exclusão de observações. Não se mediu produção, rede remota, capacidade concorrente ou carga sustentada.

A conexão curta evita estado/cursor compartilhado entre threads e foi mantida nesta API mínima. Os resultados justificam avaliar pooling em etapa posterior se houver meta de latência/concor­rência; não foi introduzido cache ou alterado o serviço nesta sprint.

Artefato reproduzível: `data/processed/query/http_benchmark.json`, ignorado pelo Git. Comando: `python data-pipeline/scripts/benchmark_risk_http.py`, com somente `RISK_READER_DATABASE_URL` configurada.

## Testes e segurança

**134 testes passaram, sem skips**, incluindo os 120 existentes e 14 testes HTTP novos. Os novos testes executam requests reais em loopback com fixtures artificiais, além da rejeição da credencial owner real antes de conectar. A suíte PostgreSQL continua usando bancos descartáveis.

Cobertura: available, partial, célula ausente, snapshot ausente, coordenadas inválidas e limites, NaN/Infinity/booleanos textuais, campos ausentes/duplicados/adicionais, reasons/versões/NULL/zero preservados, contrato JSON, parent r8 na borda, ausência de fallback para owner, métodos de escrita bloqueados, health/readiness, CORS explícito e erros sanitizados. O checker de teste cobre as palavras-chave usadas no schema e rejeita keywords desconhecidas; não é um validador genérico instalado no runtime.

O benchmark conferiu **102 linhas de log estruturado**, somente `request_id`, `status`, `duration_ms`, `snapshot_id`. Também foram conferidos os logs do processo em 8080. Sem URL, coordenadas, DSN, SQL, dados SSP ou mensagens de exceção. IDs enviados pelo cliente não são reutilizados.

Runtime: somente `RISK_READER_DATABASE_URL`, usuário explicitamente `cuidado_ai_risk_reader` e validação efetiva pelo adapter read-only. `RISK_DATABASE_URL` e `RISK_TEST_ADMIN_DSN` foram removidas do ambiente do processo HTTP iniciado. A role existente continua sem INSERT/UPDATE/DELETE, acesso direto às tabelas ou ativação; nenhuma migration ou grant foi adicionado. CORS tem lista explícita, sem wildcard e sem credenciais de browser.

Hashes dos **89 arquivos protegidos** permaneceram idênticos: engine, persistência, migrations, mobile, schemas, serviço/mapping H3 existentes e artefatos do snapshot. Não houve geração, carga ou ativação de snapshot. Contrato externo e índices preservados.

## Fronteira pública futura

`h3_cell` permanece na API interna. A documentação propõe não expô-lo por padrão ao futuro cliente público/mobile; isso dependerá de um contrato público revisado. O cliente enviará coordenadas, sem implementar H3. Esta sprint não publica endpoint remoto, não adiciona autenticação de usuário e não integra React Native.

O servidor padrão Python foi escolhido para validação interna e está restrito a loopback; publicação em produção exigirá outro transporte/revisão de segurança. Nenhum commit automático foi feito.
