# Spatial Business Discovery — celulares SSP-SP 2026

Pipeline `cellphones-business-1.5.0`. Análise descritiva interna; sem ranking público de locais, classificação de segurança ou Risk Score.

## População

87494 eventos únicos de ocorrência em 2026, criminal_risk_excluded=false, phone_theft/phone_robbery. Janela observada: 2026-01-01 a 2026-08-31 (243 dias de calendário); não é o ano completo. 1466 células r8 diretas e 7766 células r9 ocupadas.

A seleção faz conferência por event_id com os eventos canônicos, igualdade da população e dos atributos entre r8/r9, consenso do ano/data e resolução H3. Mantêm-se as exclusões geográficas da Sprint 1.4: localização válida única e envelope local de plausibilidade. Outros anos e datas desconhecidas não entram na análise principal.

| Ano na entrada espacial | Eventos |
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

| Mês | Eventos | Células r8 ativas |
| --- | --- | --- |
| 2026-01 | 9110 | 1209 |
| 2026-02 | 10330 | 1185 |
| 2026-03 | 10556 | 1220 |
| 2026-04 | 11379 | 1238 |
| 2026-05 | 12663 | 1224 |
| 2026-06 | 11428 | 1207 |
| 2026-07 | 11387 | 1178 |
| 2026-08 | 10641 | 1194 |

Ausência de eventos em um dia/mês não comprova ausência de crimes nem disponibilidade da fonte. active_days/active_months medem dias/meses com registros, não cobertura de observação ou exposição. events_per_active_day exclui dias sem registro; não equivale a uma taxa diária pelo calendário.

## Distribuição r8

| Estatística | Eventos por célula |
| --- | --- |
| min | 1.00 |
| p25 | 12.00 |
| median | 27.00 |
| p75 | 53.00 |
| p90 | 119.00 |
| p95 | 221.00 |
| max | 1749.00 |

Média: 59.68 eventos/célula. Quantis por interpolação linear em (n−1)×p, células ocupadas com pesos iguais. Células vazias não fazem parte do denominador.

| Eventos estritamente abaixo de | Células | % células | Eventos | % eventos |
| --- | --- | --- | --- | --- |
| 5 | 189 | 12.89 | 365 | 0.42 |
| 10 | 312 | 21.28 | 1232 | 1.41 |
| 20 | 543 | 37.04 | 4592 | 5.25 |
| 30 | 781 | 53.27 | 10406 | 11.89 |
| 50 | 1071 | 73.06 | 21585 | 24.67 |

## Composição e sinais

| Sinal | Eventos | % da população |
| --- | --- | --- |
| phone_theft | 56043 | 64.05 |
| phone_robbery | 31451 | 35.95 |
| EXACT | 53012 | 60.59 |
| PERIOD_ONLY | 34248 | 39.14 |
| UNKNOWN | 234 | 0.27 |
| vehicle_context | 2708 | 3.10 |

Cada célula possui contagens de furto/roubo, robbery_share, cobertura temporal, contexto veicular, active_days, active_months, events_per_active_day, max_events_single_day e participação dos três dias mais concentrados. Esses dados estão nos Parquets internos e consultas SQL; identificadores de células não são listados neste relatório.

**robbery_share é composição das ocorrências selecionadas, não probabilidade de vitimização.** Uma participação elevada com poucos eventos tem forte incerteza. Estes dados não têm denominador de população, mobilidade ou exposição.

Coortes exploratórias: alto volume = n ≥ p75 (53.00) e baixo robbery_share ≤ 0,25; volume menor = n < mediana (27.00) e alto robbery_share ≥ 0,75. Esses cortes servem para comparação descritiva, sem rótulos de segurança.

| Coorte | Células | Eventos | n mínimo | n máximo | Share agregado | Passam triagem temporal | n < 10 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| high_volume_low_robbery_share | 116 | 33217 | 58 | 1749 | 0.19 | 112 | 0 |
| lower_volume_high_robbery_share | 186 | 1410 | 1 | 26 | 0.85 | 78 | 125 |

## Estabilidade temporal

| Métrica r8 | Estatística | Valor |
| --- | --- | --- |
| active_days | min | 1.00 |
| active_days | median | 25.00 |
| active_days | p90 | 84.00 |
| active_days | max | 241.00 |
| active_months | min | 1.00 |
| active_months | median | 8.00 |
| active_months | p90 | 8.00 |
| active_months | max | 8.00 |
| events_per_active_day | min | 1.00 |
| events_per_active_day | median | 1.12 |
| events_per_active_day | p90 | 1.43 |
| events_per_active_day | max | 7.65 |
| max_day_share | min | 0.01 |
| max_day_share | median | 0.08 |
| max_day_share | p90 | 0.40 |
| max_day_share | max | 1.00 |
| max_events_single_day | min | 1.00 |
| max_events_single_day | median | 2.00 |
| max_events_single_day | p90 | 5.00 |
| max_events_single_day | max | 158.00 |
| top3_day_share | min | 0.04 |
| top3_day_share | median | 0.19 |
| top3_day_share | p90 | 1.00 |
| top3_day_share | max | 1.00 |

