# Risk Serving v1 — fronteira do Risk Engine

O [schema canônico](../../data-pipeline/schemas/risk-serving-v1.schema.json) define uma linha de avaliação histórica por célula e snapshot. É um contrato independente de fornecedor e dos Parquets analíticos. API, persistência e mobile futuros devem consumir a avaliação pronta, sem reproduzir o cálculo do engine.

Os índices são posições relativas internas em escala 0–100. **Não representam probabilidade de crime, percentual de risco ou chance de vitimização.** Não são aditivos nem comparáveis diretamente entre categorias, modelos ou snapshots. Nenhum nível público de segurança é definido aqui.

## Campos e tipos

Todos os campos são obrigatórios; somente os três índices aceitam NULL. Campos adicionais são proibidos, inclusive em `reasons`. O schema JSON descreve a projeção lógica; o Parquet preserva tipos nativos.

| Campo | Tipo JSON / Parquet | Semântica |
| --- | --- | --- |
| contract_version | string / string | `1.0.0`; versão do formato e semântica da linha. |
| h3_cell | string / string | Identificador válido da célula representada. Chave única dentro do snapshot. |
| h3_resolution | integer / int64 | Sempre 8 nesta versão. |
| generated_at | string date-time / timestamp microseconds, UTC +00:00 | Instante explícito de geração, formato JSON `YYYY-MM-DDTHH:MM:SSZ`. Não é frescor da fonte. |
| reference_start, reference_end | string date / date32 | Período inclusivo de ocorrência, no calendário local da fonte. `reference_end` também limita disponibilidade por registro. |
| overall_index, theft_index, robbery_index | number ou null / float64 nullable | Avaliações independentes de total, furto e roubo de celulares. NULL significa indisponibilidade. |
| overall_confidence, theft_confidence, robbery_confidence | string / string | Apenas LOW ou MEDIUM; suporte específico do respectivo escopo. |
| sample_size | integer / int64 | Eventos elegíveis do total na célula/período. Não representa exposição nem suporte de cada categoria. |
| active_days, active_months | integer / int64 | Dias e meses distintos com ocorrências do total. Não representam monitoramento contínuo. |
| model_version | string / string | Identificador opaco `risk-serving-model-1.0.0+<sha256>`; sufixo identifica configuração e implementação. |
| data_version | string / string | `sha256:<64 hex>` identifica o conjunto de entradas. Sem caminho absoluto. |
| reasons_version | string / string | `1.0.0`; vocabulário e semântica dos códigos. |
| reasons | object / struct de listas de strings | Listas por `overall`, `theft`, `robbery`; podem ser vazias, sem duplicações e ordenadas. |

Invariantes adicionais ao JSON Schema: H3 realmente válido em r8; datas válidas e ordenadas; geração após o fechamento do dia local de referência; `active_months <= active_days <= sample_size`; contagens dentro da janela; unicidade e ordenação das células; metadados uniformes entre linhas. Para esta fonte de São Paulo, o fechamento usa UTC−03:00. Expansão para outra convenção temporal requer revisão.

## Universo e indisponibilidade

Na consulta operacional por localização, `h3_cell` é o **parent r8 da célula r9 obtida de latitude/longitude**. A função canônica do backend `location_to_serving_cell` aplica essa semântica, descrita em [Location Risk Query v1](location-risk-query-v1.md). Consumidores enviam coordenadas; não calculam r8 diretamente. A correção Sprint 2.2.1 alinha o roteamento às chaves já persistidas, sem mudar este schema, índices ou snapshot.

Incluem-se todas as células ocupadas por eventos elegíveis disponíveis na referência, inclusive sem suporte. Não se expande a grade para todo o município. Não são exportados eventos individuais, coordenadas, BOs, bairros ou ruas.

Célula ausente está fora do universo observado deste snapshot. Célula presente com índice NULL está indisponível naquele escopo. Nenhum desses estados significa ausência de crime. A futura consulta precisará preservar essa distinção; esta sprint não define endpoints nem roteamento de localização.

Na versão experimental, índice disponível corresponde a MEDIUM; índice NULL corresponde a LOW, com razão de suporte insuficiente. Essa relação é consequência da política de publicação: confidence é calculada pelas evidências antes da projeção, nunca pelo valor do índice. HIGH não é emitido. Zero, se existir em modelo compatível, é um valor disponível e não pode substituir NULL.

Categorias são independentes: suporte no total não libera furto ou roubo, e suporte de uma categoria não exige que o total passe a triagem. Não há preenchimento por outra categoria. Quantidade de ocorrências, diversidade temporal e concentração diária insuficientes podem resultar em LOW. Isso não é intervalo de confiança estatístico calibrado.

## Reasons v1.0.0

| Escopo | Código | Significado estável |
| --- | --- | --- |
| overall | HIGH_HISTORICAL_CONCENTRATION | Concentração histórica total elevada em relação ao universo comparável do modelo. Não significa perigo. |
| overall | LIMITED_SAMPLE | Evidências totais insuficientes para publicar índice; pode ser quantidade ou diversidade temporal. |
| theft | RECENT_THEFT_CONCENTRATION | Componente de concentração recente de furtos elevado no universo comparável. Não afirma crescimento. |
| robbery | RECENT_ROBBERY_CONCENTRATION | Componente de concentração recente de roubos elevado. Não descreve o índice inteiro como pura recência. |
| theft, robbery | INSUFFICIENT_CATEGORY_SUPPORT | A respectiva categoria não tem suporte para publicar índice. |

