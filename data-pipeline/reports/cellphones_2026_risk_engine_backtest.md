# Rolling-Origin Backtesting — Champion/Challenger de celulares SSP-SP

Sprint 1.7, versão `risk-backtest-1.7.0`. Cinco origens expansivas, sem novas features de produto, modificadores horários, API, mobile ou serviços externos. Os índices representam posição relativa de concentração histórica; não probabilidade de vitimização.

## Resultado para revisão humana

| Escopo | Champion atual | Challenger em revisão | Recomendação | Passa critérios |
| --- | --- | --- | --- | --- |
| overall | r8_parent/volume_rank | r8_parent/recency_90 | KEEP_CHAMPION | False |
| theft | r8_parent/volume_rank | r8_parent/recency_90 | RECOMMEND_CHALLENGER_FOR_REVIEW | True |
| robbery | r8_parent/volume_rank | r8_parent/volume_recency_w0.5 | RECOMMEND_CHALLENGER_FOR_REVIEW | True |

KEEP_CHAMPION mantém a contagem histórica r8. RECOMMEND_CHALLENGER_FOR_REVIEW indica que o challenger passou os critérios declarados, sem promoção automática. Quando nenhum passa, o campo challenger identifica somente a hipótese exploratória melhor posicionada pelos critérios de desempate; não significa recomendação de adoção.

| Escopo | Critérios não atendidos / resultado |
| --- | --- |
| overall | SMALL_MEDIAN_CAPTURE_GAIN |
| theft | CONSISTENCY_GUARDRAILS_PASSED |
| robbery | CONSISTENCY_GUARDRAILS_PASSED |

overall, recency_90: Spearman vence/perde 5/0 janelas; captura top 20 vence/perde 5/0. Delta mediano: +0.0131 em Spearman e +0.0387 p.p. de captura. Piores deltas: +0.0010 e +0.0032 p.p., respectivamente. Não atende a todos os critérios: manter o Champion.

theft, recency_90: Spearman vence/perde 5/0 janelas; captura top 20 vence/perde 4/0. Delta mediano: +0.0138 em Spearman e +0.1183 p.p. de captura. Piores deltas: +0.0077 e +0.0000 p.p., respectivamente. Passa para revisão; o Champion oficial não é alterado automaticamente.

robbery, volume_recency_w0.5: Spearman vence/perde 5/0 janelas; captura top 20 vence/perde 4/1. Delta mediano: +0.0123 em Spearman e +0.2480 p.p. de captura. Piores deltas: +0.0038 e -0.0501 p.p., respectivamente. Passa para revisão; o Champion oficial não é alterado automaticamente.

### Detalhe r9, separado do Champion r8

| Escopo | Challenger de detalhe | Recomendação de detalhe |
| --- | --- | --- |
| overall | r9_native/recency_30 | RESEARCH_SUPPORTED_DETAIL_ONLY |
| theft | r9_native/recency_30 | RESEARCH_SUPPORTED_DETAIL_ONLY |
| robbery | indefinido | NO_CONSISTENT_DETAIL_GAIN |

A comparação r9 é contra volume_rank nativo r9 nas mesmas células. Correlações e captura de r8/r9 têm unidades espaciais e coberturas diferentes; não servem como competição direta para substituir o Champion r8. RESEARCH_SUPPORTED_DETAIL_ONLY é uma hipótese de detalhe com suporte próprio. r9_hierarchy uniforme não é ajustado, avaliado ou selecionado nesta sprint.

## Protocolo fixado antes dos resultados

Champion oficial: r8_parent/volume_rank, ordinalmente equivalente à contagem histórica. Challengers r8: recency_30, recency_90 e misturas de volume com recência de 90 dias, pesos [0.25, 0.5, 0.75]. Challengers r9 nativo: recency_30 e recency_90; contagem nativa é referência local. Não são ajustados pesos na validação.

Treino começa em 2026-01-01. Cada origem refaz suporte, universo, ranks, quantis, massas de recência, prior de composição global, perfis temporais e confidence. Não se carregam estimadores, universo ou vocabulário aprendidos numa origem posterior.

| Mês futuro | Fim treino | Treino disponível | Validação | Excluídos: registro tardio | Registro ausente | Registro inconsistente | Prior de roubo | Rótulos registrados após mês futuro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | 2026-03-31 | 29164 | 11379 | 831 | 0 | 1 | 0.3730 | 760 |
| 2026-05 | 2026-04-30 | 40476 | 12663 | 898 | 0 | 1 | 0.3702 | 832 |
| 2026-06 | 2026-05-31 | 53063 | 11428 | 974 | 0 | 1 | 0.3669 | 628 |
| 2026-07 | 2026-06-30 | 64724 | 11387 | 741 | 0 | 1 | 0.3634 | 775 |
| 2026-08 | 2026-07-31 | 75984 | 10641 | 868 | 0 | 1 | 0.3614 | 0 |

Treino exige data de ocorrência dentro da janela e todas as datas de registro preenchidas, com maior report_datetime até 23:59:59… do corte (comparação inclusiva por data local da fonte). Se a maior data de registro antecede a ocorrência, o evento também é excluído. Um registro tardio pode entrar em uma origem posterior quando se torna disponível, mas nunca retroage. A função de ajuste rejeita ocorrências ou registros posteriores ao corte e IDs repetidos.

Os rótulos do mês seguinte usam ocorrências desse mês observadas no snapshot atual, inclusive registros posteriores ao fim do mês; isso afeta a maturidade dos rótulos, não os sinais de treino. A tabela identifica esses casos. Agosto pode ter menor maturidade, pois a fonte termina nesse mês. Não são usados rótulos futuros para decidir suporte ou construir o universo.

## Geografia, categoria e confidence

A elegibilidade e a geografia são revalidadas contra os canônicos, mantendo o envelope e as exclusões da Sprint 1.4. Toda célula r8 é parent lógico de r9; não há r8_direct. Em cada origem e alvo, o universo r8 são os parents ocupados no treino daquele alvo; o r9 contém todos os filhos desses parents. Células futuras fora desse universo permanecem na contagem de eventos sem cobertura.

| n mínimo | Dias ativos mínimos | Meses ativos mínimos | Máximo em 1 dia | Máximo em 3 dias |
| --- | --- | --- | --- | --- |
| 20 | 5 | 2 | 0.2500 | 0.5000 |

Para total, phone_theft e phone_robbery, o ajuste usa somente os eventos do próprio alvo. Suporte, recência, ranks, perfis e confidence da categoria são recalculados; não se herda confidence do total. MEDIUM indica que a célula atende ao predicado de suporte; LOW indica que não atende. Não se emite HIGH. Os Parquets preservam n, dias/meses ativos, concentração diária e cobertura EXACT/PERIOD_ONLY/UNKNOWN. Confidence não depende do valor do índice.

Fórmulas mantidas: rank = 100×(midrank−0,5)/M; R_h = soma de 2^(−idade/h), com idade desde a ocorrência até o corte; blend = (1−w)×rank(n)+w×rank(R_90). Quantis interpolados são recalculados e guardados para auditoria; não entram no índice principal. O prior global de composição também é refeito e auditado, sem ponderar o score. Nenhuma alocação uniforme de parent é usada.

## Critérios de consistência e seleção

Exigem-se as 5 janelas válidas, ganho positivo de Spearman em pelo menos 4 janelas e ganho de captura top 20 em pelo menos 4 janelas. Ganhos medianos mínimos: 0.005 em Spearman e 0.1 ponto percentual na captura top 20. Veto se alguma janela perder mais de 0.02 em Spearman ou mais de 1.0 p.p. em qualquer captura top 10/20/30.

Esses limites são regras conservadoras de revisão, fixadas na configuração antes da execução; não são níveis de significância estatística. Candidatos aprovados são ordenados por vitórias simultâneas nas duas métricas primárias, melhor pior delta de Spearman, mediana do delta de Spearman e mediana do delta top 20; persistindo empate, usa-se a ordem declarada na configuração. A média nunca escolhe sozinha o vencedor. Sem aprovação, o Champion permanece.

Spearman usa ranks médios e retorna indefinido para vetores constantes ou poucas células. Todas as células suportadas são avaliadas, inclusive as sem eventos futuros. Captura top 10/20/30 usa fração das células suportadas e alocação fracionária de empates, sem desempate por resultado futuro ou ID H3. O denominador é todo o volume futuro do alvo, incluindo células sem suporte e fora do universo. unsupported_future_events inclui ambos; sua parcela fora do universo está separada no JSON.

