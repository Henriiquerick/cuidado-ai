# H3 Spatial Foundation — celulares SSP-SP 2026

Pipeline `cellphones-h3-1.4.0`; h3-py `4.5.0`. Entrada: `cellphone_events_sp_capital.parquet`; SHA-256 `7d3ccc31c42c155fe8d04d806f125be7731517b1e7621423d05ba209a5de59c6`.

## População e exclusões

| Etapa | Eventos |
| --- | --- |
| Entrada | 116178 |
| conflicting_valid_locations | 103 |
| criminal_risk_excluded | 17837 |
| no_valid_location | 9442 |
| outside_capital_envelope | 9 |
| Espacialmente elegíveis | 88787 |

As exclusões são mutuamente exclusivas, na ordem: capital, exclusão criminal, categoria/ambiguidade, ausência de localização válida, múltiplas localizações válidas, fora do envelope local. Cada evento conta uma vez por resolução. A população é idêntica em todas as resoluções; nenhum BO é ponderado pelo número de records.

Envelope local configurável (sul, norte, oeste, leste): (-24.05, -23.31, -46.89, -46.31). Padrão baseado no retângulo de distritos publicado no [DataGEO](https://datageo.ambiente.sp.gov.br/geoportal/catalog/search/resource/details.page?uuid=%7B10787319-DEDC-42F7-BB0A-36CA918C4B82%7D): latitude [-24.00,-23.36], longitude [-46.84,-46.36], acrescido de margem analítica de 0,05° por lado. Fonte histórica (2011, metadado 2014); margem é decisão desta análise, não limite oficial atual. A checagem remove incoerências espaciais evidentes e não prova pertença municipal.

Somente capital_status=CONFIRMED, city_normalized_values=[SAO PAULO], criminal_risk_excluded=false, crime_ambiguous=false e phone_theft/phone_robbery. Observações exigem location_quality=VALID e revalidação numérica finita/global/envelope brasileiro. Observações de outras qualidades são ignoradas, nunca corrigidas. Exige-se exatamente um par válido distinto; pontos divergentes não são fundidos mesmo se caírem na mesma célula.

Eventos aceitos com observações adicionais ignoradas: 16. Conflitos temporais preservados como nulos/UNKNOWN: 0.

## Comparação

| Resolução | Células | Média | Mediana | p90 | p95 | 1 evento | 1–5 eventos | Máximo | MB Parquet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | 1466 | 60.56 | 27.5 | 119.50 | 223.50 | 87 | 209 (14.26%) | 1765 | 3.34 |
| 9 | 7802 | 11.38 | 5.0 | 21.00 | 41.95 | 1214 | 4450 (57.04%) | 776 | 3.59 |
| 10 | 23289 | 3.81 | 2 | 7.00 | 12.00 | 11321 | 20134 (86.45%) | 513 | 4.19 |

Métricas sobre células ocupadas, não sobre todas as células do município. Poucos eventos = 1 a 5 (inclui singletons); limiar apenas descritivo. p90/p95 usam interpolação linear em (n−1)×p. Total acumulado de todos os anos presentes, sem denominador populacional ou ajuste por exposição. robbery_share = roubos/(furtos+roubos); é composição das ocorrências selecionadas, não probabilidade de vitimização.

| Resolução | Área média global km² | Aresta média global m | % eventos em células com 1–5 | % eventos na maior célula |
| --- | --- | --- | --- | --- |
| 8 | 0.7373 | 531.4 | 0.53 | 1.99 |
| 9 | 0.1053 | 200.8 | 13.13 | 0.87 |
| 10 | 0.0150 | 75.9 | 40.58 | 0.58 |

Áreas e arestas médias globais são calculadas pela biblioteca; células locais variam. Fonte: [tabelas oficiais H3](https://h3geo.org/docs/core-library/restable/).

## Distribuição espacial

Mapa interno em `data/processed/spatial/cellphones_h3_distribution.svg`, com mesma extensão e escala de contagem nas três resoluções. Os Parquets de células incluem centros e área; o índice H3 permite obter o polígono. Não são exibidos pontos de eventos individuais.

A capital é identificada pelo campo de cidade da camada canônica e pelo envelope local de plausibilidade. VALID sozinho verifica apenas um envelope brasileiro. Nenhuma dessas verificações comprova fronteira municipal nem precisão de geocodificação. Concentrações devem ser auditadas antes de uso operacional; não foi introduzida uma malha territorial externa.

### Resolução 8

| Faixa de eventos | Células |
| --- | --- |
| 1 | 87 |
| 2–5 | 122 |
| 6–20 | 352 |
| 21–100 | 728 |
| >100 | 177 |

| Top célula | Eventos | Furtos | Roubos |
| --- | --- | --- | --- |
| 88a8100c15fffff | 1765 | 1344 | 421 |
| 88a8100c19fffff | 1395 | 1093 | 302 |
| 88a8100c11fffff | 1331 | 1000 | 331 |
| 88a8100cc7fffff | 1256 | 1097 | 159 |
| 88a8100c17fffff | 1222 | 878 | 344 |
| 88a8100ea5fffff | 1119 | 944 | 175 |
| 88a8100e87fffff | 1080 | 848 | 232 |
| 88a8100c03fffff | 954 | 761 | 193 |
| 88a8100e81fffff | 935 | 690 | 245 |
| 88a8100c3bfffff | 842 | 630 | 212 |

Extensão dos centros ocupados: latitude -23.900 a -23.345; longitude -46.867 a -46.364.

### Resolução 9

| Faixa de eventos | Células |
| --- | --- |
| 1 | 1214 |
| 2–5 | 3236 |
| 6–20 | 2534 |
| 21–100 | 705 |
| >100 | 113 |

| Top célula | Eventos | Furtos | Roubos |
| --- | --- | --- | --- |
| 89a8100c333ffff | 776 | 717 | 59 |
| 89a8100e80fffff | 706 | 557 | 149 |
| 89a8100cc6bffff | 653 | 597 | 56 |
| 89a8100c17bffff | 456 | 363 | 93 |
| 89a8100c173ffff | 451 | 306 | 145 |
| 89a8100c187ffff | 430 | 328 | 102 |
| 89a8100c147ffff | 418 | 304 | 114 |
| 89a8100c197ffff | 370 | 297 | 73 |
| 89a8100c103ffff | 359 | 290 | 69 |
| 89a8100ea5bffff | 353 | 319 | 34 |

Extensão dos centros ocupados: latitude -23.898 a -23.348; longitude -46.868 a -46.367.

### Resolução 10

| Faixa de eventos | Células |
| --- | --- |
| 1 | 11321 |
| 2–5 | 8813 |
| 6–20 | 2541 |
| 21–100 | 578 |
| >100 | 36 |

| Top célula | Eventos | Furtos | Roubos |
| --- | --- | --- | --- |
| 8aa8100c332ffff | 513 | 476 | 37 |
| 8aa8100cc697fff | 334 | 314 | 20 |
| 8aa8100cc6affff | 295 | 266 | 29 |
| 8aa8100c1877fff | 278 | 206 | 72 |
| 8aa8100e80dffff | 270 | 208 | 62 |
| 8aa8100cc6c7fff | 239 | 211 | 28 |
| 8aa8100c1017fff | 200 | 159 | 41 |
| 8aa8100e80d7fff | 198 | 170 | 28 |
| 8aa81005314ffff | 193 | 181 | 12 |
| 8aa8100e872ffff | 192 | 156 | 36 |

Extensão dos centros ocupados: latitude -23.899 a -23.347; longitude -46.867 a -46.366.

## Tempo e contexto

| Ano de ocorrência | Eventos |
| --- | --- |
| 2006 | 1 |
| 2007 | 2 |
| 2009 | 1 |
| 2014 | 1 |
| 2015 | 5 |
| 2016 | 15 |
| 2018 | 1 |
| 2019 | 2 |
| 2020 | 4 |
| 2021 | 1 |
| 2022 | 9 |
| 2023 | 17 |
| 2024 | 32 |
| 2025 | 1202 |
| 2026 | 87494 |

| Precisão temporal | Eventos |
| --- | --- |
| EXACT | 53583 |
| PERIOD_ONLY | 34957 |
| UNKNOWN | 247 |

Eventos com contexto veicular: 2732. Datas/horas/períodos só são escalares quando consensuais e sem ausência parcial; divergências ficam nulas, com temporal_conflict=true e precisão UNKNOWN. As listas originais seguem na camada canônica pelo event_id.

## Trade-offs e recomendação

Recomendo inicialmente resolução 8 para a base analítica, sujeita à revisão humana. Nesta população, ela tem mediana de 27,5 eventos por célula e 14,26% das células com 1–5 eventos. A resolução 9 reduz a mediana a 5 e eleva a esparsidade a 57,04%; na 10, a mediana é 2 e a esparsidade 86,45%. A resolução 8 prioriza suporte estatístico, menor singularização e menor volume de polígonos, ao custo de menor detalhe espacial e áreas mais amplas para geofencing. Manter 9 como candidata a visualização detalhada, condicionada a regras de suporte/privacidade; não adotar 10 como padrão com estes dados. Ainda é necessário reavaliar janelas recentes, recortes temporais e a qualidade posicional antes de uso operacional. Esta recomendação é específica do snapshot e envelope acima, não uma prova de estabilidade nem uma decisão de produto definitiva. A recomendação é revisável, não seleciona nem altera as saídas; --resolutions mantém todos os níveis solicitados.

- Precisão espacial: resolução mais fina localiza a célula com maior detalhe, mas não melhora a precisão da coordenada SSP. Resolução 10 pode dar aparência de precisão superior à fonte.

- Estabilidade: subdividir a mesma população aumenta a quantidade de células esparsas. Recortes futuros por hora, categoria e janela recente reduzirão mais o suporte; estas métricas acumuladas não comprovam estabilidade nesses recortes.

- Privacidade: células menores e combinação com data/hora facilitam singularização. H3 não anonimiza eventos. Parquets por evento são internos, ignorados pelo Git; publicação exigirá regras adicionais de agregação/supressão.

- Volume: os eventos exportados têm a mesma contagem por resolução; a quantidade de agregados e polígonos cresce. A tabela mede os bytes reais dos dois Parquets por nível.

- Geofencing: células maiores reduzem o número de regiões candidatas, mas antecipam/ampliam a área de alerta. Células menores exigem atualização mais frequente. Hexágonos não são geofences circulares nativas; adaptação e limites do sistema operacional continuam pendentes.

- Mapa: resolução 8 facilita visão geral, 9 pode oferecer detalhe intermediário, 10 exige zoom e tratamento de esparsidade. Ausência de dados ou poucas ocorrências não indica segurança.

## Warnings e integridade

Nenhum Risk Score, rótulo de segurança, API, banco ou serviço externo foi implementado. Recorte sem malha municipal oficial; lacunas geográficas e exclusões podem enviesar a cobertura. A recomendação permanece provisória e revisável.

| Saída | SHA-256 |
| --- | --- |
| cellphone_h3_cells_r10.parquet | c4b2039d52d07399c1b011bcf49d9eea4420d355d6293d9bb9530da5cd099cbf |
| cellphone_h3_cells_r8.parquet | 518812cb30ea24db3a1da0488a17e91b078f2ead110c75e2dfaa1367487091ad |
| cellphone_h3_cells_r9.parquet | 1e8c866992669efa75ab6004248ed96400f328619a36789983d7c39d76cfdbed |
| cellphone_spatial_events_r10.parquet | f964d2a6646baa9fe4b8cec5e4d7d3084c7ac7dd58e8693752ed7740ff82dab7 |
| cellphone_spatial_events_r8.parquet | d6b5be0cf08adc78bf600c739b827902265be3d5f40cda6c0f3e2d6c1e413c85 |
| cellphone_spatial_events_r9.parquet | 4b45332e68df8eab68917cf630224ca368ac03d86faf03574e0a904e725d2846 |
| cellphones_h3_distribution.svg | 9b5236fcab159652ce82ddbf14914fe1f3a925889083e2ba1b981c7ccd746c3d |
