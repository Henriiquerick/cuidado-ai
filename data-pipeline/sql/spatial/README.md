# Spatial Business Discovery SQL

Consultas descritivas da Sprint 1.5, em SQLite 3.25 ou superior. O runner usa `sqlite3` da biblioteca padrão do Python em memória; não cria banco persistente nem exige dependência adicional. PyArrow e H3 já pertencem ao pipeline.

Execute a partir da raiz do repositório:

```bash
python data-pipeline/src/spatial/business_discovery.py
```

O runner valida os Parquets canônicos e espaciais, preenche `input_events` e executa as consultas. SQLite não lê Parquet diretamente. Para reutilização em outra sessão SQLite:

1. Execute `00_population.sql` em uma conexão nova.
2. Preencha `input_events`: um `event_id` único por evento, índices H3 diretos r8/r9, `parent_r8 = h3.cell_to_parent(h3_r9, 8)`, data ISO `YYYY-MM-DD`, ano da ocorrência, exclusão criminal e contexto veicular como 0/1, categoria e precisão temporal. Use eventos espaciais previamente validados da capital.
3. Execute `01_cell_metrics.sql`, que materializa as métricas após a carga. Recrie a conexão se mudar a entrada ou a triagem temporal.
4. Execute as consultas `02` a `14`. Em `06_patterns.sql`, vincule os parâmetros `:p75` e `:median` aos quantis de `r8_direct` retornados por `02_distribution.sql`.

`eligible_events` aplica ano 2026, exclusão criminal falsa e furto/roubo. `event_cells` contém três camadas separadas: `r8_direct`, `r9_detail` e `r8_parent`. Não some camadas: cada uma contém a mesma população. O parent lógico de r9 pode diferir do r8 calculado diretamente da coordenada; o fallback usa exclusivamente `r8_parent`.

| Consulta | Resultado |
| --- | --- |
| 02 | Quantis lineares de eventos por célula ocupada |
| 03 | Cobertura dos limiares 10/20/30/50 e triagem temporal |
| 04 | Células e eventos estritamente abaixo de 5/10/20/30/50 |
| 05 | Simulação descritiva de suporte r9 → parent r8, sem dupla contagem |
| 06 | Coortes agregadas de volume e composição de roubo |
| 07–08 | Concentração e distribuições temporais |
| 09–11 | População, cobertura mensal e resumo das camadas |
| 12 | Suporte de categorias, horários e contexto veicular |
| 13 | Anos presentes na entrada espacial antes do filtro principal |
| 14 | Contagens mensais por célula para análise interna |

`cell_metrics` preserva contagens por crime, precisão temporal e contexto veicular, dias/meses ativos, eventos por dia ativo e concentração em um/três dias. Os denominadores são células ocupadas e eventos selecionados, sem estimativa de exposição ou disponibilidade da fonte.

Os limiares de `sample_thresholds` e a triagem em `temporal_screen` são hipóteses exploratórias revisáveis. A recomendação no relatório não altera os dados exportados. Não há score, confiança calibrada ou classificação de segurança. `robbery_share` mede composição das ocorrências.

Saídas por célula são internas, em `data/processed/spatial/business/`, ignoradas pelo Git. O relatório contém somente resumos, sem ranking de locais.