Triagem exploratória: active_days ≥ 5, active_months ≥ 2, max_day_share ≤ 25% e top3_day_share ≤ 50%. Concentração em poucos dias = um dia >25% ou três dias >50%. Não é teste formal de anomalia nem comprovação de independência estatística. Mostramos o total e subconjuntos com n ≥ 10 e n ≥ 30 para distinguir esparsidade de concentração em células maiores.

| Coorte r8 | Células | Somente 1 dia | Somente 1 mês | Concentradas | Eventos nessas células | Passam triagem | Maior contagem diária |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all_occupied | 1466 | 92 | 96 | 243 | 1529 | 1223 | 158 |
| at_least_10 | 1154 | 0 | 0 | 11 | 911 | 1143 | 158 |
| at_least_30 | 685 | 0 | 0 | 4 | 813 | 681 | 158 |

Eventos concentrados em poucos dias permanecem na base e recebem indicador diagnóstico, sem serem classificados como erro. Podem refletir evento real, atraso de registro, problemas de geocodificação ou dependência entre ocorrências. Exigem investigação antes de generalização.

## Minimum sample size

Retenção usa n ≥ limiar. Percentuais de células usam todas as células ocupadas da camada; percentuais de eventos usam a população principal completa. O filtro temporal é mostrado separadamente, sem ocultar a cobertura perdida.

### Baseline r8 direta

| n mínimo | Células | % células | % eventos | Células + triagem temporal | % eventos + triagem | Concentradas apesar de n |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 1154 | 78.72 | 98.59 | 1143 | 97.55 | 11 |
| 20 | 923 | 62.96 | 94.75 | 918 | 93.80 | 5 |
| 30 | 685 | 46.73 | 88.11 | 681 | 87.18 | 4 |
| 50 | 395 | 26.94 | 75.33 | 391 | 74.40 | 4 |

### Detalhe r9

| n mínimo | Células | % células | % eventos | Células + triagem temporal | % eventos + triagem |
| --- | --- | --- | --- | --- | --- |
| 10 | 1964 | 25.29 | 75.65 | 1904 | 72.91 |
| 20 | 852 | 10.97 | 58.48 | 835 | 56.35 |
| 30 | 550 | 7.08 | 50.42 | 535 | 48.34 |
| 50 | 312 | 4.02 | 40.15 | 298 | 38.12 |

### Suporte dos recortes dentro de células r8 retidas

| n mínimo total | Furtos abaixo de n | Roubos abaixo de n | EXACT abaixo de n | Veicular abaixo de n |
| --- | --- | --- | --- | --- |
| 10 | 326 | 214 | 149 | 1110 |
| 20 | 434 | 417 | 268 | 913 |
| 30 | 350 | 400 | 267 | 681 |
| 50 | 169 | 271 | 147 | 394 |

O suporte do total não garante suporte para furto, roubo, hora ou contexto veicular. Recontar amostras em cada categoria e janela; não transferir automaticamente confiança do total para um subconjunto.

## Estratégia hierárquica