Cada candidato compartilha exatamente o suporte e a cobertura de sua referência nativa naquela origem/alvo. A comparação de melhorias é pareada. Desvio-padrão entre janelas é populacional e apenas descritivo; treinos sobrepostos tornam as cinco avaliações dependentes.

## Resultados por janela e candidato

### total

| Mês futuro | Nível | Candidato | Spearman | % top 10 | % top 20 | % top 30 | % cobertura | Células suportadas | Eventos sem suporte |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | r8_parent | volume_rank | 0.7865 | 26.1904 | 38.1826 | 45.0567 | 69.3558 | 346 | 3487 |
| 2026-04 | r8_parent | recency_30 | 0.7844 | 25.9531 | 38.1123 | 45.8511 | 69.3558 | 346 | 3487 |
| 2026-04 | r8_parent | recency_90 | 0.7875 | 25.9777 | 38.2213 | 45.2430 | 69.3558 | 346 | 3487 |
| 2026-04 | r8_parent | volume_recency_w0.25 | 0.7870 | 26.1904 | 38.1826 | 45.0672 | 69.3558 | 346 | 3487 |
| 2026-04 | r8_parent | volume_recency_w0.5 | 0.7874 | 26.0568 | 38.2441 | 45.2571 | 69.3558 | 346 | 3487 |
| 2026-04 | r8_parent | volume_recency_w0.75 | 0.7873 | 25.9777 | 38.2494 | 45.2430 | 69.3558 | 346 | 3487 |
| 2026-04 | r9_native | volume_rank | 0.6107 | 6.8679 | 11.0168 | 15.2049 | 29.4138 | 209 | 8032 |
| 2026-04 | r9_native | recency_30 | 0.6375 | 7.0226 | 12.1856 | 15.3028 | 29.4138 | 209 | 8032 |
| 2026-04 | r9_native | recency_90 | 0.6232 | 7.0226 | 11.0396 | 15.1850 | 29.4138 | 209 | 8032 |
| 2026-05 | r8_parent | volume_rank | 0.7444 | 33.2496 | 46.1771 | 53.0996 | 78.3306 | 494 | 2744 |
| 2026-05 | r8_parent | recency_30 | 0.7802 | 33.9382 | 46.1944 | 53.0111 | 78.3306 | 494 | 2744 |
| 2026-05 | r8_parent | recency_90 | 0.7674 | 33.2891 | 46.1802 | 53.3491 | 78.3306 | 494 | 2744 |
| 2026-05 | r8_parent | volume_recency_w0.25 | 0.7511 | 33.2544 | 46.1976 | 53.1343 | 78.3306 | 494 | 2744 |
| 2026-05 | r8_parent | volume_recency_w0.5 | 0.7574 | 33.2354 | 46.2276 | 53.1896 | 78.3306 | 494 | 2744 |
| 2026-05 | r8_parent | volume_recency_w0.75 | 0.7632 | 33.2891 | 46.1802 | 53.3602 | 78.3306 | 494 | 2744 |
| 2026-05 | r9_native | volume_rank | 0.6088 | 11.7018 | 18.0084 | 22.2475 | 39.7378 | 342 | 7631 |
| 2026-05 | r9_native | recency_30 | 0.7206 | 12.6416 | 18.7144 | 23.3041 | 39.7378 | 342 | 7631 |
| 2026-05 | r9_native | recency_90 | 0.6632 | 12.0114 | 18.2690 | 22.4828 | 39.7378 | 342 | 7631 |
| 2026-06 | r8_parent | volume_rank | 0.7609 | 41.1271 | 53.0067 | 60.3370 | 85.5880 | 659 | 1647 |
| 2026-06 | r8_parent | recency_30 | 0.7745 | 41.5978 | 53.5369 | 60.8785 | 85.5880 | 659 | 1647 |
| 2026-06 | r8_parent | recency_90 | 0.7740 | 41.3108 | 53.0242 | 60.5364 | 85.5880 | 659 | 1647 |
| 2026-06 | r8_parent | volume_recency_w0.25 | 0.7652 | 41.5296 | 53.0102 | 60.3518 | 85.5880 | 659 | 1647 |
| 2026-06 | r8_parent | volume_recency_w0.5 | 0.7688 | 41.5296 | 53.0364 | 60.4760 | 85.5880 | 659 | 1647 |
| 2026-06 | r8_parent | volume_recency_w0.75 | 0.7722 | 41.5331 | 53.0242 | 60.4918 | 85.5880 | 659 | 1647 |
| 2026-06 | r9_native | volume_rank | 0.6571 | 15.7140 | 24.2902 | 29.7228 | 48.3287 | 476 | 5905 |
| 2026-06 | r9_native | recency_30 | 0.7616 | 16.8638 | 25.6668 | 30.8593 | 48.3287 | 476 | 5905 |
| 2026-06 | r9_native | recency_90 | 0.7169 | 16.6258 | 24.9842 | 30.3325 | 48.3287 | 476 | 5905 |
| 2026-07 | r8_parent | volume_rank | 0.7663 | 41.6791 | 55.0224 | 63.0366 | 88.7591 | 759 | 1280 |
| 2026-07 | r8_parent | recency_30 | 0.7729 | 41.5570 | 55.3737 | 63.2098 | 88.7591 | 759 | 1280 |
| 2026-07 | r8_parent | recency_90 | 0.7795 | 41.8407 | 55.2718 | 63.3336 | 88.7591 | 759 | 1280 |
| 2026-07 | r8_parent | volume_recency_w0.25 | 0.7714 | 41.6844 | 55.1225 | 63.1492 | 88.7591 | 759 | 1280 |
| 2026-07 | r8_parent | volume_recency_w0.5 | 0.7750 | 41.8108 | 55.2015 | 63.1712 | 88.7591 | 759 | 1280 |
| 2026-07 | r8_parent | volume_recency_w0.75 | 0.7777 | 41.8249 | 55.2174 | 63.3336 | 88.7591 | 759 | 1280 |
| 2026-07 | r9_native | volume_rank | 0.6921 | 16.8877 | 24.7616 | 30.2766 | 50.2854 | 584 | 5661 |
| 2026-07 | r9_native | recency_30 | 0.7521 | 17.4093 | 25.2165 | 30.7368 | 50.2854 | 584 | 5661 |
| 2026-07 | r9_native | recency_90 | 0.7334 | 17.4023 | 25.1146 | 30.6490 | 50.2854 | 584 | 5661 |
| 2026-08 | r8_parent | volume_rank | 0.7594 | 44.7975 | 57.8367 | 66.2039 | 91.7677 | 841 | 876 |
| 2026-08 | r8_parent | recency_30 | 0.7472 | 44.2703 | 58.1186 | 66.4364 | 91.7677 | 841 | 876 |
| 2026-08 | r8_parent | recency_90 | 0.7650 | 44.8398 | 58.0378 | 66.5313 | 91.7677 | 841 | 876 |
| 2026-08 | r8_parent | volume_recency_w0.25 | 0.7623 | 44.8811 | 57.9964 | 66.2334 | 91.7677 | 841 | 876 |
| 2026-08 | r8_parent | volume_recency_w0.5 | 0.7644 | 44.8821 | 58.0265 | 66.4214 | 91.7677 | 841 | 876 |
| 2026-08 | r8_parent | volume_recency_w0.75 | 0.7654 | 44.8548 | 58.1938 | 66.5313 | 91.7677 | 841 | 876 |
| 2026-08 | r9_native | volume_rank | 0.6684 | 19.5705 | 27.9141 | 33.5147 | 54.0269 | 703 | 4892 |
| 2026-08 | r9_native | recency_30 | 0.7031 | 20.1833 | 28.2323 | 33.8634 | 54.0269 | 703 | 4892 |
| 2026-08 | r9_native | recency_90 | 0.6986 | 19.9051 | 28.2774 | 34.0532 | 54.0269 | 703 | 4892 |

### phone_theft

