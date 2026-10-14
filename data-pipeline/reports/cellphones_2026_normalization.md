# Canonicalização de celulares SSP-SP — Sprint 1.2

Fonte: `CelularesSubtraidos_2026.xlsx`. Pipeline: `cellphones-1.2.0`.

SHA-256 bruto: `519a4acc7d90ef2f8c8ffa9dba0874772df992dccc9cd86bb757d91072247c3c`. Hash confirmado antes e depois da execução; arquivo aberto somente para leitura.

## Contagens

| Métrica | Quantidade |
| --- | --- |
| Raw rows (linhas não vazias das abas de dados) | 227555 |
| Canonical records | 227555 |
| Unique events (BOs) | 188249 |
| Registros vinculados aos eventos (soma de record_count) | 227555 |
| Eventos com múltiplos registros | 18692 |
| Eventos ambíguos por rubrica | 5089 |
| Capital events confirmados | 116178 |
| Eventos com referência à capital e cidade conflitante/ausente | 158 |
| Linhas completamente vazias | 0 |
| Registros excluídos de uso criminal futuro | 49179 |
| Eventos excluídos de uso criminal futuro | 41176 |

## Crime category

Contagens exclusivas. Eventos ambíguos não entram nas quatro categorias simples.

### Records

| Valor | Quantidade | % |
| --- | --- | --- |
| lost_or_misplaced | 33070 | 14.53 |
| other | 16109 | 7.08 |
| phone_robbery | 73445 | 32.28 |
| phone_theft | 104931 | 46.11 |

### Events

| Valor | Quantidade | % |
| --- | --- | --- |
| ambiguous | 5089 | 2.70 |
| lost_or_misplaced | 31967 | 16.98 |
| other | 4120 | 2.19 |
| phone_robbery | 52144 | 27.70 |
| phone_theft | 94929 | 50.43 |

## Qualidade das coordenadas

### Records

| Valor | Quantidade | % |
| --- | --- | --- |
| INVALID_GLOBAL | 102 | 0.04 |
| MISSING | 17679 | 7.77 |
| OUTSIDE_EXPECTED_REGION | 13345 | 5.86 |
| VALID | 196429 | 86.32 |

### Events — conjuntos de qualidades presentes

| Valor | Quantidade | % |
| --- | --- | --- |
| INVALID_GLOBAL | 101 | 0.05 |
| MISSING | 17017 | 9.04 |
| MISSING, OUTSIDE_EXPECTED_REGION | 1 | 0.00 |
| MISSING, VALID | 14 | 0.01 |
| OUTSIDE_EXPECTED_REGION | 7158 | 3.80 |
| OUTSIDE_EXPECTED_REGION, VALID | 152 | 0.08 |
| VALID | 163806 | 87.02 |

## Tempo

### Coexistência dos campos preenchidos

| HORA_OCORRENCIA | DESCR_PERIODO | Registros |
| --- | --- | --- |
| True | True | 0 |
| True | False | 130951 |
| False | True | 96604 |
| False | False | 0 |

Mutuamente exclusivos neste snapshot: sim. Ambos preenchidos: 0; ambos ausentes: 0. Esta observação não é imposta como regra a futuros datasets.

### Time precision — records

| Valor | Quantidade | % |
| --- | --- | --- |
| EXACT | 130951 | 57.55 |
| PERIOD_ONLY | 94337 | 41.46 |
| UNKNOWN | 2267 | 1.00 |

### Time precision — conjuntos por evento

| Valor | Quantidade | % |
| --- | --- | --- |
| EXACT | 99102 | 52.64 |
| PERIOD_ONLY | 87604 | 46.54 |
| UNKNOWN | 1543 | 0.82 |

### Ano de ocorrência — records

