# Location Risk Query Service — Sprint 2.2

Validação em 22/10/2026, PostgreSQL local 17.11, `localhost:5432/cuidado_ai_dev`. Python 3.12, h3 4.5.0 e psycopg 3.3.6 já disponíveis; nenhuma dependência instalada. Serviço interno somente leitura, sem HTTP/API pública, mobile, Supabase remoto ou cache.

## Entregas e estado do banco

- [Contrato Location Risk Query v1](../../contracts/location-risk-query.v1.schema.json) e [documentação](../../docs/data/location-risk-query-v1.md).
- [Serviço Python](../src/location_query/service.py), [adapter PostgreSQL](../src/location_query/postgres.py) e [CLI local](../src/location_query/cli.py).
- [Migration nova](../../supabase/migrations/20261022000100_location_risk_query.sql), com função restrita e role `cuidado_ai_risk_reader`. Migrations anteriores preservadas.
- [Provisionamento local](../scripts/setup_location_query.py), [benchmark](../scripts/benchmark_location_query.py) e [SQL de diagnóstico](../sql/query/explain_active_cell.sql).

O snapshot real foi ativado com autorização explícita do usuário nesta sprint. A ativação usa a operação transacional existente. Seu conteúdo, modelo, índices e reasons não foram recalculados. O runtime usa a nova credencial de leitura; não usa a identidade proprietária das migrations. Credenciais ficam somente no ambiente local do usuário Windows.

A reconciliação integral do loader retornou `already_loaded`, 1.475 células e `is_active=true`; há exatamente um snapshot ativo. Os 25 hashes de código/schema registrados no manifest original continuam correspondentes aos arquivos atuais. Parquet e conteúdo persistido permanecem iguais aos artefatos de serving validados.

Snapshot: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`.

Referência: **2026-01-01 a 2026-08-31**, inclusiva.

Model version: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`.