| Mês futuro | Nível | Candidato | Spearman | % top 10 | % top 20 | % top 30 | % cobertura | Células suportadas | Eventos sem suporte |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | r8_parent | volume_rank | 0.8126 | 17.5141 | 31.8865 | 38.8590 | 65.0682 | 170 | 2535 |
| 2026-04 | r8_parent | recency_30 | 0.8232 | 20.0496 | 31.9829 | 39.1071 | 65.0682 | 170 | 2535 |
| 2026-04 | r8_parent | recency_90 | 0.8204 | 19.2504 | 31.8865 | 39.1071 | 65.0682 | 170 | 2535 |
| 2026-04 | r8_parent | volume_recency_w0.25 | 0.8147 | 17.5141 | 31.8865 | 38.8590 | 65.0682 | 170 | 2535 |
| 2026-04 | r8_parent | volume_recency_w0.5 | 0.8164 | 19.2504 | 31.8865 | 38.8590 | 65.0682 | 170 | 2535 |
| 2026-04 | r8_parent | volume_recency_w0.75 | 0.8196 | 19.2504 | 31.8865 | 39.1071 | 65.0682 | 170 | 2535 |
| 2026-04 | r9_native | volume_rank | 0.4903 | 6.5978 | 10.1410 | 12.8290 | 28.9789 | 139 | 5154 |
| 2026-04 | r9_native | recency_30 | 0.5776 | 6.6212 | 10.4975 | 14.9883 | 28.9789 | 139 | 5154 |
| 2026-04 | r9_native | recency_90 | 0.5270 | 6.6970 | 10.1943 | 13.0619 | 28.9789 | 139 | 5154 |
| 2026-05 | r8_parent | volume_rank | 0.8224 | 26.2443 | 39.4642 | 47.1009 | 71.4391 | 233 | 2324 |
| 2026-05 | r8_parent | recency_30 | 0.8549 | 28.1123 | 39.8968 | 47.7756 | 71.4391 | 233 | 2324 |
| 2026-05 | r8_parent | recency_90 | 0.8394 | 27.0923 | 39.6485 | 47.3504 | 71.4391 | 233 | 2324 |
| 2026-05 | r8_parent | volume_recency_w0.25 | 0.8267 | 26.5460 | 39.4642 | 47.1009 | 71.4391 | 233 | 2324 |
| 2026-05 | r8_parent | volume_recency_w0.5 | 0.8318 | 26.5884 | 39.5232 | 46.9534 | 71.4391 | 233 | 2324 |
| 2026-05 | r8_parent | volume_recency_w0.75 | 0.8361 | 27.0591 | 39.6485 | 47.3664 | 71.4391 | 233 | 2324 |
| 2026-05 | r9_native | volume_rank | 0.5902 | 11.7181 | 18.0533 | 23.0122 | 41.7107 | 235 | 4743 |
| 2026-05 | r9_native | recency_30 | 0.7230 | 13.1314 | 19.2208 | 23.7926 | 41.7107 | 235 | 4743 |
| 2026-05 | r9_native | recency_90 | 0.6555 | 12.4370 | 18.9382 | 23.0613 | 41.7107 | 235 | 4743 |
| 2026-06 | r8_parent | volume_rank | 0.8353 | 35.3407 | 47.9173 | 56.2033 | 77.9146 | 307 | 1650 |
| 2026-06 | r8_parent | recency_30 | 0.8589 | 35.9510 | 48.4219 | 56.1237 | 77.9146 | 307 | 1650 |
| 2026-06 | r8_parent | recency_90 | 0.8527 | 36.0514 | 47.9427 | 56.3004 | 77.9146 | 307 | 1650 |
| 2026-06 | r8_parent | volume_recency_w0.25 | 0.8406 | 35.3407 | 48.0284 | 56.1852 | 77.9146 | 307 | 1650 |
| 2026-06 | r8_parent | volume_recency_w0.5 | 0.8460 | 35.5187 | 47.9427 | 56.1852 | 77.9146 | 307 | 1650 |
| 2026-06 | r8_parent | volume_recency_w0.75 | 0.8499 | 36.0514 | 47.9427 | 56.1919 | 77.9146 | 307 | 1650 |
| 2026-06 | r9_native | volume_rank | 0.6368 | 16.3539 | 25.4531 | 31.5058 | 52.2152 | 344 | 3570 |
| 2026-06 | r9_native | recency_30 | 0.7797 | 17.2989 | 27.0834 | 33.0183 | 52.2152 | 344 | 3570 |
| 2026-06 | r9_native | recency_90 | 0.7174 | 17.1302 | 26.2963 | 32.1028 | 52.2152 | 344 | 3570 |
| 2026-07 | r8_parent | volume_rank | 0.8453 | 34.4337 | 47.9989 | 56.5426 | 79.8409 | 358 | 1495 |
| 2026-07 | r8_parent | recency_30 | 0.8573 | 34.9218 | 48.1311 | 56.6289 | 79.8409 | 358 | 1495 |
| 2026-07 | r8_parent | recency_90 | 0.8590 | 34.5631 | 48.1769 | 57.0307 | 79.8409 | 358 | 1495 |
| 2026-07 | r8_parent | volume_recency_w0.25 | 0.8492 | 34.3150 | 47.9908 | 56.6100 | 79.8409 | 358 | 1495 |
| 2026-07 | r8_parent | volume_recency_w0.5 | 0.8538 | 34.3581 | 48.0356 | 56.8770 | 79.8409 | 358 | 1495 |
| 2026-07 | r8_parent | volume_recency_w0.75 | 0.8569 | 34.5847 | 48.2093 | 56.9107 | 79.8409 | 358 | 1495 |
| 2026-07 | r9_native | volume_rank | 0.6564 | 17.1386 | 25.3506 | 31.4860 | 53.7487 | 420 | 3430 |
| 2026-07 | r9_native | recency_30 | 0.7348 | 18.2983 | 26.4293 | 31.8905 | 53.7487 | 420 | 3430 |
| 2026-07 | r9_native | recency_90 | 0.7102 | 17.9072 | 25.8495 | 31.9175 | 53.7487 | 420 | 3430 |
| 2026-08 | r8_parent | volume_rank | 0.8027 | 39.6986 | 54.0381 | 62.9406 | 85.0736 | 429 | 1035 |
| 2026-08 | r8_parent | recency_30 | 0.8093 | 39.8875 | 53.9746 | 62.7228 | 85.0736 | 429 | 1035 |
| 2026-08 | r8_parent | recency_90 | 0.8143 | 39.9885 | 54.1563 | 63.2420 | 85.0736 | 429 | 1035 |
| 2026-08 | r8_parent | volume_recency_w0.25 | 0.8071 | 39.7606 | 54.1160 | 62.9925 | 85.0736 | 429 | 1035 |
| 2026-08 | r8_parent | volume_recency_w0.5 | 0.8108 | 39.9913 | 54.1419 | 63.0401 | 85.0736 | 429 | 1035 |
| 2026-08 | r8_parent | volume_recency_w0.75 | 0.8130 | 39.9885 | 54.1448 | 63.2564 | 85.0736 | 429 | 1035 |
| 2026-08 | r9_native | volume_rank | 0.6366 | 20.1190 | 28.8520 | 35.1523 | 57.8454 | 483 | 2923 |
| 2026-08 | r9_native | recency_30 | 0.6820 | 21.3268 | 29.2530 | 35.4370 | 57.8454 | 483 | 2923 |
| 2026-08 | r9_native | recency_90 | 0.6748 | 21.1335 | 29.3597 | 35.7124 | 57.8454 | 483 | 2923 |

### phone_robbery