| Valor | Quantidade | % |
| --- | --- | --- |
| 2006 | 1 | 0.00 |
| 2007 | 5 | 0.00 |
| 2008 | 3 | 0.00 |
| 2009 | 1 | 0.00 |
| 2012 | 1 | 0.00 |
| 2014 | 3 | 0.00 |
| 2015 | 10 | 0.00 |
| 2016 | 57 | 0.03 |
| 2018 | 2 | 0.00 |
| 2019 | 4 | 0.00 |
| 2020 | 8 | 0.00 |
| 2021 | 11 | 0.00 |
| 2022 | 41 | 0.02 |
| 2023 | 74 | 0.03 |
| 2024 | 129 | 0.06 |
| 2025 | 3934 | 1.73 |
| 2026 | 223271 | 98.12 |

### Ano de registro — records

| Valor | Quantidade | % |
| --- | --- | --- |
| 2026 | 227555 | 100.00 |

## Vehicle context

True = ao menos uma evidência textual explicitamente mapeada; False = nenhuma evidência mapeada, sem afirmar ausência de veículo.

### Records

| Valor | Quantidade | % |
| --- | --- | --- |
| False | 213416 | 93.79 |
| True | 14139 | 6.21 |

### Events

| Valor | Quantidade | % |
| --- | --- | --- |
| False | 180866 | 96.08 |
| True | 7383 | 3.92 |

## Conflitos por campo

Quantidade de eventos com mais de um valor distinto não nulo; inclui diferenças de proveniência e objetos. Ausências ficam em field_null_counts. Não são todos conflitos criminais.

| Valor | Quantidade | % |
| --- | --- | --- |
| city_normalized | 326 | 0.17 |
| city_raw | 326 | 0.17 |
| conduct_context | 357 | 0.19 |
| crime_category | 4819 | 2.56 |
| criminal_risk_excluded | 4750 | 2.52 |
| latitude | 1030 | 0.55 |
| latitude_raw | 1045 | 0.56 |
| location_quality | 167 | 0.09 |
| location_subtype | 395 | 0.21 |
| location_type | 354 | 0.19 |
| longitude | 1030 | 0.55 |
| longitude_raw | 1045 | 0.56 |
| neighborhood_normalized | 890 | 0.47 |
| neighborhood_raw | 896 | 0.48 |
| object_brand | 2380 | 1.26 |
| object_quantity_raw | 291 | 0.15 |
| object_subtype | 12 | 0.01 |
| raw_cell_types | 196 | 0.10 |
| report_datetime | 16 | 0.01 |
| report_datetime_raw | 16 | 0.01 |
| rubric_raw | 5089 | 2.70 |
| source_bo_version | 16 | 0.01 |
| source_object_reference | 5764 | 3.06 |
| source_row | 18692 | 9.93 |
| street_raw | 1037 | 0.55 |
| vehicle_context | 1590 | 0.84 |
| vehicle_evidence | 1646 | 0.87 |

## Decisões

- Uma linha canônica por linha não vazia das abas de dados; sem deduplicação por BO, objeto ou conteúdo. Abas auxiliares: METODOLOGIA, DICIONARIO DE DADOS.

- bo_key usa SHA-256 de uma tupla JSON de NOME_DELEGACIA, ANO_BO e NUM_BO, com espaços externos removidos. Sem fusão aproximada de delegacias. Chaves incompletas recebem chave isolada por record_id e sinalização INCOMPLETE.

- record_id usa hash do arquivo, nome da aba e número físico da linha: estável no mesmo snapshot, distinto para linhas idênticas em posições diferentes. Não é identidade entre revisões do XLSX. event_id depende de bo_key.

- Campos *_raw retêm strings originais, inclusive NULL e espaços; escalares são serializados em texto com tipos em raw_cell_types. Datas/horas numéricas formatadas são interpretadas pelo leitor Excel. Nenhuma célula é regravada. Célula vazia e marcador NULL viram ausência apenas nas colunas normalizadas.

- Cidades e bairros normalizados removem acentos, colapsam espaços e usam caixa alta. S.PAULO vira SAO PAULO. Não há geocodificação nem correção de endereço.