Data version: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`.

## Consulta real de demonstração

Ponto fixo de teste **latitude −23.5505, longitude −46.6333**, escolhido como referência para a demonstração; não é uma coordenada extraída de evento SSP nem histórico de usuário.

- Conversão direta H3: `88a8100c03fffff`, resolução **8**.
- Status: **ASSESSMENT_AVAILABLE**.
- Snapshot utilizado: o identificador ativo acima.
- `contract_version`, `serving_contract_version`, `reasons_version`: **1.0.0**.

| Escopo | Índice retornado | Confidence | Reasons preservados |
| --- | ---: | --- | --- |
| overall | 99.18211559432933 | MEDIUM | HIGH_HISTORICAL_CONCENTRATION |
| theft | 98.23651452282158 | MEDIUM | RECENT_THEFT_CONCENTRATION |
| robbery | 98.64603481624758 | MEDIUM | RECENT_ROBBERY_CONCENTRATION |

Esses valores são posições relativas históricas internas, **não probabilidades ou percentuais de risco**. A resposta JSON completa, com versões e período, foi salva em `data/processed/query/validation.json`, ignorado pelo Git.

## Reconciliação da consulta

Cada uma das 1.475 células foi consultada com a role operacional, usando seu centro H3 sintético. Os três índices, confidence e reasons retornados foram comparados com a persistência, sem divergências. O centro H3 não é coordenada de ocorrência nem de usuário.

| Resultado | Células |
| --- | ---: |
| ASSESSMENT_AVAILABLE: três índices presentes | 343 |
| ASSESSMENT_PARTIAL: pelo menos um índice NULL | 1.132 |
| Subconjunto parcial com todos os índices NULL | 554 |
| Total conferido | 1.475 |

`(0,0)` foi usado como ponto artificial fora do universo observado: **CELL_NOT_OBSERVED**, com metadados do snapshot ativo e objetos de avaliação NULL. Entradas inválidas retornam **INVALID_LOCATION** sem acesso ao banco. **NO_ACTIVE_SNAPSHOT** e trocas entre snapshots foram verificados com dados artificiais em banco descartável, preservando o snapshot real ativo.

## Plano e latência

Amostra determinística de 100 células, espaçadas na ordenação H3, sem ranking por índice. Dez repetições por célula, em uma conexão operacional já aberta; aquecimento separado e sem cache na aplicação. Benchmark medido às `2026-10-22T03:39:28.999771+00:00`.

| Medição local | Consultas | Mediana (ms) | p95 (ms) | Máximo (ms) |
| --- | ---: | ---: | ---: | ---: |
| Adapter + ida/volta PostgreSQL | 1.000 | 0,237 | 0,288 | 0,782 |
| Serviço: validação + H3 + consulta + DTO | 1.000 | 0,258 | 0,310 | 0,483 |
| Serviço, célula não observada | 100 | 0,245 | 0,289 | 0,365 |

Abertura de conexão, autenticação e verificação de identidade: **32,138 ms**, separada das medidas acima. Não é teste de carga concorrente, SLO de produção ou estimativa para rede remota. O banco local estava aquecido; o resultado não justifica introduzir cache.

O diagnóstico inicial encontrou Seq Scan nos 1.475 assessments e estimativa incorreta de 70 snapshots ativos. `ANALYZE` atualizou estatísticas das duas tabelas. O plano final usa Nested Loop e **Index Scan em `risk_cell_assessments_pkey`**, com condição sobre **snapshot_id e h3_cell**. O cabeçalho com um único snapshot usa Seq Scan de uma linha. O índice único parcial `risk_snapshots_one_active` continua disponível para a seleção de ativo conforme o crescimento do catálogo.

Não foi criado índice redundante nem alterada migration anterior. Manter estatísticas após cargas é uma tarefa administrativa; o serviço não executa ANALYZE. O benchmark inspeciona o corpo SQL exato da função porque EXPLAIN apenas da chamada SECURITY DEFINER esconderia o plano interno atrás de Function Scan.

## Segurança e testes

**115 testes passaram, sem skips**: 102 existentes e 13 novos em `test_location_query.py`, incluindo sete testes PostgreSQL. Usam dados artificiais e bancos descartáveis; não há registros reais SSP copiados para fixtures.

Cobertura: coordenadas válidas/inválidas, limites globais, NaN/Infinity/booleanos, r8 e determinismo, ausência de snapshot, célula ausente, zero disponível, NULL e avaliação parcial inclusive todos os índices NULL, reasons preservados, somente snapshot ativo, célula exclusiva de snapshot inativo, ativação e troca na mesma conexão, visibilidade durante troca ainda não commitada, rejeição de credencial proprietária, falhas inesperadas preservadas e projeção sem campos internos.

Foi comprovada a ausência de SELECT direto, INSERT, UPDATE, DELETE, TRUNCATE e ativação pela role operacional. Escritas continuam proibidas mesmo desabilitando o padrão de transação read-only. Schema artificial de dados brutos também não é acessível. Role sem autorização não pode executar a função. A função usa SQL estático, search_path fixo e uma única visão MVCC do snapshot ativo.

## Limitações e revisão

- H3 direto r8 e parent lógico r8 de r9 podem divergir perto das bordas. A consulta segue explicitamente o fluxo desta sprint; não muda a agregação histórica nem aplica fallback oculto.
- Ausência de célula e índices NULL não indicam segurança nem ausência de ocorrências. Não há classificação pública de locais.
- A referência termina em agosto de 2026; a data da consulta não torna os dados atuais.
- A segurança da função depende da revisão do SQL mantido pelo proprietário das migrations. A credencial operacional não pode substituí-lo, conceder privilégios ou acessar diretamente as tabelas.
- Latência é evidência local, sem concorrência e com conexão reutilizada. Novas cargas e retenção exigem reavaliação do plano.

Nenhum commit automático foi feito. Implementação disponível para revisão humana.