| Mês futuro | Nível | Candidato | Spearman | % top 10 | % top 20 | % top 30 | % cobertura | Células suportadas | Eventos sem suporte |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | r8_parent | volume_rank | 0.6363 | 7.7923 | 12.4988 | 16.2906 | 31.9262 | 107 | 2806 |
| 2026-04 | r8_parent | recency_30 | 0.6610 | 7.5036 | 12.4794 | 16.1887 | 31.9262 | 107 | 2806 |
| 2026-04 | r8_parent | recency_90 | 0.6555 | 7.8433 | 12.8967 | 16.3100 | 31.9262 | 107 | 2806 |
| 2026-04 | r8_parent | volume_recency_w0.25 | 0.6444 | 7.7923 | 12.6055 | 16.2906 | 31.9262 | 107 | 2806 |
| 2026-04 | r8_parent | volume_recency_w0.5 | 0.6486 | 7.8433 | 12.9694 | 16.2906 | 31.9262 | 107 | 2806 |
| 2026-04 | r8_parent | volume_recency_w0.75 | 0.6538 | 7.8433 | 12.8093 | 16.3064 | 31.9262 | 107 | 2806 |
| 2026-04 | r9_native | volume_rank | 0.3222 | 0.3590 | 0.6696 | 1.3877 | 3.3479 | 16 | 3984 |
| 2026-04 | r9_native | recency_30 | 0.2329 | 0.8200 | 1.1160 | 1.4847 | 3.3479 | 16 | 3984 |
| 2026-04 | r9_native | recency_90 | 0.2712 | 0.3590 | 0.7472 | 1.4847 | 3.3479 | 16 | 3984 |
| 2026-05 | r8_parent | volume_rank | 0.6697 | 11.7366 | 16.7580 | 21.4627 | 41.6262 | 178 | 2642 |
| 2026-05 | r8_parent | recency_30 | 0.6568 | 11.5908 | 16.6460 | 21.4538 | 41.6262 | 178 | 2642 |
| 2026-05 | r8_parent | recency_90 | 0.6708 | 11.5068 | 16.6726 | 21.5422 | 41.6262 | 178 | 2642 |
| 2026-05 | r8_parent | volume_recency_w0.25 | 0.6726 | 11.7366 | 16.7079 | 21.4361 | 41.6262 | 178 | 2642 |
| 2026-05 | r8_parent | volume_recency_w0.5 | 0.6735 | 11.7366 | 16.7079 | 21.4980 | 41.6262 | 178 | 2642 |
| 2026-05 | r8_parent | volume_recency_w0.75 | 0.6729 | 11.5068 | 16.7079 | 21.4538 | 41.6262 | 178 | 2642 |
| 2026-05 | r9_native | volume_rank | 0.4200 | 1.5687 | 2.5541 | 3.4202 | 7.2028 | 42 | 4200 |
| 2026-05 | r9_native | recency_30 | 0.4737 | 1.2859 | 2.2757 | 3.4247 | 7.2028 | 42 | 4200 |
| 2026-05 | r9_native | recency_90 | 0.5196 | 1.5687 | 2.5630 | 3.3805 | 7.2028 | 42 | 4200 |
| 2026-06 | r8_parent | volume_rank | 0.6969 | 15.7645 | 23.0806 | 29.2368 | 49.8610 | 259 | 1984 |
| 2026-06 | r8_parent | recency_30 | 0.7130 | 15.7771 | 23.3460 | 29.1003 | 49.8610 | 259 | 1984 |
| 2026-06 | r8_parent | recency_90 | 0.7177 | 16.1056 | 23.5431 | 29.2595 | 49.8610 | 259 | 1984 |
| 2026-06 | r8_parent | volume_recency_w0.25 | 0.7041 | 15.8327 | 23.2095 | 29.2368 | 49.8610 | 259 | 1984 |
| 2026-06 | r8_parent | volume_recency_w0.5 | 0.7116 | 15.8327 | 23.4723 | 29.2368 | 49.8610 | 259 | 1984 |
| 2026-06 | r8_parent | volume_recency_w0.75 | 0.7159 | 16.0829 | 23.4572 | 29.2368 | 49.8610 | 259 | 1984 |
| 2026-06 | r9_native | volume_rank | 0.3708 | 2.8153 | 4.1496 | 5.3151 | 11.0943 | 68 | 3518 |
| 2026-06 | r9_native | recency_30 | 0.4421 | 3.1185 | 3.8615 | 4.9684 | 11.0943 | 68 | 3518 |
| 2026-06 | r9_native | recency_90 | 0.4086 | 3.0781 | 4.0687 | 5.2413 | 11.0943 | 68 | 3518 |
| 2026-07 | r8_parent | volume_rank | 0.6310 | 17.1560 | 26.2742 | 33.4626 | 60.0856 | 342 | 1585 |
| 2026-07 | r8_parent | recency_30 | 0.6337 | 17.6681 | 26.7237 | 33.3115 | 60.0856 | 342 | 1585 |
| 2026-07 | r8_parent | recency_90 | 0.6524 | 17.1191 | 26.7137 | 33.7295 | 60.0856 | 342 | 1585 |
| 2026-07 | r8_parent | volume_recency_w0.25 | 0.6392 | 16.9882 | 26.5223 | 33.7295 | 60.0856 | 342 | 1585 |
| 2026-07 | r8_parent | volume_recency_w0.5 | 0.6454 | 16.9731 | 26.5223 | 33.7598 | 60.0856 | 342 | 1585 |
| 2026-07 | r8_parent | volume_recency_w0.75 | 0.6508 | 17.1242 | 26.7993 | 33.6691 | 60.0856 | 342 | 1585 |
| 2026-07 | r9_native | volume_rank | 0.5319 | 3.0723 | 4.6890 | 6.2626 | 12.5409 | 98 | 3473 |
| 2026-07 | r9_native | recency_30 | 0.5741 | 3.1126 | 4.7645 | 6.5273 | 12.5409 | 98 | 3473 |
| 2026-07 | r9_native | recency_90 | 0.5712 | 3.0924 | 4.7696 | 6.3410 | 12.5409 | 98 | 3473 |
| 2026-08 | r8_parent | volume_rank | 0.6379 | 19.6331 | 28.5946 | 36.8020 | 65.9833 | 428 | 1261 |
| 2026-08 | r8_parent | recency_30 | 0.6288 | 19.0289 | 28.7780 | 35.9050 | 65.9833 | 428 | 1261 |
| 2026-08 | r8_parent | recency_90 | 0.6508 | 19.1637 | 28.7456 | 36.5579 | 65.9833 | 428 | 1261 |
| 2026-08 | r8_parent | volume_recency_w0.25 | 0.6439 | 19.5954 | 28.7402 | 36.7683 | 65.9833 | 428 | 1261 |
| 2026-08 | r8_parent | volume_recency_w0.5 | 0.6490 | 19.3849 | 28.7079 | 36.6118 | 65.9833 | 428 | 1261 |
| 2026-08 | r8_parent | volume_recency_w0.75 | 0.6516 | 19.4173 | 28.7942 | 36.5255 | 65.9833 | 428 | 1261 |
| 2026-08 | r9_native | volume_rank | 0.4159 | 3.1562 | 5.7998 | 7.3986 | 15.4303 | 136 | 3135 |
| 2026-08 | r9_native | recency_30 | 0.5700 | 3.8036 | 6.1289 | 7.3483 | 15.4303 | 136 | 3135 |
| 2026-08 | r9_native | recency_90 | 0.5171 | 3.5608 | 5.8322 | 7.5155 | 15.4303 | 136 | 3135 |

## Estabilidade entre as cinco janelas

Vitórias/perdas são contadas por métrica com tolerância numérica de 1e−12; misturas de sinais positivos/negativos não são ocultadas. Estatísticas absolutas e deltas pareados são mostrados separadamente. O JSON contém a mesma análise completa para top 10, top 30, cobertura, células e eventos sem suporte.

### Spearman: valores absolutos

