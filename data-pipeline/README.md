# Data pipeline

## Internal HTTP API — Sprint 2.3

`GET /v1/risk/location?lat=-23.559&lon=-46.615`, com health/readiness e logs sem coordenadas. Usa o serviço canônico e exclusivamente a role de leitura. [Execução, contrato e política HTTP](../docs/data/risk-query-http-v1.md).

```powershell
$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk_http/server.py --port 8080
```

Servidor interno restrito a `127.0.0.1`, sem novas dependências. CORS explícito via `RISK_HTTP_ALLOWED_ORIGINS`, vazio por padrão. Sem integração mobile ou deployment remoto.

## Location Risk Query — Sprint 2.2

Serviço interno somente leitura: latitude/longitude → H3 r9 → parent r8 → snapshot ativo → DTO. A função canônica `location_to_serving_cell` centraliza a conversão operacional desde a correção 2.2.1. Usa a role dedicada `cuidado_ai_risk_reader`, sem acesso direto às tabelas e sem recalcular índices. [Contrato e execução](../docs/data/location-risk-query-v1.md), [schema](../contracts/location-risk-query.v1.schema.json), [resultados 2.2](reports/cellphones_2026_location_risk_query.md) e [auditoria 2.2.1](reports/cellphones_2026_location_h3_semantics.md).

```powershell
$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/location_query/cli.py -23.5505 -46.6333
```

O provisionamento administrativo é separado em `scripts/setup_location_query.py`. Não há endpoint ou integração mobile. Índices NULL, célula não observada, ausência de snapshot e localização inválida permanecem estados distintos; nenhum significa segurança.

## PostgreSQL Persistence — Sprint 2.1

Persistência offline do contrato Risk Serving v1, sem alterar o engine. [Documentação e comandos](../docs/data/risk-persistence-v1.md). Migrations em `supabase/migrations/`; loader em `src/persistence/`. Dependência de transporte separada em `requirements-persistence.txt`.

```bash
python data-pipeline/src/persistence/cli.py validate CAMINHO_DO_SNAPSHOT
python data-pipeline/src/persistence/cli.py migrate
python data-pipeline/src/persistence/cli.py load CAMINHO_DO_SNAPSHOT
```

Configurar `RISK_DATABASE_URL` localmente para migrate/load. O bootstrap é somente para banco de desenvolvimento vazio. Carga é atômica e idempotente, permanece inativa e requer ativação explícita após revisão. Testes PostgreSQL reais usam `RISK_TEST_ADMIN_DSN` e criam seu próprio banco descartável; sem conexão são sinalizados como skipped.

## Risk Serving Contract — Sprint 2.0

O [contrato v1](schemas/risk-serving-v1.schema.json) e sua [documentação](../docs/data/risk-serving-v1.md) definem snapshots offline por célula, com índices nulos quando indisponíveis, confidence LOW/MEDIUM e reasons versionados. Modelos aprovados: overall r8_parent/volume_rank, theft r8_parent/recency_90, robbery r8_parent/volume_recency_w0.5. Sem modificador temporal, API, banco ou mobile.

```bash
python data-pipeline/src/risk/run_serving.py --reference-start 2026-01-01 --reference-end 2026-08-31 --generated-at YYYY-MM-DDTHH:MM:SSZ
python -m unittest discover -s data-pipeline/tests -v
```

Substitua o timestamp pelo instante UTC de geração; para reproduzir, preserve o valor do manifest original. Saídas imutáveis ignoradas em `data/processed/risk/serving/<snapshot_id>/risk_serving_snapshot.parquet` e `manifest.json`. [Relatório gerado](reports/cellphones_2026_risk_serving.md). Usa somente dependências existentes.

## Data Discovery — Sprint 1

Profiler somente leitura de planilhas XLSX SSP-SP. Não calcula risco, não implementa H3 e não integra serviços externos.

## Executar
Python 3.11 ou superior. O profiler usa openpyxl 3.1.5 (instala et-xmlfile como dependência transitiva). Pandas não é necessário.

```bash
python -m venv data-pipeline/.venv
# Ative o ambiente virtual conforme seu sistema.
python -m pip install -r data-pipeline/requirements.txt
python data-pipeline/src/discovery/analyze_cellphones.py data-pipeline/data/raw/ssp/2026/CelularesSubtraidos_2026.xlsx
python -m unittest discover -s data-pipeline/tests -v
```

O caminho de entrada é um argumento e pode apontar para um arquivo fora do repositório. Não altere o bruto. `data-pipeline/data/` está ignorado pelo Git; não use `git add -f` para datasets. O relatório padrão fica em `data-pipeline/reports/cellphones_2026_profile.md`; `--output` permite outro caminho Markdown fora de `data/`.

As abas de dados precisam conter as colunas principais na primeira linha: NOME_DELEGACIA, ANO_BO, NUM_BO, DATA_OCORRENCIA_BO, CIDADE, LATITUDE, LONGITUDE e RUBRICA. Campos opcionais ausentes geram warnings. Abas vazias ou auxiliares sem qualquer coluna principal são inventariadas sem perfil; nenhuma aba com esquema parcial é silenciosamente ignorada.

