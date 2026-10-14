# Data pipeline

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