| Alvo | Nível | Candidato | Pior | Média | Mediana | Melhor | Desvio-padrão |
| --- | --- | --- | --- | --- | --- | --- | --- |
| phone_robbery | r8_parent | recency_30 | 0.6288 | 0.6587 | 0.6568 | 0.7130 | 0.0299 |
| phone_robbery | r8_parent | recency_90 | 0.6508 | 0.6694 | 0.6555 | 0.7177 | 0.0251 |
| phone_robbery | r8_parent | volume_rank | 0.6310 | 0.6544 | 0.6379 | 0.6969 | 0.0252 |
| phone_robbery | r8_parent | volume_recency_w0.25 | 0.6392 | 0.6608 | 0.6444 | 0.7041 | 0.0247 |
| phone_robbery | r8_parent | volume_recency_w0.5 | 0.6454 | 0.6656 | 0.6490 | 0.7116 | 0.0251 |
| phone_robbery | r8_parent | volume_recency_w0.75 | 0.6508 | 0.6690 | 0.6538 | 0.7159 | 0.0248 |
| phone_theft | r8_parent | recency_30 | 0.8093 | 0.8407 | 0.8549 | 0.8589 | 0.0205 |
| phone_theft | r8_parent | recency_90 | 0.8143 | 0.8372 | 0.8394 | 0.8590 | 0.0175 |
| phone_theft | r8_parent | volume_rank | 0.8027 | 0.8237 | 0.8224 | 0.8453 | 0.0153 |
| phone_theft | r8_parent | volume_recency_w0.25 | 0.8071 | 0.8277 | 0.8267 | 0.8492 | 0.0156 |
| phone_theft | r8_parent | volume_recency_w0.5 | 0.8108 | 0.8318 | 0.8318 | 0.8538 | 0.0165 |
| phone_theft | r8_parent | volume_recency_w0.75 | 0.8130 | 0.8351 | 0.8361 | 0.8569 | 0.0169 |
| total | r8_parent | recency_30 | 0.7472 | 0.7718 | 0.7745 | 0.7844 | 0.0130 |
| total | r8_parent | recency_90 | 0.7650 | 0.7747 | 0.7740 | 0.7875 | 0.0082 |
| total | r8_parent | volume_rank | 0.7444 | 0.7635 | 0.7609 | 0.7865 | 0.0136 |
| total | r8_parent | volume_recency_w0.25 | 0.7511 | 0.7674 | 0.7652 | 0.7870 | 0.0118 |
| total | r8_parent | volume_recency_w0.5 | 0.7574 | 0.7706 | 0.7688 | 0.7874 | 0.0102 |
| total | r8_parent | volume_recency_w0.75 | 0.7632 | 0.7732 | 0.7722 | 0.7873 | 0.0087 |
| phone_robbery | r9_native | recency_30 | 0.2329 | 0.4585 | 0.4737 | 0.5741 | 0.1243 |
| phone_robbery | r9_native | recency_90 | 0.2712 | 0.4575 | 0.5171 | 0.5712 | 0.1072 |
| phone_robbery | r9_native | volume_rank | 0.3222 | 0.4122 | 0.4159 | 0.5319 | 0.0696 |
| phone_theft | r9_native | recency_30 | 0.5776 | 0.6994 | 0.7230 | 0.7797 | 0.0684 |
| phone_theft | r9_native | recency_90 | 0.5270 | 0.6570 | 0.6748 | 0.7174 | 0.0689 |
| phone_theft | r9_native | volume_rank | 0.4903 | 0.6021 | 0.6366 | 0.6564 | 0.0599 |
| total | r9_native | recency_30 | 0.6375 | 0.7150 | 0.7206 | 0.7616 | 0.0441 |
| total | r9_native | recency_90 | 0.6232 | 0.6871 | 0.6986 | 0.7334 | 0.0395 |
| total | r9_native | volume_rank | 0.6088 | 0.6474 | 0.6571 | 0.6921 | 0.0328 |

### Spearman: diferenças contra contagem nativa

| Alvo | Nível | Candidato | Vitórias | Perdas | Empates | Pior delta | Delta médio | Delta mediano | Desvio dos deltas | Vitórias nas 2 métricas | Passa critérios |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phone_robbery | r8_parent | recency_30 | 3 | 2 | 0 | -0.0130 | 0.0043 | 0.0027 | 0.0144 | 2 | False |
| phone_robbery | r8_parent | recency_90 | 5 | 0 | 0 | 0.0011 | 0.0151 | 0.0192 | 0.0076 | 4 | True |
| phone_robbery | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_robbery | r8_parent | volume_recency_w0.25 | 5 | 0 | 0 | 0.0029 | 0.0065 | 0.0072 | 0.0019 | 4 | True |
| phone_robbery | r8_parent | volume_recency_w0.5 | 5 | 0 | 0 | 0.0038 | 0.0113 | 0.0123 | 0.0040 | 4 | True |
| phone_robbery | r8_parent | volume_recency_w0.75 | 5 | 0 | 0 | 0.0032 | 0.0147 | 0.0175 | 0.0061 | 4 | True |
| phone_theft | r8_parent | recency_30 | 5 | 0 | 0 | 0.0066 | 0.0171 | 0.0120 | 0.0096 | 4 | True |
| phone_theft | r8_parent | recency_90 | 5 | 0 | 0 | 0.0077 | 0.0135 | 0.0138 | 0.0036 | 4 | True |
| phone_theft | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_theft | r8_parent | volume_recency_w0.25 | 5 | 0 | 0 | 0.0021 | 0.0040 | 0.0043 | 0.0011 | 2 | False |
| phone_theft | r8_parent | volume_recency_w0.5 | 5 | 0 | 0 | 0.0038 | 0.0081 | 0.0085 | 0.0024 | 4 | False |
| phone_theft | r8_parent | volume_recency_w0.75 | 5 | 0 | 0 | 0.0070 | 0.0114 | 0.0116 | 0.0027 | 4 | True |
| total | r8_parent | recency_30 | 3 | 2 | 0 | -0.0122 | 0.0084 | 0.0066 | 0.0162 | 3 | False |
| total | r8_parent | recency_90 | 5 | 0 | 0 | 0.0010 | 0.0112 | 0.0131 | 0.0075 | 5 | False |
| total | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| total | r8_parent | volume_recency_w0.25 | 5 | 0 | 0 | 0.0005 | 0.0039 | 0.0044 | 0.0021 | 4 | False |
| total | r8_parent | volume_recency_w0.5 | 5 | 0 | 0 | 0.0009 | 0.0071 | 0.0080 | 0.0040 | 5 | False |
| total | r8_parent | volume_recency_w0.75 | 5 | 0 | 0 | 0.0008 | 0.0097 | 0.0113 | 0.0060 | 5 | False |
| phone_robbery | r9_native | recency_30 | 4 | 1 | 0 | -0.0893 | 0.0464 | 0.0536 | 0.0784 | 2 | False |
| phone_robbery | r9_native | recency_90 | 4 | 1 | 0 | -0.0510 | 0.0454 | 0.0392 | 0.0556 | 3 | False |
| phone_robbery | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_theft | r9_native | recency_30 | 5 | 0 | 0 | 0.0454 | 0.0974 | 0.0873 | 0.0360 | 5 | True |
| phone_theft | r9_native | recency_90 | 5 | 0 | 0 | 0.0366 | 0.0549 | 0.0538 | 0.0167 | 5 | True |
| phone_theft | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| total | r9_native | recency_30 | 5 | 0 | 0 | 0.0268 | 0.0676 | 0.0600 | 0.0350 | 5 | True |
| total | r9_native | recency_90 | 5 | 0 | 0 | 0.0125 | 0.0397 | 0.0413 | 0.0170 | 5 | True |
| total | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |

### Captura top 20 (%): valores absolutos

| Alvo | Nível | Candidato | Pior | Média | Mediana | Melhor | Desvio-padrão |
| --- | --- | --- | --- | --- | --- | --- | --- |
| phone_robbery | r8_parent | recency_30 | 12.4794 | 21.5946 | 23.3460 | 28.7780 | 6.1409 |
| phone_robbery | r8_parent | recency_90 | 12.8967 | 21.7143 | 23.5431 | 28.7456 | 6.0158 |
| phone_robbery | r8_parent | volume_rank | 12.4988 | 21.4412 | 23.0806 | 28.5946 | 5.9852 |
| phone_robbery | r8_parent | volume_recency_w0.25 | 12.6055 | 21.5571 | 23.2095 | 28.7402 | 6.0436 |
| phone_robbery | r8_parent | volume_recency_w0.5 | 12.9694 | 21.6760 | 23.4723 | 28.7079 | 5.9438 |
| phone_robbery | r8_parent | volume_recency_w0.75 | 12.8093 | 21.7136 | 23.4572 | 28.7942 | 6.0561 |
| phone_theft | r8_parent | recency_30 | 31.9829 | 44.4815 | 48.1311 | 53.9746 | 7.6968 |
| phone_theft | r8_parent | recency_90 | 31.8865 | 44.3622 | 47.9427 | 54.1563 | 7.7609 |
| phone_theft | r8_parent | volume_rank | 31.8865 | 44.2610 | 47.9173 | 54.0381 | 7.7340 |
| phone_theft | r8_parent | volume_recency_w0.25 | 31.8865 | 44.2972 | 47.9908 | 54.1160 | 7.7635 |
| phone_theft | r8_parent | volume_recency_w0.5 | 31.8865 | 44.3060 | 47.9427 | 54.1419 | 7.7589 |
| phone_theft | r8_parent | volume_recency_w0.75 | 31.8865 | 44.3664 | 47.9427 | 54.1448 | 7.7612 |
| total | r8_parent | recency_30 | 38.1123 | 50.2672 | 53.5369 | 58.1186 | 7.2490 |
| total | r8_parent | recency_90 | 38.2213 | 50.1470 | 53.0242 | 58.0378 | 7.1381 |
| total | r8_parent | volume_rank | 38.1826 | 50.0451 | 53.0067 | 57.8367 | 7.0701 |
| total | r8_parent | volume_recency_w0.25 | 38.1826 | 50.1019 | 53.0102 | 57.9964 | 7.1176 |
| total | r8_parent | volume_recency_w0.5 | 38.2441 | 50.1472 | 53.0364 | 58.0265 | 7.1137 |
| total | r8_parent | volume_recency_w0.75 | 38.2494 | 50.1730 | 53.0242 | 58.1938 | 7.1557 |
| phone_robbery | r9_native | recency_30 | 1.1160 | 3.6293 | 3.8615 | 6.1289 | 1.7743 |
| phone_robbery | r9_native | recency_90 | 0.7472 | 3.5961 | 4.0687 | 5.8322 | 1.7767 |
| phone_robbery | r9_native | volume_rank | 0.6696 | 3.5724 | 4.1496 | 5.7998 | 1.7891 |
| phone_theft | r9_native | recency_30 | 10.4975 | 22.4968 | 26.4293 | 29.2530 | 6.8828 |
| phone_theft | r9_native | recency_90 | 10.1943 | 22.1276 | 25.8495 | 29.3597 | 6.8718 |
| phone_theft | r9_native | volume_rank | 10.1410 | 21.5700 | 25.3506 | 28.8520 | 6.7140 |
| total | r9_native | recency_30 | 12.1856 | 22.0031 | 25.2165 | 28.2323 | 5.8267 |
| total | r9_native | recency_90 | 11.0396 | 21.5370 | 24.9842 | 28.2774 | 6.1805 |
| total | r9_native | volume_rank | 11.0168 | 21.1982 | 24.2902 | 27.9141 | 6.0199 |