O relatório documenta denominadores, parsing, limites geográficos e limitações. BOs únicos usam apenas chaves completas e são contados por aba; linhas repetidas por chave podem representar objetos distintos. Datas inválidas e coordenadas anômalas são apenas reportadas. Nenhum dado é descartado ou modificado na origem.

Convenções observadas nesta fonte: o texto `NULL` representa ausência; zero continua sendo valor preenchido. A capital aparece como `S.PAULO`, reconhecida junto com `São Paulo` apenas para as contagens agregadas. Essas regras não reescrevem células ou criam classificações criminais.

Somente frequências de campos categóricos solicitados e bairros são publicadas. Demais campos aparecem apenas como metadados, tipos, ausência e cardinalidade. Nenhum registro individual é exportado. A saída não inclui relógio de execução, caminhos absolutos ou amostras brutas e usa ordenação determinística. SHA-256 confirma preservação da entrada antes e depois da leitura.

## Canonicalização — Sprint 1.2

A etapa de canonicalização usa openpyxl e pyarrow, com versões fixadas em `requirements.txt`. PyArrow é necessário para Parquet; pandas não é utilizado. Instale as dependências no ambiente virtual antes de executar.

```bash
python data-pipeline/src/normalization/normalize_cellphones.py data-pipeline/data/raw/ssp/2026/CelularesSubtraidos_2026.xlsx
python -m unittest discover -s data-pipeline/tests -v
```

No PowerShell, sem ativar o ambiente, use `data-pipeline/.venv/Scripts/python.exe` no lugar de `python`.

Saídas locais, ignoradas pelo Git:

- `data/processed/cellphone_records.parquet`: uma linha por registro da fonte.
- `data/processed/cellphone_events.parquet`: eventos agrupados por BO, preservando vínculos e conflitos.
- `data/processed/cellphone_events_sp_capital.parquet`: eventos com cidade consistentemente identificada como São Paulo.

O relatório agregado é `reports/cellphones_2026_normalization.md`. `--output-dir` e `--report` permitem destinos alternativos; nunca use diretórios brutos ou publique os Parquets em Git. Reexecuções substituem apenas as saídas indicadas, após processamento e validação. O arquivo bruto é aberto somente para leitura e seu SHA-256 é verificado antes e depois.

Os schemas estão em `src/normalization/schemas.py`; as regras e limitações estão em [Canonicalização de celulares](../docs/data/cellphone-canonicalization.md). Os Parquets contêm endereços e coordenadas solicitados para análise interna; o relatório publicável contém somente agregados. Campos pessoais não solicitados não são copiados.

## H3 Spatial Foundation — Sprint 1.4

Compare resoluções sem selecionar automaticamente um nível de produção:

```bash
python data-pipeline/src/spatial/analyze_h3.py data-pipeline/data/processed/cellphone_events_sp_capital.parquet --resolutions 8 9 10
```

Nesta máquina, h3 não ofereceu wheel para Python 3.15. Foi criado `.venv-spatial` com Python 3.12 e as dependências de `requirements.txt`, preservando `.venv`. Para reproduzir em PowerShell:

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/spatial/analyze_h3.py data-pipeline/data/processed/cellphone_events_sp_capital.parquet
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
```

Em outro ambiente, crie um venv com Python 3.12 disponível e instale `requirements.txt`. As bibliotecas adicionais desta etapa são apenas h3; openpyxl e pyarrow já pertenciam ao pipeline.

Saídas em `data/processed/spatial/`, ignoradas pelo Git: `cellphone_spatial_events_r{resolution}.parquet`, `cellphone_h3_cells_r{resolution}.parquet` e `cellphones_h3_distribution.svg`. O relatório fica em `reports/cellphones_2026_h3_analysis.md`. Nenhum score é calculado.

Regras: capital confirmada, exclusão criminal falsa, furto/roubo não ambíguo, exatamente uma coordenada válida distinta e envelope local de plausibilidade. As exclusões são contadas no relatório, sem modificar os canônicos. O envelope padrão pode ser revisto com `--capital-envelope SOUTH NORTH WEST EAST`; não representa a fronteira oficial. Não se escolhe a primeira coordenada ou a primeira hora em caso de conflito.

Schemas explícitos e implementação em `src/spatial/`. A recomendação inicial de resolução 8 está em `resolution_review.json`, vinculada ao hash da fonte, envelope, população e contagens comparadas. Ela é apenas texto de revisão: não limita nem seleciona os Parquets exportados. Se os dados/configurações não corresponderem, o relatório pede nova avaliação. H3 é calculado diretamente da coordenada em cada resolução; não se assume equivalência entre conversão direta e parentização de células mais finas.

O mapa usa contagens e escala comum, sem mapa-base externo. Células vazias não significam segurança. Os arquivos por evento são internos; H3 não garante anonimização. Consulte o relatório para esparsidade, qualidade geográfica e limites para geofencing.

## Spatial Business Discovery — Sprint 1.5

Com os Parquets canônicos e H3 r8/r9 existentes, execute:

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/spatial/business_discovery.py
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
```