Índice NULL exige exclusivamente a razão de insuficiência do escopo. Quando disponível, essa razão é proibida; lista vazia é válida. Não são emitidas frases, probabilidades, razões horárias ou rótulos de segurança.

Os critérios quantitativos pertencem à configuração privada do engine. Consumidores não devem inferir score a partir de reason nem recalcular reasons. Mudanças de significado exigem nova versão. Como o schema é fechado, novos campos/códigos exigem atualização explícita do contrato consumido.

## Decisões internas aprovadas — Sprint 2.0

Esta seção documenta a implementação para auditoria do engine; não é lógica a ser implementada por consumidores.

| Escopo | Modelo |
| --- | --- |
| overall | r8_parent / volume_rank |
| theft | r8_parent / recency_90 |
| robbery | r8_parent / volume_recency_w0.5 |

As decisões aprovam as recomendações específicas da Sprint 1.7. Os relatórios históricos permanecem inalterados. r9 continua pesquisa; fallback uniforme r9_hierarchy não participa do serving. A agregação r8 usa parent lógico de r9, sem r8 direto. Não há modificador temporal.

O exportador reutiliza o ajuste nativo da Sprint 1.7, recalculando suporte e índices por categoria/período. A [configuração privada versionada](../../data-pipeline/src/risk/config_serving_v1.json) fixa n >= 20, active_days >= 5, active_months >= 2, max_day_share <= 0,25 e top3_day_share <= 0,50. MEDIUM corresponde ao atendimento de todos esses requisitos; LOW, ao não atendimento. Razões de concentração usam o componente relativo correspondente >= 90, sem alterar confidence. Para roubo, a razão examina somente a recência, enquanto o índice mantém o blend aprovado.

Nenhuma fórmula foi refeita no adaptador. Os detalhes matemáticos permanecem no [backtest](../../data-pipeline/reports/cellphones_2026_risk_engine_backtest.md) e no engine. As projeções r9 calculadas pela rotina compartilhada não atravessam o contrato nem são candidatos operacionais.

## Snapshot e reprodução

```bash
python data-pipeline/src/risk/run_serving.py \
  --reference-start 2026-01-01 \
  --reference-end 2026-08-31 \
  --generated-at YYYY-MM-DDTHH:MM:SSZ
```

Substituir o último argumento pelo instante UTC de geração. Ao reproduzir, usar o timestamp original do manifest. Não há relógio implícito no modelo; `generated_at` não altera índices. O exemplo usa toda a janela disponível, não uma nova validação temporal. `--processed-dir` permite outra cópia compatível dos dados canônicos/espaciais.

Saídas em `data-pipeline/data/processed/risk/serving/<snapshot_id>/`:

- `risk_serving_snapshot.parquet`: somente as 19 colunas do contrato.
- `manifest.json`: auditoria interna com configuração, hashes de código, schema, entradas, modelo congelado, IDs de treino apenas em hash, contagens e versões de bibliotecas.

`data_version` é SHA-256 do JSON canônico do mapa nome relativo → SHA-256 das duas entradas. `model_version` inclui hash do JSON canônico da configuração e mapa de hashes dos arquivos Python em `src/` e do schema. Essa identidade é conservadora: até mudança não funcional nesses módulos gera outro build. JSON canônico usa chaves ordenadas, UTF-8, indentação 2, sem NaN e newline final.

`snapshot_id` é SHA-256 dos metadados de referência/geração/modelo/dados e versões Python/H3/PyArrow/openpyxl. Período ou instante diferente gera outro snapshot. Versões de bibliotecas participam da identidade porque bytes de Parquet podem mudar entre versões. Mesmos dados, código, parâmetros, ambiente e timestamp devem produzir os mesmos bytes; o exportador confere saídas existentes e recusa sobrescrevê-las se houver divergência.

O exportador revalida elegibilidade espacial contra os canônicos e filtra ocorrência/registro pelo corte. Escreve em diretório temporário, verifica retorno do Parquet, invariantes e hashes das entradas antes/depois; então publica o diretório por rename. Fontes são somente leitura. Toda a pasta `data/` permanece ignorada pelo Git.

O validador local cobre explicitamente o subconjunto de palavras-chave usado no schema e rejeita palavras-chave não implementadas. Não substitui um validador JSON Schema genérico. Também verifica regras semânticas, como H3 e consistência entre linhas. Nenhuma dependência nova é necessária.

## Fronteira com a apresentação

[risk-assessment.v1.schema.json](../../contracts/risk-assessment.v1.schema.json) é o desenho anterior de apresentação: exige score não nulo, níveis e confidence numérica. Serving v1 é outro contrato. Não mapear LOW/MEDIUM para números ou índices para níveis automaticamente. Uma futura integração precisará revisar a apresentação e tratar indisponibilidade explicitamente.

Mobile/API não precisam conhecer pesos, meia-vida, ranking, estratégia de parent H3 ou Parquets analíticos. Identificadores, resolução e versões são metadados de consumo; o consumidor não recalcula índices. Não são criados banco, endpoint, migração, cloud ou alterações mobile nesta sprint.

## Limitações

Dados históricos registrados têm subnotificação, geografia aproximada e ausência de denominador de exposição. Data de registro não revela todas as revisões posteriores. Janeiro–agosto inclui meses já explorados; este snapshot não confirma desempenho em janela inédita. O contrato estabiliza a fronteira técnica, sem transformar o modelo experimental em estimativa calibrada ou autorização de uso público.