### Captura top 20 (%): diferenças contra contagem nativa

| Alvo | Nível | Candidato | Vitórias | Perdas | Empates | Pior delta | Delta médio | Delta mediano | Desvio dos deltas | Vitórias nas 2 métricas | Passa critérios |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phone_robbery | r8_parent | recency_30 | 3 | 2 | 0 | -0.1119 | 0.1534 | 0.1834 | 0.2007 | 2 | False |
| phone_robbery | r8_parent | recency_90 | 4 | 1 | 0 | -0.0854 | 0.2731 | 0.3979 | 0.2110 | 4 | True |
| phone_robbery | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_robbery | r8_parent | volume_recency_w0.25 | 4 | 1 | 0 | -0.0501 | 0.1159 | 0.1289 | 0.0961 | 4 | True |
| phone_robbery | r8_parent | volume_recency_w0.5 | 4 | 1 | 0 | -0.0501 | 0.2347 | 0.2480 | 0.1878 | 4 | True |
| phone_robbery | r8_parent | volume_recency_w0.75 | 4 | 1 | 0 | -0.0501 | 0.2723 | 0.3105 | 0.1926 | 4 | True |
| phone_theft | r8_parent | recency_30 | 4 | 1 | 0 | -0.0635 | 0.2205 | 0.1321 | 0.2143 | 4 | True |
| phone_theft | r8_parent | recency_90 | 4 | 0 | 1 | 0.0000 | 0.1012 | 0.1183 | 0.0763 | 4 | True |
| phone_theft | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_theft | r8_parent | volume_recency_w0.25 | 2 | 1 | 2 | -0.0081 | 0.0362 | 0.0000 | 0.0488 | 2 | False |
| phone_theft | r8_parent | volume_recency_w0.5 | 4 | 0 | 1 | 0.0000 | 0.0450 | 0.0367 | 0.0350 | 4 | False |
| phone_theft | r8_parent | volume_recency_w0.75 | 4 | 0 | 1 | 0.0000 | 0.1054 | 0.1067 | 0.0834 | 4 | True |
| total | r8_parent | recency_30 | 4 | 1 | 0 | -0.0703 | 0.2221 | 0.2819 | 0.2203 | 3 | False |
| total | r8_parent | recency_90 | 5 | 0 | 0 | 0.0032 | 0.1020 | 0.0387 | 0.1024 | 5 | False |
| total | r8_parent | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| total | r8_parent | volume_recency_w0.25 | 4 | 0 | 1 | 0.0000 | 0.0568 | 0.0205 | 0.0630 | 4 | False |
| total | r8_parent | volume_recency_w0.5 | 5 | 0 | 0 | 0.0298 | 0.1022 | 0.0615 | 0.0681 | 5 | False |
| total | r8_parent | volume_recency_w0.75 | 5 | 0 | 0 | 0.0032 | 0.1279 | 0.0668 | 0.1331 | 5 | False |
| phone_robbery | r9_native | recency_30 | 3 | 2 | 0 | -0.2881 | 0.0569 | 0.0755 | 0.3025 | 2 | False |
| phone_robbery | r9_native | recency_90 | 4 | 1 | 0 | -0.0809 | 0.0237 | 0.0324 | 0.0589 | 3 | False |
| phone_robbery | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| phone_theft | r9_native | recency_30 | 5 | 0 | 0 | 0.3564 | 0.9268 | 1.0787 | 0.4853 | 5 | True |
| phone_theft | r9_native | recency_90 | 5 | 0 | 0 | 0.0533 | 0.5576 | 0.5076 | 0.2997 | 5 | True |
| phone_theft | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |
| total | r9_native | recency_30 | 5 | 0 | 0 | 0.3182 | 0.8049 | 0.7060 | 0.4070 | 5 | True |
| total | r9_native | recency_90 | 5 | 0 | 0 | 0.0228 | 0.3388 | 0.3530 | 0.2158 | 5 | True |
| total | r9_native | volume_rank | 0 | 0 | 5 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | False |

## Perfis temporais, sem aplicação ao índice

Cada perfil é ajustado por origem, categoria, resolução e precisão. EXACT usa somente 24 horas observadas; PERIOD_ONLY usa as quatro categorias normalizadas já definidas na canonicalização, mais __OTHER__ para categoria inesperada. O vocabulário é fixo antes do treino, não extraído da validação. UNKNOWN é contado e excluído desta avaliação, sem imputação. Não se misturam precisões.

Referência global da mesma categoria/precisão: q_b=(n_b+α)/(N+αB), com α=0.5 por bucket. Perfil local, quando sua amostra por precisão atende ao mesmo predicado de suporte: p_b=(n_local,b+k×q_b)/(n_local+k), k=20. Caso contrário, usa-se q_b explicitamente. Sem suporte global, o perfil fica indisponível. Não há fallback espacial uniforme nem conversão de período em hora.

Log loss = −média de log natural da participação prevista do bucket observado no mês futuro; menor é melhor. Distância TV = metade da soma das diferenças absolutas entre distribuições prevista e observada. As métricas por célula são ponderadas pelo volume futuro. São medidas da distribuição condicional de horário/período entre ocorrências, não probabilidades de crime. TV também sofre com ruído de poucas observações futuras.

Global e local suavizado são comparados nos mesmos eventos futuros dentro do universo de treino. A avaliação inclui fallback global explícito, e também mede separadamente o subconjunto com suporte local para não esconder a cobertura pequena. A distribuição temporal e seus erros nunca alteram o ranking espacial.

### EXACT