6345 eventos (7.25%) possuem r8 direto diferente do parent lógico do r9. Há 1475 parents r8 ocupados. A hierarquia H3 tem contenção lógica exata, mas contenção geográfica aproximada ([documentação H3](https://h3geo.org/docs/highlights/indexing/)).

A comparação mantém r8 direto como baseline e cria r8_parent em separado pela soma dos eventos de seus filhos r9. Fallback conceitual: usar r9 se houver suporte; caso contrário consultar seu parent r8 com suporte; se ambos falharem, indicar suporte insuficiente. Nunca substituir automaticamente por dado de outra célula r8 direta.

| n mínimo | Cenário | Destino conceitual | Células r9 | Eventos |
| --- | --- | --- | --- | --- |
| 10 | count_only | insufficient_support | 696 | 1267 |
| 10 | count_only | parent_r8 | 5106 | 20041 |
| 10 | count_only | r9 | 1964 | 66186 |
| 10 | with_temporal_screen | insufficient_support | 749 | 2012 |
| 10 | with_temporal_screen | parent_r8 | 5113 | 21690 |
| 10 | with_temporal_screen | r9 | 1904 | 63792 |
| 20 | count_only | insufficient_support | 1787 | 4601 |
| 20 | count_only | parent_r8 | 5127 | 31724 |
| 20 | count_only | r9 | 852 | 51169 |
| 20 | with_temporal_screen | insufficient_support | 1816 | 5307 |
| 20 | with_temporal_screen | parent_r8 | 5115 | 32886 |
| 20 | with_temporal_screen | r9 | 835 | 49301 |
| 30 | count_only | insufficient_support | 3219 | 10289 |
| 30 | count_only | parent_r8 | 3997 | 33093 |
| 30 | count_only | r9 | 550 | 44112 |
| 30 | with_temporal_screen | insufficient_support | 3243 | 10999 |
| 30 | with_temporal_screen | parent_r8 | 3988 | 34202 |
| 30 | with_temporal_screen | r9 | 535 | 42293 |
| 50 | count_only | insufficient_support | 5046 | 21201 |
| 50 | count_only | parent_r8 | 2408 | 31166 |
| 50 | count_only | r9 | 312 | 35127 |
| 50 | with_temporal_screen | insufficient_support | 5071 | 21950 |
| 50 | with_temporal_screen | parent_r8 | 2397 | 32194 |
| 50 | with_temporal_screen | r9 | 298 | 33350 |

Cada evento pertence a exatamente uma decisão em cada cenário. Os totais apresentados não somam novamente os eventos do parent, que já inclui filhos. Uma futura consulta deve retornar um nível por vez e explicitar o nível usado. Não implementamos roteamento no Risk Engine.

## Limitações e reprodutibilidade

A triagem temporal é uma hipótese de descoberta, não um teste de significância ou confiança calibrada. A mesma janela é usada para explorar e avaliar os cortes; validação fora da amostra e em janelas móveis ainda é necessária. Datas de ocorrência em 2026 não significam coleta completa até dezembro. Os vieses de registro, geocodificação e seleção geográfica da fonte permanecem.

SQL reutilizável em `data-pipeline/sql/spatial/`, dialeto SQLite, executado em conexão em memória. Parquets de diagnóstico em `data/processed/spatial/business/`, ignorados pelo Git. Todos os identificadores por célula ficam nesses arquivos internos, ordenados por layer/h3_cell, sem ranking público.

| Entrada | SHA-256 |
| --- | --- |
| cellphone_events_sp_capital.parquet | 7d3ccc31c42c155fe8d04d806f125be7731517b1e7621423d05ba209a5de59c6 |
| spatial/cellphone_spatial_events_r8.parquet | d6b5be0cf08adc78bf600c739b827902265be3d5f40cda6c0f3e2d6c1e413c85 |
| spatial/cellphone_spatial_events_r9.parquet | 4b45332e68df8eab68917cf630224ca368ac03d86faf03574e0a904e725d2846 |

| Saída interna | SHA-256 |
| --- | --- |
| cellphones_2026_business_cells.parquet | 0f44199f9596a2307ea17776f1f04cec43847f4c80320e97ff6fa371b375f638 |
| cellphones_2026_business_months.parquet | 24f1e413aa3c8bb81ebf0915e306c870a61d3d4d49481ba2e6dd82ca6a9ab770 |
| cellphones_2026_business_summary.json | fe860073cc4112bc14c8495e22af092ceab342ce83d7a7f4d74aa5a6eed59d20 |

## Recomendações provisórias

| Parâmetro | Recomendação |
| --- | --- |
| baseline_resolution | 8, provisória, usando indexação direta na análise de baseline. |
| detail_resolution | 9, apenas onde o próprio recorte tem suporte de volume e diversidade temporal. |
| minimum_sample_size | 20 eventos por célula/janela como candidato inicial, sempre combinado à triagem temporal: cobre 94.75% dos eventos (93.80% com triagem temporal), versus 88.11% para 30 e 75.33% para 50. De 20 para 30 perde-se 6.65 pontos percentuais de cobertura e reduz-se de 5 para 4 células concentradas; a triagem temporal é mais direta para esse problema que elevar apenas n. Usar 30/50 como cenários mais conservadores. Não é garantia estatística; reavaliar por categoria, janela recente e validação fora da amostra. |
| hierarchical_fallback | r9 → parent lógico r8; exigir suporte também no parent, sem misturar agregados r8 diretos. Se ambos insuficientes, manter indisponibilidade explícita. Ainda conceitual. |
| spatial_confidence | Representar evidências separadas: n, active_days, active_months, max_day_share, top3_day_share, cobertura EXACT/PERIOD_ONLY/UNKNOWN, qualidade geográfica e nível espacial usado. Não converter agora em score ou probabilidade. Triagem temporal exploratória: ≥5 dias, ≥2 meses, ≤25% em um dia e ≤50% em três dias, sujeita à revisão humana. |
