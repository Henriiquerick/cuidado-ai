# Risk Engine v0 — índice histórico experimental e validação temporal

Versão `risk-index-v0.1.0`. 64724 eventos no treino e 22028 na validação. O índice mede posição relativa de concentração histórica. Não é probabilidade de crime, percentual de risco ou chance de vitimização. Não há rótulos públicos de segurança, integração de produto ou frases para usuários.

## Resultado principal

O cenário principal foi fixado como `volume_rank` antes de executar a validação. Em uma resolução nativa, a transformação monotônica preserva o ranking da contagem histórica: igualdade com esse baseline é esperada e não constitui ganho preditivo. O fallback pode alterar o ranking e deve ser julgado separadamente. Nenhum vencedor do holdout é promovido automaticamente.

| Avaliação | Cenário | Células avaliadas | Spearman | % futuro no top 10% | % futuro no top 20% | % futuro no top 30% |
| --- | --- | --- | --- | --- | --- | --- |
| r8_parent | train_event_count | 759 | 0.8022 | 41.9557 | 54.9864 | 63.0274 |
| r8_parent | volume_rank | 759 | 0.8022 | 41.9557 | 54.9864 | 63.0274 |
| r9_native | train_event_count | 584 | 0.7234 | 17.2217 | 25.0009 | 30.4390 |
| r9_native | volume_rank | 584 | 0.7234 | 17.2217 | 25.0009 | 30.4390 |
| r9_hierarchy | train_event_count | 5319 | 0.6797 | 48.9799 | 61.2457 | 69.1655 |
| r9_hierarchy | volume_rank | 5319 | 0.5055 | 46.6758 | 58.1831 | 64.7996 |

## Split, disponibilidade e leakage

Treino: 2026-01-01 a 2026-06-30, inclusive. Validação: 2026-07-01 a 2026-08-31, inclusive. Data da ocorrência define a janela, não o nome do arquivo nem o ano de registro. Para o treino exige-se também que todas as datas de registro disponíveis estejam preenchidas e que a maior seja anterior ou igual ao fim do treino; registros posteriores, ausentes ou anteriores à ocorrência são excluídos do treino.

| Destino | Eventos | Primeira ocorrência | Última ocorrência | Último registro |
| --- | --- | --- | --- | --- |
| outside_windows | 1293 | 2006-12-21 | 2025-12-31 | 2026-08-31 |
| train | 64724 | 2026-01-01 | 2026-06-30 | 2026-06-30 |
| train_inconsistent_registration | 1 | 2026-01-18 | 2026-01-18 | 2026-01-12 |
| train_late_registration | 741 | 2026-01-03 | 2026-06-30 | 2026-08-30 |
| validation | 22028 | 2026-07-01 | 2026-08-31 | 2026-08-31 |

A função de ajuste recebe apenas eventos de treino e rejeita datas fora da janela. Priors, recência, quantis, ranks, suporte, universo geográfico e perfis temporais são calculados exclusivamente desse conjunto. A avaliação recebe o modelo congelado; seu hash é verificado antes/depois. O audit SQL exige zero violações. Testes alteram eventos futuros e confirmam que o ajuste permanece idêntico.

**Limite da afirmação de ausência de leakage:** isso verifica separação computacional e a data de registro, mas não reconstrói um snapshot realmente disponível em junho. Revisões posteriores de rubrica, geocodificação ou BO não têm histórico suficiente na fonte. Além disso, os limiares solicitados vieram da Sprint 1.5, que já explorou janeiro–agosto: este holdout é retrospectivo e não totalmente intocado no desenho do experimento. Uma nova janela ainda não explorada é necessária para confirmação independente.

## Geografia e população de avaliação