- Geografia mantém coordenadas numéricas inclusive quando inválidas; texto não numérico vira null na coluna numérica e permanece no raw. INVALID_GLOBAL tem prioridade sobre MISSING. Envelope esperado aproximado do Brasil: latitude [-34,6], longitude [-74,-34]. VALID não comprova fronteira, endereço ou precisão.

- EXACT exige hora interpretável; PERIOD_ONLY exige A tarde, A noite, Pela manhã ou De madrugada. Em hora incerta e períodos desconhecidos são UNKNOWN quando não há hora válida. Se hora e período coexistirem, ambos são preservados e a hora válida define EXACT; nenhuma coerência semântica é presumida.

- occurrence_year vem de DATA_OCORRENCIA_BO; registration_year vem de ANO_REGISTRO_BO. Não se usa ano do nome do arquivo. report_datetime preserva horário local sem inventar fuso.

- Somente Furto (art. 155), Roubo (art. 157) e Perda/Extravio são mapeados para phone_theft, phone_robbery e lost_or_misplaced; demais rubricas são other. Mapeamento ignora caixa, acentos e espaços repetidos, sem classificação por palavras parciais.

- Evento com mais de uma rubrica normalizada recebe crime_ambiguous=true e crime_category=ambiguous, inclusive combinações que cairiam em other. Compatibilidade entre rubricas diferentes não é presumida nesta versão. category_counts e rubric_raw_values preservam a composição.

- criminal_risk_excluded=true para lost_or_misplaced, other e eventos ambíguos. Eventos mistos com perda/extravio também são excluídos. False apenas não aciona esta exclusão taxonômica; não autoriza cálculo de risco, nem dispensa qualidade temporal/geográfica.

- Cada evento preserva record_ids, record_count, conjuntos *_values, field_null_counts, conflict_fields e pares de coordenadas com contagens em location_observations. A associação completa dos atributos continua nos records ligados pelos IDs. Nenhum campo variável é resolvido pela primeira linha.

- Capital confirmada exige que todos os registros do evento tenham cidade normalizada SAO PAULO. Eventos mistos ou parcialmente sem cidade ficam no arquivo geral. Classificação criminal ambígua não remove um evento geograficamente confirmado da capital.

- vehicle_context usa igualdade textual normalizada em DESCR_CONDUTA, DESCR_TIPOLOCAL ou DESCR_SUBTIPOLOCAL com: Interior de Veículo, Interior de Veículo Particular, Interior de Veículo de Carga, Veículo em movimento ou Veículo. vehicle_evidence preserva campo e valor. Não se infere arrombamento.

- Parquet tem schemas explícitos e compressão ZSTD. Escrita intermediária em pasta temporária dentro de processed; publicação após validação de schema, contagens e hash do bruto. O relatório contém apenas agregados. Os três Parquets são internos e ignorados pelo Git.

## Warnings

- 5089 eventos têm rubricas distintas e classificação ambígua.

- 102 registros com coordenadas globalmente inválidas; 13345 fora do envelope esperado; 17679 com coordenadas ausentes. Todos preservados.

- 2267 registros com precisão temporal UNKNOWN.

- 158 eventos com menção à capital não foram incluídos no recorte por conflito/ausência de cidade.

- phone_robbery é categoria desta camada canônica aprovada na Sprint 1.2; o contrato de risco existente permanece independente e exigirá mapeamento explícito em etapa futura.

### Ocorrências de normalização

| Valor | Quantidade | % |
| --- | --- | --- |
| unknown_occurrence_period | 2267 | 1.00 |

### Colunas opcionais ausentes

| Aba | Colunas |
| --- | --- |
| CELULAR_2026 | nenhuma |

## Integridade das saídas

| Arquivo | SHA-256 |
| --- | --- |
| cellphone_events.parquet | cc8fce70c908e39685615b2080fe474d2ed3f230c3439175b22c9f9463c8251b |
| cellphone_events_sp_capital.parquet | 7d3ccc31c42c155fe8d04d806f125be7731517b1e7621423d05ba209a5de59c6 |
| cellphone_records.parquet | ed36035bcef5f31146f05e17eee77a4c46a25a9d2770ac4595137239f049710b |