Em outro ambiente com as dependências existentes, use `python`. Esta etapa não adiciona bibliotecas: executa [SQL reutilizável](sql/spatial/README.md) com SQLite em memória, disponível na biblioteca padrão. Não acessa bancos persistentes ou serviços externos.

A população principal usa ano da ocorrência 2026, exclusão criminal falsa e furto/roubo, mantendo a elegibilidade geográfica da Sprint 1.4. Os eventos r8/r9 são conciliados com os canônicos. Baseline r8 direto e parents lógicos de r9 ficam separados para evitar erros na comparação hierárquica.

O relatório é `reports/cellphones_2026_spatial_business_discovery.md`. As saídas internas `cellphones_2026_business_cells.parquet`, `cellphones_2026_business_months.parquet` e `cellphones_2026_business_summary.json` ficam em `data/processed/spatial/business/`, ignoradas pelo Git. `--processed-dir`, `--output-dir` e `--report` permitem caminhos alternativos. SHA-256 verifica preservação das entradas.

São comparados volume, composição, diversidade temporal, concentração em poucos dias e limiares de amostra 10/20/30/50. As recomendações e o fallback são exploratórios; não implementam Risk Engine nem confiança calibrada. O relatório não publica identificadores de células ou ranking de locais.

## Risk Engine v0 — Sprint 1.6

Experimento interno determinístico de concentração histórica, com treino janeiro–junho e validação julho–agosto de 2026:

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk/run_v0.py
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
```

Utiliza as dependências existentes. Configuração versionada em [config_v0.json](src/risk/config_v0.json), fórmulas em `src/risk/model.py`, schemas internos em `src/risk/schemas.py` e [SQL de auditoria](sql/risk/README.md). `--config`, `--processed-dir`, `--output-dir` e `--report` permitem reproduzir cenários; saídas experimentais devem ficar sob `data/processed/` e relatórios sob `reports/`.

Entradas: eventos canônicos da capital e eventos espaciais r9. A revalidação usa o envelope padrão da Sprint 1.4; snapshots espaciais produzidos com outro envelope precisam de adaptação explícita antes deste experimento. Toda agregação r8 usa o parent lógico de r9. O treino exclui registros posteriores ao corte e datas de registro ausentes ou inconsistentes. O índice principal é o percentil de volume; recência, composição suavizada e dispersão temporal são cenários separados. Confidence é evidência de suporte, sem equivalência com o índice.

O relatório `reports/cellphones_2026_risk_engine_v0.md` apresenta resultados favoráveis e negativos frente ao baseline simples. Não promove automaticamente um cenário escolhido no holdout. As limitações de snapshot histórico e a exploração prévia da janela na Sprint 1.5 estão documentadas.

Saídas ignoradas pelo Git em `data/processed/risk/v0/`: avaliações, cenários e perfis temporais em Parquet, métricas em JSON e manifest com configuração, versões e hashes. Sem integração com o contrato mobile, API, banco ou cloud. O índice 0–100 é posição relativa interna, nunca probabilidade de vitimização. Índice nulo indica falta de suporte.

## Rolling-Origin Backtesting — Sprint 1.7

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk/run_backtest.py
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
```

O backtest refaz cinco treinos expansivos (janeiro–março até janeiro–julho), sempre avaliando o mês seguinte, abril–agosto de 2026. Cada corte respeita a maior data de registro do evento. Recalcula universo, suporte, recência, ranks, quantis, priors e confidence por categoria. Não usa parâmetros ajustados em uma origem posterior.

O Champion oficial permanece a contagem histórica / volume_rank r8 parent. Recências 30/90 e blends r8 são comparados em coortes pareadas; r9 nativo é avaliado contra a contagem nativa r9 como pesquisa de detalhe. r9_hierarchy uniforme fica excluído. Os critérios de consistência, perdas máximas e desempate estão em [config_backtest.json](src/risk/config_backtest.json), definidos antes de observar os resultados. Recomendações não promovem modelos automaticamente.

Os perfis EXACT e PERIOD_ONLY são avaliados separadamente, por categoria, contra a distribuição global da mesma precisão. Log loss e distância TV avaliam a distribuição temporal do mês seguinte. Os perfis não alteram o índice espacial; UNKNOWN não recebe imputação.

Relatório: `reports/cellphones_2026_risk_engine_backtest.md`. Saídas ignoradas pelo Git em `data/processed/risk/backtest/`: `cell_evidence.parquet`, `candidate_scores.parquet`, `temporal_profiles.parquet`, `backtest_results.json` e `manifest.json`. Evidências incluem células sem suporte; scores incluem apenas as suportadas. O JSON registra todas as métricas, variabilidade, perdas e razões de recomendação. O manifest registra configuração, versões, hashes e modelos congelados por origem.

O runner aceita `--processed-dir`, `--output-dir`, `--report` e `--config`. Usa somente dependências existentes. Reaproveita o SQL de auditoria por origem; não cria banco persistente. Mantém as limitações de snapshot e exploração prévia dos dados documentadas na Sprint 1.6. Nenhuma integração com produto ou commit automático.