| Mês | Alvo | Nível | Células locais | Eventos locais | Eventos via global | Sem perfil | Log loss global | Log loss local/global | Delta LL só locais | TV global | TV local/global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | total | r8_parent | 180 | 4040 | 3293 | 28 | 3.0962 | 3.0767 | -0.0355 | 0.5975 | 0.5817 |
| 2026-04 | total | r9_native | 66 | 1098 | 6235 | 28 | 3.0962 | 3.0823 | -0.0928 | 0.7919 | 0.7848 |
| 2026-04 | phone_theft | r8_parent | 65 | 1798 | 2153 | 26 | 3.0548 | 3.0334 | -0.0470 | 0.5935 | 0.5806 |
| 2026-04 | phone_theft | r9_native | 15 | 349 | 3602 | 26 | 3.0548 | 3.0509 | -0.0448 | 0.7780 | 0.7753 |
| 2026-04 | phone_robbery | r8_parent | 85 | 954 | 2365 | 65 | 3.0435 | 3.0485 | 0.0172 | 0.7498 | 0.7420 |
| 2026-04 | phone_robbery | r9_native | 8 | 67 | 3252 | 65 | 3.0435 | 3.0389 | -0.2275 | 0.8890 | 0.8874 |
| 2026-05 | total | r8_parent | 285 | 5723 | 2951 | 27 | 3.0951 | 3.0487 | -0.0703 | 0.5694 | 0.5420 |
| 2026-05 | total | r9_native | 148 | 2243 | 6431 | 27 | 3.0951 | 3.0506 | -0.1721 | 0.7634 | 0.7448 |
| 2026-05 | phone_theft | r8_parent | 112 | 3126 | 2052 | 25 | 3.0462 | 2.9906 | -0.0921 | 0.5556 | 0.5301 |
| 2026-05 | phone_theft | r9_native | 64 | 1177 | 4001 | 25 | 3.0462 | 2.9963 | -0.2195 | 0.7417 | 0.7242 |
| 2026-05 | phone_robbery | r8_parent | 139 | 1252 | 2199 | 47 | 3.0497 | 3.0528 | 0.0085 | 0.7512 | 0.7410 |
| 2026-05 | phone_robbery | r9_native | 21 | 144 | 3307 | 47 | 3.0497 | 3.0454 | -0.1038 | 0.8887 | 0.8871 |
| 2026-06 | total | r8_parent | 407 | 5797 | 1852 | 16 | 3.0964 | 3.0497 | -0.0617 | 0.5844 | 0.5500 |
| 2026-06 | total | r9_native | 272 | 2906 | 4743 | 16 | 3.0964 | 3.0594 | -0.0974 | 0.7722 | 0.7511 |
| 2026-06 | phone_theft | r8_parent | 165 | 3316 | 1366 | 14 | 3.0439 | 2.9953 | -0.0687 | 0.5655 | 0.5364 |
| 2026-06 | phone_theft | r9_native | 138 | 1715 | 2967 | 14 | 3.0439 | 3.0063 | -0.1027 | 0.7496 | 0.7306 |
| 2026-06 | phone_robbery | r8_parent | 207 | 1324 | 1625 | 20 | 3.0713 | 3.0782 | 0.0154 | 0.7678 | 0.7568 |
| 2026-06 | phone_robbery | r9_native | 44 | 220 | 2729 | 20 | 3.0713 | 3.0702 | -0.0150 | 0.8966 | 0.8938 |
| 2026-07 | total | r8_parent | 507 | 5864 | 1240 | 6 | 3.0746 | 3.0170 | -0.0698 | 0.5740 | 0.5330 |
| 2026-07 | total | r9_native | 343 | 2950 | 4154 | 6 | 3.0746 | 3.0074 | -0.1618 | 0.7784 | 0.7470 |
| 2026-07 | phone_theft | r8_parent | 204 | 3205 | 1159 | 7 | 3.0231 | 2.9414 | -0.1113 | 0.5728 | 0.5281 |
| 2026-07 | phone_theft | r9_native | 195 | 1774 | 2590 | 7 | 3.0231 | 2.9422 | -0.1990 | 0.7672 | 0.7331 |
| 2026-07 | phone_robbery | r8_parent | 267 | 1472 | 1257 | 10 | 3.0559 | 3.0705 | 0.0271 | 0.7571 | 0.7436 |
| 2026-07 | phone_robbery | r9_native | 66 | 253 | 2476 | 10 | 3.0559 | 3.0495 | -0.0683 | 0.8957 | 0.8927 |
| 2026-08 | total | r8_parent | 572 | 5524 | 1023 | 7 | 3.0961 | 3.0259 | -0.0832 | 0.5938 | 0.5481 |
| 2026-08 | total | r9_native | 426 | 3030 | 3517 | 7 | 3.0961 | 3.0063 | -0.1940 | 0.7898 | 0.7480 |
| 2026-08 | phone_theft | r8_parent | 236 | 3216 | 880 | 2 | 3.0498 | 2.9516 | -0.1250 | 0.5840 | 0.5311 |
| 2026-08 | phone_theft | r9_native | 247 | 1904 | 2192 | 2 | 3.0498 | 2.9214 | -0.2763 | 0.7753 | 0.7235 |
| 2026-08 | phone_robbery | r8_parent | 315 | 1406 | 1042 | 8 | 3.0835 | 3.0836 | 0.0001 | 0.7913 | 0.7743 |
| 2026-08 | phone_robbery | r9_native | 80 | 244 | 2204 | 8 | 3.0835 | 3.0737 | -0.0985 | 0.9044 | 0.8994 |

### PERIOD_ONLY

| Mês | Alvo | Nível | Células locais | Eventos locais | Eventos via global | Sem perfil | Log loss global | Log loss local/global | Delta LL só locais | TV global | TV local/global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04 | total | r8_parent | 119 | 1964 | 2004 | 21 | 1.3794 | 1.3117 | -0.1369 | 0.3744 | 0.3355 |
| 2026-04 | total | r9_native | 74 | 696 | 3272 | 21 | 1.3794 | 1.3237 | -0.3175 | 0.5333 | 0.5061 |
| 2026-04 | phone_theft | r8_parent | 111 | 1673 | 1533 | 51 | 1.3777 | 1.3042 | -0.1408 | 0.3896 | 0.3473 |
| 2026-04 | phone_theft | r9_native | 69 | 577 | 2629 | 51 | 1.3777 | 1.3170 | -0.3370 | 0.5332 | 0.5037 |
| 2026-04 | phone_robbery | r8_parent | 2 | 13 | 706 | 13 | 1.3456 | 1.3440 | -0.0898 | 0.5750 | 0.5744 |
| 2026-04 | phone_robbery | r9_native | 0 | 0 | 719 | 13 | 1.3456 | 1.3456 | indefinido | 0.6783 | 0.6783 |
| 2026-05 | total | r8_parent | 155 | 2131 | 1795 | 11 | 1.3959 | 1.3415 | -0.1004 | 0.3782 | 0.3430 |
| 2026-05 | total | r9_native | 124 | 959 | 2967 | 11 | 1.3959 | 1.3470 | -0.2005 | 0.5372 | 0.5135 |
| 2026-05 | phone_theft | r8_parent | 140 | 1668 | 1224 | 24 | 1.3964 | 1.3268 | -0.1207 | 0.3956 | 0.3537 |
| 2026-05 | phone_theft | r9_native | 111 | 730 | 2162 | 24 | 1.3964 | 1.3368 | -0.2363 | 0.5433 | 0.5158 |
| 2026-05 | phone_robbery | r8_parent | 5 | 65 | 940 | 16 | 1.3468 | 1.3380 | -0.1355 | 0.5263 | 0.5198 |
| 2026-05 | phone_robbery | r9_native | 1 | 2 | 1003 | 16 | 1.3468 | 1.3452 | -0.7834 | 0.6549 | 0.6544 |
| 2026-06 | total | r8_parent | 193 | 2202 | 1536 | 6 | 1.3713 | 1.3119 | -0.1009 | 0.3890 | 0.3469 |
| 2026-06 | total | r9_native | 178 | 1250 | 2488 | 6 | 1.3713 | 1.3115 | -0.1790 | 0.5349 | 0.5022 |
| 2026-06 | phone_theft | r8_parent | 161 | 1698 | 1046 | 13 | 1.3693 | 1.2936 | -0.1223 | 0.4138 | 0.3637 |
| 2026-06 | phone_theft | r9_native | 158 | 994 | 1750 | 13 | 1.3693 | 1.2949 | -0.2054 | 0.5445 | 0.5075 |
| 2026-06 | phone_robbery | r8_parent | 10 | 126 | 855 | 6 | 1.3407 | 1.3363 | -0.0345 | 0.5272 | 0.5259 |
| 2026-06 | phone_robbery | r9_native | 2 | 10 | 971 | 6 | 1.3407 | 1.3404 | -0.0364 | 0.6411 | 0.6408 |
| 2026-07 | total | r8_parent | 234 | 2610 | 1625 | 6 | 1.3574 | 1.3013 | -0.0909 | 0.3586 | 0.3165 |
| 2026-07 | total | r9_native | 200 | 1336 | 2899 | 6 | 1.3574 | 1.3013 | -0.1779 | 0.5239 | 0.4931 |
| 2026-07 | phone_theft | r8_parent | 188 | 1937 | 1070 | 7 | 1.3529 | 1.2821 | -0.1100 | 0.3762 | 0.3281 |
| 2026-07 | phone_theft | r9_native | 171 | 1042 | 1965 | 7 | 1.3529 | 1.2836 | -0.2000 | 0.5300 | 0.4947 |
| 2026-07 | phone_robbery | r8_parent | 15 | 142 | 1083 | 2 | 1.3515 | 1.3462 | -0.0461 | 0.5135 | 0.5105 |
| 2026-07 | phone_robbery | r9_native | 4 | 22 | 1203 | 2 | 1.3515 | 1.3465 | -0.2798 | 0.6507 | 0.6478 |
| 2026-08 | total | r8_parent | 300 | 2724 | 1334 | 6 | 1.3845 | 1.3161 | -0.1019 | 0.3859 | 0.3443 |
| 2026-08 | total | r9_native | 251 | 1475 | 2583 | 6 | 1.3845 | 1.2996 | -0.2338 | 0.5413 | 0.5004 |
| 2026-08 | phone_theft | r8_parent | 221 | 1915 | 890 | 12 | 1.3780 | 1.2740 | -0.1522 | 0.4063 | 0.3502 |
| 2026-08 | phone_theft | r9_native | 208 | 1122 | 1683 | 12 | 1.3780 | 1.2693 | -0.2717 | 0.5427 | 0.4917 |
| 2026-08 | phone_robbery | r8_parent | 25 | 176 | 1069 | 2 | 1.3747 | 1.3669 | -0.0557 | 0.5246 | 0.5200 |
| 2026-08 | phone_robbery | r9_native | 7 | 32 | 1213 | 2 | 1.3747 | 1.3668 | -0.3101 | 0.6589 | 0.6560 |