São usados apenas eventos da capital confirmada, criminal_risk_excluded=false, furto/roubo não ambíguos e localização elegível da Sprint 1.4, revalidada contra os canônicos. A única entrada espacial é r9. Toda célula r8 é `cell_to_parent(r9, 8)`; r8_direct não é lido nem combinado. A [hierarquia lógica H3](https://h3geo.org/docs/api/hierarchy/) determina o ancestral.

Universo r8: parents ocupados no treino. Universo r9: todos os filhos lógicos desses parents, incluindo filhos com zero eventos de treino. Esse universo é congelado antes de ler os resultados futuros; eventos de validação fora dele são contabilizados como fora de cobertura. Não representa todas as células do município.

r8_parent e r9_native usam suporte local. r9_hierarchy tenta r9 e depois seu parent r8. Quando o parent é usado, volume e massa de recência são divididos pelo número de filhos H3, usualmente sete. Isso cria uma hipótese explícita de distribuição uniforme para comparar volumes na mesma escala r9, sem atribuir todo o volume do parent a cada filho. As evidências de amostra continuam sendo as do parent. O índice relativo é recalibrado no conjunto de consultas suportadas de cada avaliação; valores entre avaliações diferentes não são intercambiáveis.

| Avaliação | Universo | Ocupadas no treino | Com suporte | Fallback | Sem suporte | Futuro com suporte | Futuro via parent | Futuro sem suporte | Futuro fora do universo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r8_parent | 1451 | 1451 | 759 | 0 | 692 | 19560 | 0 | 2441 | 27 |
| r9_native | 10157 | 7367 | 584 | 0 | 9573 | 11072 | 0 | 10929 | 27 |
| r9_hierarchy | 10157 | 7367 | 5319 | 4735 | 4838 | 19636 | 8564 | 2365 | 27 |

Células sem suporte recebem índice nulo, nunca zero como substituto de indisponibilidade. Na avaliação suportada, células com zero ocorrências futuras continuam incluídas. Percentuais de captura usam todos os eventos futuros da categoria como denominador, inclusive os sem cobertura. A correlação usa apenas o mesmo conjunto suportado para modelo e baseline. Métricas adicionais do baseline em todo o universo estão no JSON interno.

## Fórmulas e cenários fixados

Seja n a contagem de treino na origem escolhida e d=1 em nível nativo, ou d=número de filhos em fallback. O volume comparável é v=n/d. `spatial_volume_signal=v`; `theft_signal` e `robbery_signal` são volumes da categoria com suporte próprio e fallback próprio. `sample_support` é um predicado de evidências, não um peso do índice.

Índice principal: **historical_risk_index = 100 × (midrank(v) − 0,5) / M**, onde M é o número de células suportadas da avaliação. Empates recebem rank médio; um conjunto constante recebe 50. A escala 0–100 é uma posição relativa interna, não uma calibração de probabilidade. `theft_index` e `robbery_index` usam a mesma fórmula no respectivo conjunto suportado da categoria.

Normalização alternativa: `volume_log = 100 × min(log1p(v) / log1p(q95(v)), 1)`. O corte é aprendido no treino; a saturação reduz a dominância das maiores células, mas também cria empates e pode piorar a ordenação.

Composição global do treino: p0 = roubos/total = 0.363389. Suavização: **p_s = (r + k × p0)/(n + k)**, com k em [10, 20, 50] e referência diagnóstica k=20. Equivale à média posterior de uma proporção binomial com prior Beta(k×p0, k×(1−p0)), quando 0<p0<1. Quanto menor n, maior a contração para p0. Os extremos p0=0/1 são tratados como suavização algébrica. Nenhuma proporção bruta alimenta os cenários de composição.

A referência p0 não é uma taxa de vitimização: é a composição das ocorrências registradas no treino. Os cenários de composição combinam rank de volume e rank de p_s; não atribuem peso de gravidade moral a categorias. A proporção bruta aparece apenas como comparador diagnóstico na validação da suavização.

Recência: `R_h = sum(2**(-idade_em_dias/h))/d`, idade em relação a 2026-06-30, h em [30, 90]. Cenários isolados usam rank(R_h). Misturas usam `(1−w)×rank(v) + w×rank(R_90)`, w em [0.25, 0.5, 0.75]. Para composição, a mesma mistura usa rank(p_s), w em [0.25, 0.5], cruzado com os três k. São hipóteses de sensibilidade declaradas, não pesos otimizados no holdout.

`temporal_signal = 1−max_day_share` descreve dispersão temporal do treino. O cenário `diffuse_volume` ordena `v×temporal_signal`; testa penalização adicional de concentração diária. Ele não converte períodos em horas nem infere uma distribuição horária.

## Suporte e confidence

| n mínimo | Dias ativos mínimos | Meses ativos mínimos | Máximo em 1 dia | Máximo em 3 dias |
| --- | --- | --- | --- | --- |
| 20 | 5 | 2 | 0.2500 | 0.5000 |

Todos os limites ficam em `src/risk/config_v0.json`, versionado e registrado no manifest. O mesmo predicado é reaplicado por categoria e por precisão temporal; suporte total não garante suporte de um recorte. active_days/active_months medem presença de registros, não disponibilidade da fonte ou exposição.

Confidence experimental: `MEDIUM` quando a origem escolhida atende à triagem; `LOW` quando nenhuma origem atende. HIGH não é emitido: não há calibração de confiabilidade que o justifique. Mantêm-se separados sample_size, active_days, active_months, max_day_share, top3_day_share, time_precision_coverage, spatial_resolution_used, fallback_used e evidências por categoria. Confidence não varia com o percentil do índice.

## Precisão temporal e fallback

| Janela | Precisão | Eventos |
| --- | --- | --- |
| train | EXACT | 38976 |
| train | PERIOD_ONLY | 25577 |
| train | UNKNOWN | 171 |
| validation | EXACT | 13664 |
| validation | PERIOD_ONLY | 8305 |
| validation | UNKNOWN | 59 |

O v0 é avaliado em contexto ALL_TIMES: temporal_modifier=1, com razão ALL_TIMES_CONTEXT. Não há ajuste horário aplicado ao índice. EXACT gera somente contagens de hora observada; PERIOD_ONLY gera somente contagens dos períodos originais; UNKNOWN não recebe hora nem período artificial. Os perfis ficam em Parquet separado.

Uma função diagnóstica de contexto consulta a mesma precisão no nível local; se insuficiente, tenta parent lógico; depois perfil global do treino; sem suporte global ou bucket nunca observado, retorna modificador neutro. A distribuição de uma precisão nunca é substituída pela de outra. Para bucket observado, o modificador local é p_s(bucket)/p_global(bucket), com a mesma fórmula de suavização e k configurado. No fallback global, ele é 1. O suporte é da distribuição por precisão, não uma afirmação de suficiência de cada hora isolada. Esses modificadores não foram validados por horário e não alimentam o índice principal.

| Avaliação | Precisão | Local | Parent | Global | Neutro |
| --- | --- | --- | --- | --- | --- |
| r8_parent | EXACT | 507 | 0 | 944 | 0 |
| r8_parent | PERIOD_ONLY | 234 | 0 | 1217 | 0 |
| r9_native | EXACT | 343 | 3206 | 6608 | 0 |
| r9_native | PERIOD_ONLY | 200 | 1442 | 8515 | 0 |
| r9_hierarchy | EXACT | 343 | 3206 | 6608 | 0 |
| r9_hierarchy | PERIOD_ONLY | 200 | 1442 | 8515 | 0 |

## Validação dos cenários

Spearman é a correlação de Pearson dos ranks médios, com empates. Entrada constante ou menos de duas células resulta em indefinido, não zero ([referência estatística](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html)). Não se calculam p-values que presumam independência espacial. As células não são observações independentes.

Top 10/20/30% e decis usam alocação fracionária de empates: no corte, todos os membros empatados recebem a mesma fração. Assim, identificadores H3 e volumes futuros não desempatarão scores. Contagens fracionárias representam alocação esperada dentro do empate; não são eventos adicionais. Os decis são frações de células suportadas, em ordem decrescente, não intervalos fixos da escala 0–100.

### r8_parent

| Cenário | Spearman | % top 10 | % top 20 | % top 30 |
| --- | --- | --- | --- | --- |
| train_event_count | 0.8022 | 41.9557 | 54.9864 | 63.0274 |
| volume_rank | 0.8022 | 41.9557 | 54.9864 | 63.0274 |
| volume_log | 0.8021 | 41.9557 | 54.9864 | 63.0274 |
| recency_30 | 0.8010 | 42.0297 | 55.2951 | 63.3648 |
| recency_90 | 0.8138 | 42.0828 | 55.2442 | 63.3094 |
| volume_recency_w0.25 | 0.8069 | 41.9630 | 55.0154 | 63.0824 |
| volume_recency_w0.5 | 0.8101 | 42.0283 | 55.0981 | 63.1160 |
| volume_recency_w0.75 | 0.8125 | 42.0379 | 55.1353 | 63.2776 |
| volume_composition_k10_w0.25 | 0.7276 | 30.8884 | 51.6561 | 61.0573 |
| volume_composition_k10_w0.5 | 0.3116 | 6.2856 | 14.5197 | 27.0560 |
| volume_composition_k20_w0.25 | 0.7265 | 30.0956 | 51.6960 | 60.9270 |
| volume_composition_k20_w0.5 | 0.3133 | 6.3982 | 13.3893 | 25.2901 |
| volume_composition_k50_w0.25 | 0.7247 | 28.3217 | 51.2938 | 60.8448 |
| volume_composition_k50_w0.5 | 0.3216 | 6.7559 | 13.4225 | 22.7070 |
| diffuse_volume | 0.8037 | 42.2140 | 55.1253 | 63.0487 |

### r9_native

| Cenário | Spearman | % top 10 | % top 20 | % top 30 |
| --- | --- | --- | --- | --- |
| train_event_count | 0.7234 | 17.2217 | 25.0009 | 30.4390 |
| volume_rank | 0.7234 | 17.2217 | 25.0009 | 30.4390 |
| volume_log | 0.7230 | 17.2217 | 25.0009 | 30.4390 |
| recency_30 | 0.7845 | 17.7265 | 25.3378 | 30.9797 |
| recency_90 | 0.7651 | 17.6621 | 25.3132 | 31.0096 |
| volume_recency_w0.25 | 0.7368 | 17.3752 | 25.0908 | 30.6719 |
| volume_recency_w0.5 | 0.7484 | 17.4433 | 25.1144 | 30.7581 |
| volume_recency_w0.75 | 0.7571 | 17.5477 | 25.1480 | 30.8653 |
| volume_composition_k10_w0.25 | 0.6709 | 12.2471 | 23.5055 | 29.7322 |
| volume_composition_k10_w0.5 | 0.3825 | 7.1672 | 14.1263 | 21.3587 |
| volume_composition_k20_w0.25 | 0.6703 | 11.8758 | 23.5137 | 29.7185 |
| volume_composition_k20_w0.5 | 0.3555 | 6.6325 | 12.4532 | 19.6084 |
| volume_composition_k50_w0.25 | 0.6698 | 12.8918 | 23.3775 | 29.6713 |
| volume_composition_k50_w0.5 | 0.3080 | 5.8407 | 11.8077 | 15.8752 |
| diffuse_volume | 0.7299 | 17.3570 | 25.0009 | 30.7454 |

### r9_hierarchy

| Cenário | Spearman | % top 10 | % top 20 | % top 30 |
| --- | --- | --- | --- | --- |
| train_event_count | 0.6797 | 48.9799 | 61.2457 | 69.1655 |
| volume_rank | 0.5055 | 46.6758 | 58.1831 | 64.7996 |
| volume_log | 0.5053 | 46.6758 | 58.1831 | 64.7996 |
| recency_30 | 0.5002 | 47.0937 | 58.1065 | 64.8472 |
| recency_90 | 0.5087 | 46.6615 | 58.1046 | 64.7776 |
| volume_recency_w0.25 | 0.5072 | 46.6569 | 58.1738 | 64.8573 |
| volume_recency_w0.5 | 0.5080 | 46.5875 | 58.2339 | 64.8803 |
| volume_recency_w0.75 | 0.5086 | 46.6547 | 58.2483 | 64.7851 |
| volume_composition_k10_w0.25 | 0.4749 | 37.9291 | 55.3730 | 63.9271 |
| volume_composition_k10_w0.5 | 0.2320 | 7.7908 | 16.7975 | 28.7300 |
| volume_composition_k20_w0.25 | 0.4745 | 36.8885 | 55.5488 | 63.8516 |
| volume_composition_k20_w0.5 | 0.2357 | 7.8112 | 15.9256 | 27.5157 |
| volume_composition_k50_w0.25 | 0.4735 | 36.3428 | 55.9377 | 63.7021 |
| volume_composition_k50_w0.5 | 0.2432 | 7.6584 | 15.0917 | 26.9265 |
| diffuse_volume | 0.5057 | 46.1808 | 58.2407 | 64.7746 |

## Eventos futuros por decil

| Avaliação | Cenário | Decil (1 = maior) | Células ponderadas | Eventos futuros | Eventos/célula |
| --- | --- | --- | --- | --- | --- |
| r8_parent | volume_rank | 1 | 75.9000 | 9242.0000 | 121.7655 |
| r8_parent | volume_rank | 2 | 75.9000 | 2870.4000 | 37.8182 |
| r8_parent | volume_rank | 3 | 75.9000 | 1771.2800 | 23.3370 |
| r8_parent | volume_rank | 4 | 75.9000 | 1344.6000 | 17.7154 |
| r8_parent | volume_rank | 5 | 75.9000 | 1017.2200 | 13.4021 |
| r8_parent | volume_rank | 6 | 75.9000 | 903.5000 | 11.9038 |
| r8_parent | volume_rank | 7 | 75.9000 | 669.1650 | 8.8164 |
| r8_parent | volume_rank | 8 | 75.9000 | 647.6850 | 8.5334 |
| r8_parent | volume_rank | 9 | 75.9000 | 589.3648 | 7.7650 |
| r8_parent | volume_rank | 10 | 75.9000 | 504.7852 | 6.6507 |
| r8_parent | train_event_count | 1 | 75.9000 | 9242.0000 | 121.7655 |
| r8_parent | train_event_count | 2 | 75.9000 | 2870.4000 | 37.8182 |
| r8_parent | train_event_count | 3 | 75.9000 | 1771.2800 | 23.3370 |
| r8_parent | train_event_count | 4 | 75.9000 | 1344.6000 | 17.7154 |
| r8_parent | train_event_count | 5 | 75.9000 | 1017.2200 | 13.4021 |
| r8_parent | train_event_count | 6 | 75.9000 | 903.5000 | 11.9038 |
| r8_parent | train_event_count | 7 | 75.9000 | 669.1650 | 8.8164 |
| r8_parent | train_event_count | 8 | 75.9000 | 647.6850 | 8.5334 |
| r8_parent | train_event_count | 9 | 75.9000 | 589.3648 | 7.7650 |
| r8_parent | train_event_count | 10 | 75.9000 | 504.7852 | 6.6507 |
| r9_native | volume_rank | 1 | 58.4000 | 3793.6000 | 64.9589 |
| r9_native | volume_rank | 2 | 58.4000 | 1713.6000 | 29.3425 |
| r9_native | volume_rank | 3 | 58.4000 | 1197.9000 | 20.5120 |
| r9_native | volume_rank | 4 | 58.4000 | 917.5400 | 15.7113 |
| r9_native | volume_rank | 5 | 58.4000 | 802.7886 | 13.7464 |
| r9_native | volume_rank | 6 | 58.4000 | 638.0484 | 10.9255 |
| r9_native | volume_rank | 7 | 58.4000 | 628.0231 | 10.7538 |
| r9_native | volume_rank | 8 | 58.4000 | 556.0789 | 9.5219 |
| r9_native | volume_rank | 9 | 58.4000 | 437.5508 | 7.4923 |
| r9_native | volume_rank | 10 | 58.4000 | 386.8703 | 6.6245 |
| r9_native | train_event_count | 1 | 58.4000 | 3793.6000 | 64.9589 |
| r9_native | train_event_count | 2 | 58.4000 | 1713.6000 | 29.3425 |
| r9_native | train_event_count | 3 | 58.4000 | 1197.9000 | 20.5120 |
| r9_native | train_event_count | 4 | 58.4000 | 917.5400 | 15.7113 |
| r9_native | train_event_count | 5 | 58.4000 | 802.7886 | 13.7464 |
| r9_native | train_event_count | 6 | 58.4000 | 638.0484 | 10.9255 |
| r9_native | train_event_count | 7 | 58.4000 | 628.0231 | 10.7538 |
| r9_native | train_event_count | 8 | 58.4000 | 556.0789 | 9.5219 |
| r9_native | train_event_count | 9 | 58.4000 | 437.5508 | 7.4923 |
| r9_native | train_event_count | 10 | 58.4000 | 386.8703 | 6.6245 |
| r9_hierarchy | volume_rank | 1 | 531.9000 | 10281.7500 | 19.3302 |
| r9_hierarchy | volume_rank | 2 | 531.9000 | 2534.8318 | 4.7656 |
| r9_hierarchy | volume_rank | 3 | 531.9000 | 1457.4662 | 2.7401 |
| r9_hierarchy | volume_rank | 4 | 531.9000 | 1126.0996 | 2.1171 |
| r9_hierarchy | volume_rank | 5 | 531.9000 | 960.8990 | 1.8065 |
| r9_hierarchy | volume_rank | 6 | 531.9000 | 882.3819 | 1.6589 |
| r9_hierarchy | volume_rank | 7 | 531.9000 | 662.0664 | 1.2447 |
| r9_hierarchy | volume_rank | 8 | 531.9000 | 638.5323 | 1.2005 |
| r9_hierarchy | volume_rank | 9 | 531.9000 | 586.5272 | 1.1027 |
| r9_hierarchy | volume_rank | 10 | 531.9000 | 505.4455 | 0.9503 |
| r9_hierarchy | train_event_count | 1 | 531.9000 | 10789.2947 | 20.2844 |
| r9_hierarchy | train_event_count | 2 | 531.9000 | 2701.9032 | 5.0797 |
| r9_hierarchy | train_event_count | 3 | 531.9000 | 1744.5708 | 3.2799 |
| r9_hierarchy | train_event_count | 4 | 531.9000 | 1192.6867 | 2.2423 |
| r9_hierarchy | train_event_count | 5 | 531.9000 | 887.8298 | 1.6692 |
| r9_hierarchy | train_event_count | 6 | 531.9000 | 746.2175 | 1.4029 |
| r9_hierarchy | train_event_count | 7 | 531.9000 | 556.7081 | 1.0466 |
| r9_hierarchy | train_event_count | 8 | 531.9000 | 418.1246 | 0.7861 |
| r9_hierarchy | train_event_count | 9 | 531.9000 | 368.8054 | 0.6934 |
| r9_hierarchy | train_event_count | 10 | 531.9000 | 229.8592 | 0.4321 |

## Furto e roubo separadamente

Cada índice de categoria exige suporte próprio. A comparação abaixo usa exatamente as mesmas células para índice da categoria e contagem histórica da categoria. O JSON também contém a capacidade de todos os cenários de ordenar furtos e roubos futuros, inclusive quando o alvo difere do sinal.

| Avaliação | Alvo | Cenário | Células | % cobertura futura | Spearman | % top 20 |
| --- | --- | --- | --- | --- | --- | --- |
| r8_parent | theft | theft_index | 358 | 80.3902 | 0.8702 | 48.9157 |
| r8_parent | theft | train_category_count | 358 | 80.3902 | 0.8702 | 48.9157 |
| r8_parent | robbery | robbery_index | 342 | 59.5728 | 0.7035 | 25.6721 |
| r8_parent | robbery | train_category_count | 342 | 59.5728 | 0.7035 | 25.6721 |
| r9_native | theft | theft_index | 420 | 53.9721 | 0.7002 | 26.0488 |
| r9_native | theft | train_category_count | 420 | 53.9721 | 0.7002 | 26.0488 |
| r9_native | robbery | robbery_index | 98 | 12.2167 | 0.5135 | 4.3319 |
| r9_native | robbery | train_category_count | 98 | 12.2167 | 0.5135 | 4.3319 |
| r9_hierarchy | theft | theft_index | 2511 | 80.7875 | 0.5648 | 55.1283 |
| r9_hierarchy | theft | train_category_count | 2511 | 80.7875 | 0.7708 | 57.9009 |
| r9_hierarchy | robbery | robbery_index | 2394 | 59.5728 | 0.3770 | 26.2470 |
| r9_hierarchy | robbery | train_category_count | 2394 | 59.5728 | 0.5307 | 29.7285 |

### Estabilidade entre julho e agosto

| Avaliação | Mês | Alvo | Cenário | Spearman | % top 20 |
| --- | --- | --- | --- | --- | --- |
| r8_parent | 2026-07 | total | volume_rank | 0.7663 | 55.0224 |
| r8_parent | 2026-07 | theft | volume_rank | 0.7178 | 63.3468 |
| r8_parent | 2026-07 | robbery | volume_rank | 0.5846 | 39.4762 |
| r8_parent | 2026-08 | total | volume_rank | 0.7446 | 54.9478 |
| r8_parent | 2026-08 | theft | volume_rank | 0.6929 | 64.2486 |
| r8_parent | 2026-08 | robbery | volume_rank | 0.5573 | 37.5506 |
| r8_parent | 2026-07 | total | train_event_count | 0.7663 | 55.0224 |
| r8_parent | 2026-07 | theft | train_event_count | 0.7178 | 63.3468 |
| r8_parent | 2026-07 | robbery | train_event_count | 0.5846 | 39.4762 |
| r8_parent | 2026-08 | total | train_event_count | 0.7446 | 54.9478 |
| r8_parent | 2026-08 | theft | train_event_count | 0.6929 | 64.2486 |
| r8_parent | 2026-08 | robbery | train_event_count | 0.5573 | 37.5506 |
| r9_native | 2026-07 | total | volume_rank | 0.6921 | 24.7616 |
| r9_native | 2026-07 | theft | volume_rank | 0.6870 | 30.2346 |
| r9_native | 2026-07 | robbery | volume_rank | 0.4225 | 14.5404 |
| r9_native | 2026-08 | total | volume_rank | 0.6473 | 25.2570 |
| r9_native | 2026-08 | theft | volume_rank | 0.6455 | 31.4393 |
| r9_native | 2026-08 | robbery | volume_rank | 0.4071 | 13.6930 |
| r9_native | 2026-07 | total | train_event_count | 0.6921 | 24.7616 |
| r9_native | 2026-07 | theft | train_event_count | 0.6870 | 30.2346 |
| r9_native | 2026-07 | robbery | train_event_count | 0.4225 | 14.5404 |
| r9_native | 2026-08 | total | train_event_count | 0.6473 | 25.2570 |
| r9_native | 2026-08 | theft | train_event_count | 0.6455 | 31.4393 |
| r9_native | 2026-08 | robbery | train_event_count | 0.4071 | 13.6930 |
| r9_hierarchy | 2026-07 | total | volume_rank | 0.4750 | 58.1676 |
| r9_hierarchy | 2026-07 | theft | volume_rank | 0.4697 | 67.4559 |
| r9_hierarchy | 2026-07 | robbery | volume_rank | 0.3271 | 40.8214 |
| r9_hierarchy | 2026-08 | total | volume_rank | 0.4524 | 58.1998 |
| r9_hierarchy | 2026-08 | theft | volume_rank | 0.4535 | 68.3266 |
| r9_hierarchy | 2026-08 | robbery | volume_rank | 0.3010 | 39.2574 |
| r9_hierarchy | 2026-07 | total | train_event_count | 0.6199 | 61.3311 |
| r9_hierarchy | 2026-07 | theft | train_event_count | 0.5821 | 70.1134 |
| r9_hierarchy | 2026-07 | robbery | train_event_count | 0.4330 | 44.9298 |
| r9_hierarchy | 2026-08 | total | train_event_count | 0.5911 | 61.1542 |
| r9_hierarchy | 2026-08 | theft | train_event_count | 0.5575 | 71.2796 |
| r9_hierarchy | 2026-08 | robbery | train_event_count | 0.3958 | 42.2146 |

### Suavização da composição

Erro absoluto entre composição estimada no treino e composição observada no futuro, ponderado pelo número de eventos futuros. Duas coortes distintas: células com suporte total no treino e células observadas com n abaixo do mínimo. Ambas exigem pelo menos um evento futuro, com o mesmo conjunto para todos os k. A segunda é somente diagnóstico da suavização em baixa amostra; não habilita índices sem suporte. Menor é melhor; não há seleção automática de k. A proporção futura também é ruidosa e não representa verdade populacional.

| Resolução | Coorte | Estimador | Células | Eventos futuros | Erro absoluto ponderado |
| --- | --- | --- | --- | --- | --- |
| 8 | supported | global_train | 758 | 19560 | 0.1641 |
| 8 | supported | raw_train | 758 | 19560 | 0.0829 |
| 8 | supported | 10 | 758 | 19560 | 0.0826 |
| 8 | supported | 20 | 758 | 19560 | 0.0843 |
| 8 | supported | 50 | 758 | 19560 | 0.0907 |
| 8 | below_minimum | global_train | 536 | 2090 | 0.3008 |
| 8 | below_minimum | raw_train | 536 | 2090 | 0.2377 |
| 8 | below_minimum | 10 | 536 | 2090 | 0.2501 |
| 8 | below_minimum | 20 | 536 | 2090 | 0.2625 |
| 8 | below_minimum | 50 | 536 | 2090 | 0.2785 |
| 9 | supported | global_train | 581 | 11072 | 0.1736 |
| 9 | supported | raw_train | 581 | 11072 | 0.0910 |
| 9 | supported | 10 | 581 | 11072 | 0.0907 |
| 9 | supported | 20 | 581 | 11072 | 0.0932 |
| 9 | supported | 50 | 581 | 11072 | 0.1024 |
| 9 | below_minimum | global_train | 4007 | 10112 | 0.3111 |
| 9 | below_minimum | raw_train | 4007 | 10112 | 0.2833 |
| 9 | below_minimum | 10 | 4007 | 10112 | 0.2801 |
| 9 | below_minimum | 20 | 4007 | 10112 | 0.2879 |
| 9 | below_minimum | 50 | 4007 | 10112 | 0.2983 |

## Falhas e resultados negativos

| Avaliação | Com suporte mas zero no futuro | n suficiente, triagem temporal falha | Eventos futuros sem suporte | Eventos futuros fora do universo |
| --- | --- | --- | --- | --- |
| r8_parent | 1 | 9 | 2441 | 27 |
| r9_native | 3 | 19 | 10929 | 27 |
| r9_hierarchy | 1653 | 19 | 2365 | 27 |

r8_parent: v0 − baseline = +0.0000 em Spearman e +0.0000 pontos percentuais na captura top 20%. A comparação não demonstra significância estatística nem autoriza promoção a produção.

r8_parent, recência 90 dias: delta Spearman +0.0116; delta captura top 20% +0.2579 p.p. É uma hipótese para nova validação, sem mudança do cenário principal.

r9_native: v0 − baseline = +0.0000 em Spearman e +0.0000 pontos percentuais na captura top 20%. A comparação não demonstra significância estatística nem autoriza promoção a produção.

r9_native, recência 90 dias: delta Spearman +0.0418; delta captura top 20% +0.3123 p.p. É uma hipótese para nova validação, sem mudança do cenário principal.

r9_hierarchy: v0 − baseline = -0.1741 em Spearman e -3.0625 pontos percentuais na captura top 20%. A comparação não demonstra significância estatística nem autoriza promoção a produção.

O fallback uniforme falhou frente ao baseline local nas duas métricas acima. A cobertura adicional não compensa automaticamente essa perda de ordenação; não recomendamos promover essa estratégia para uso operacional.

r9_hierarchy, recência 90 dias: delta Spearman -0.1710; delta captura top 20% -3.1411 p.p. É uma hipótese para nova validação, sem mudança do cenário principal.

Composição r8, k=20: diferença de erro absoluto ponderado versus proporção bruta = +0.001341; valor positivo indica piora. A suavização controla extremos de baixa amostra, mas não garante menor erro futuro; o valor de k requer nova avaliação.

Composição r9, k=20: diferença de erro absoluto ponderado versus proporção bruta = +0.002269; valor positivo indica piora. A suavização controla extremos de baixa amostra, mas não garante menor erro futuro; o valor de k requer nova avaliação.

O fallback uniforme pode atribuir concentração a filhos sem histórico próprio e diluir diferenças entre filhos. Os volumes divididos são proxies para comparação, não previsões aditivas: somar sinais nativos e sinais herdados pode exceder a massa do parent. Pais e filhos não devem ser somados como populações independentes. Na validação, somente eventos futuros reais são contados, uma vez por célula da avaliação. Categoria com índice nulo é indisponibilidade, não ausência de ocorrências. Recência pode reagir a atrasos de registro; penalização diária pode reduzir eventos reais concentrados. Aumentar composição de roubo pode piorar previsão do volume total. Todos os cenários, inclusive os piores, permanecem na tabela e no JSON.

## Artefatos e reprodutibilidade

Execução: `python data-pipeline/src/risk/run_v0.py`. Testes: `python -m unittest discover -s data-pipeline/tests -v`. Usa Python, h3, pyarrow existentes e SQLite da biblioteca padrão em memória; nenhuma dependência nova. SQL auxiliar em `data-pipeline/sql/risk/` reconcilia população, datas e contagens de validação.

Saídas internas em `data/processed/risk/v0/`: risk_assessments_v0.parquet, risk_scenarios_v0.parquet, risk_temporal_profiles_v0.parquet, validation_metrics.json e manifest.json. Ignoradas pelo Git. O relatório não publica identificadores de células ou ranking de locais. Os Parquets não contêm cópias de registros SSP individuais. O schema experimental é separado do contrato mobile existente: reasons são códigos internos em maiúsculas; não há integração com os níveis públicos do contrato.

Razões emitidas: ALL_TIMES_CONTEXT, LIMITED_LOCAL_SAMPLE, NO_SUPPORTED_SPATIAL_LEVEL, USED_PARENT_CELL, UNIFORM_PARENT_ALLOCATION e HIGH_HISTORICAL_CONCENTRATION. A última significa percentil histórico >= limite configurado; não é rótulo de segurança. Não é emitida NIGHTTIME_ROBBERY_PATTERN sem validação específica.

| Item | SHA-256 |
| --- | --- |
| config | 9efa1b1304aa7a8637e1023a3bf674cc518277691cf1ab5a42b377c5e247e52c |
| frozen_training_model | e8aad8986bad1b4332bfa7ca2b0adce11315f9dd364a87ca92f42dda2bf214a0 |
| cellphone_events_sp_capital.parquet | 7d3ccc31c42c155fe8d04d806f125be7731517b1e7621423d05ba209a5de59c6 |
| spatial/cellphone_spatial_events_r9.parquet | 4b45332e68df8eab68917cf630224ca368ac03d86faf03574e0a904e725d2846 |

| Saída | SHA-256 |
| --- | --- |
| risk_assessments_v0.parquet | d17fdd56391b43844bb07d32a10070a81fb126e9e0b3895108647a6c8ae12f2d |
| risk_scenarios_v0.parquet | 069caf16c32eb23f4a0a7faa6584593eee0aef4a3d99bf5960cf288e18824828 |
| risk_temporal_profiles_v0.parquet | cde4c265df74c75ad9f8947f8c6ce47dee30d828b5d65779d5b8fddf2869c341 |
| validation_metrics.json | 12c16a65520ab57f7622af8153ffc92a395c2cb09d8b7875be8a9fc8d2c3ed26 |

O manifest guarda configuração integral, hashes de código/SQL, entradas, IDs de treino (somente hash), modelo congelado e versões. Nenhum relógio de execução participa do índice. Fontes são somente leitura e verificadas por hash antes/depois; testes cobrem determinismo, limites, empates, suavização, recência, hierarquia, indisponibilidade e separação temporal.

## Limitações e recomendações para v1

O resultado é uma avaliação retrospectiva descritiva, sem denominador de população, fluxo de pessoas ou exposição. Subnotificação, registro tardio, qualidade de coordenadas, envelope municipal aproximado e geocodificação concentrada podem dominar os sinais. Não há intervalo de incerteza validado nem garantia de estabilidade em outra janela.

Manter o volume histórico como referência e o v0 como artefato experimental. Não há ganho automático por transformá-lo em percentil. Examinar os cenários de recência e composição com validação rolling-origin dentro de períodos de desenvolvimento e depois uma janela realmente nova, sem selecionar e confirmar no mesmo holdout. Medir diferenças com reamostragem por blocos espaciais/temporais antes de afirmar superioridade.

Na v1, reconstruir disponibilidade por snapshots/versionamento de BO, investigar geocodificação e concentrações diárias, comparar fallback uniforme com alternativas estimadas somente no treino, validar perfis temporais de EXACT e PERIOD_ONLY separadamente e definir suporte por categoria/janela. Preservar índices nulos, evidências de confidence e o nível espacial utilizado. Não publicar classificação de segurança nem integrar o índice ao produto antes de revisão humana.