### Consistência temporal no subconjunto local

Delta negativo de log loss favorece o perfil local; positivo favorece a referência global. O maior delta é o pior resultado temporal.

| Alvo | Nível | Precisão | Vitórias locais | Perdas locais | Janelas válidas | Delta médio | Delta mediano | Pior delta | Desvio |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phone_robbery | r8_parent | EXACT | 0 | 5 | 5 | 0.0137 | 0.0154 | 0.0271 | 0.0090 |
| phone_robbery | r8_parent | PERIOD_ONLY | 5 | 0 | 5 | -0.0723 | -0.0557 | -0.0345 | 0.0366 |
| phone_robbery | r9_native | EXACT | 5 | 0 | 5 | -0.1026 | -0.0985 | -0.0150 | 0.0700 |
| phone_robbery | r9_native | PERIOD_ONLY | 4 | 0 | 4 | -0.3524 | -0.2949 | -0.0364 | 0.2705 |
| phone_theft | r8_parent | EXACT | 5 | 0 | 5 | -0.0888 | -0.0921 | -0.0470 | 0.0282 |
| phone_theft | r8_parent | PERIOD_ONLY | 5 | 0 | 5 | -0.1292 | -0.1223 | -0.1100 | 0.0152 |
| phone_theft | r9_native | EXACT | 5 | 0 | 5 | -0.1685 | -0.1990 | -0.0448 | 0.0834 |
| phone_theft | r9_native | PERIOD_ONLY | 5 | 0 | 5 | -0.2501 | -0.2363 | -0.2000 | 0.0504 |
| total | r8_parent | EXACT | 5 | 0 | 5 | -0.0641 | -0.0698 | -0.0355 | 0.0159 |
| total | r8_parent | PERIOD_ONLY | 5 | 0 | 5 | -0.1062 | -0.1009 | -0.0909 | 0.0158 |
| total | r9_native | EXACT | 5 | 0 | 5 | -0.1436 | -0.1618 | -0.0928 | 0.0410 |
| total | r9_native | PERIOD_ONLY | 5 | 0 | 5 | -0.2217 | -0.2005 | -0.1779 | 0.0520 |

Nenhum ganho temporal autoriza aplicar modificadores ao índice principal nesta sprint. Perdas recorrentes favorecem manter a referência global da mesma precisão. Os resultados são condicionais à cobertura local reportada; um bom resultado em poucas células não demonstra utilidade em toda a capital.

## Leakage, limitações e reprodução

Auditoria por origem concilia os splits e as contagens futuras entre SQL em memória e Python. O modelo é congelado por hash antes de avaliar o mês futuro e conferido depois. Testes artificiais alteram e adicionam dados posteriores, mudam a ordem das origens, verificam datas de registro no corte e comparam hashes por origem. Resultados internos são determinísticos, sem relógio de execução no modelo.

O backtest continua retrospectivo: o mesmo snapshot pode conter revisões posteriores de BO e geocodificação que a data original de registro não revela. Os critérios de suporte foram explorados na Sprint 1.5; julho/agosto e hipóteses de recência já foram vistos na Sprint 1.6. Rolling origin testa estabilidade de forma mais ampla, mas não transforma meses já explorados em teste intocado. A seleção e a avaliação nestas cinco janelas não constituem confirmação externa de um vencedor.

As janelas compartilham treino, as células têm dependência espacial e a cobertura muda conforme a amostra cresce. Não se atribui significância formal aos ganhos. Persistem subnotificação, maturidade desigual dos rótulos e ausência de denominador de exposição. O índice permanece relativo, sem rótulos públicos de segurança.

Recomendações aprovadas exigem revisão humana e confirmação em novas janelas ou snapshots realmente disponíveis em cada corte. Resultados negativos e razões de rejeição ficam preservados. r9, quando promissor, permanece pesquisa de detalhe com cobertura e suporte próprios; r9_hierarchy uniforme permanece fora dos candidatos.

Execução: `python data-pipeline/src/risk/run_backtest.py`. Testes: `python -m unittest discover -s data-pipeline/tests -v`. Configuração: `data-pipeline/src/risk/config_backtest.json`. Bibliotecas existentes h3/pyarrow e biblioteca padrão; nenhuma nova dependência.

Saídas internas ignoradas pelo Git em `data/processed/risk/backtest/`: cell_evidence.parquet, candidate_scores.parquet, temporal_profiles.parquet, backtest_results.json e manifest.json. Evidências incluem células sem suporte; scores incluem somente células suportadas. Perfis guardam participações previstas e contagens de treino, sem linhas individuais SSP. O relatório não publica IDs de células nem ranking de locais.

| Entrada | SHA-256 |
| --- | --- |
| cellphone_events_sp_capital.parquet | 7d3ccc31c42c155fe8d04d806f125be7731517b1e7621423d05ba209a5de59c6 |
| spatial/cellphone_spatial_events_r9.parquet | 4b45332e68df8eab68917cf630224ca368ac03d86faf03574e0a904e725d2846 |

| Mês futuro | Modelo congelado SHA-256 |
| --- | --- |
| 2026-04 | 3a8c006db9675809e407bde261f7a5bd9944b1680184f739badfdf4b03744bb0 |
| 2026-05 | df5aa471cd7a4d84bb7dfdc37f9beb27475590091eb93c2888977bf9d9472b45 |
| 2026-06 | db953d5ba65940a5b5f938bad30dce570b7cd032480e986a1813724e22b2e4f2 |
| 2026-07 | 985e900d71f365edb08b22a6062513a7aa76264c100c1f3981c4c27a5eb1c73e |
| 2026-08 | 5d77be57e20c44b09b27519f22443ca75d4f67e402313ef311cabc8d4630a45a |

| Saída | SHA-256 |
| --- | --- |
| backtest_results.json | 20a937f61d38ab256f48132efdae812435a16ccc2db575c8aea54b342b3c900e |
| candidate_scores.parquet | 1f39145120ee2fb64bbe9525ba60d8616e0041524cd15de2cb9be351cd68fc7d |
| cell_evidence.parquet | 6a892e043bc09f21e22cbe6dc470ebdcc244411513c82cd028e4376f1b568848 |
| temporal_profiles.parquet | 68f336dca8a311948b870095a70c115324b14f6eb57972b9087cd1250f9e0168 |

Configuração SHA-256: `9c193005121db586303f35a028d719df10e5b5a672ee0f57d9139599a35dcc78`. O manifest inclui parâmetros integrais, versões e hashes de código, SQL, entradas e saídas. Os dados brutos e os artefatos das sprints anteriores são preservados. Sem commit automático.
