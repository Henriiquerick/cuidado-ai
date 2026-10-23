# Sprint 2.5 — Distribuição e presentation_policy v0.1

Análise somente leitura dos índices já publicados; não ajusta ou recalcula o Risk Engine.

Snapshot: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`. Células: **1475**.
SHA-256 do Parquet: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`.
Verificação contra o snapshot ativo: **True**, via role reader, célula a célula.
Período: 2026-01-01 a 2026-08-31.

## População e distribuição

Percentis por interpolação linear em (n−1)·p, somente índices disponíveis. NULL não entra no denominador dos percentis/faixas. Células têm peso igual; não são pessoas, área coberta ou eventos.

| Escopo | Disponíveis | NULL | Valores distintos | Maior empate | Média |
| --- | ---: | ---: | ---: | ---: | ---: |
| overall | 917 | 558 | 209 | 31 | 50.000 |
| theft | 482 | 993 | 482 | 1 | 50.000 |
| robbery | 517 | 958 | 466 | 3 | 50.000 |

| Percentil | overall | theft | robbery |
| --- | ---: | ---: | ---: |
| 0 | 1.4722 | 0.1037 | 1.9826 |
| 5 | 4.0894 | 5.0934 | 7.4371 |
| 10 | 10.0327 | 10.0830 | 11.4217 |
| 20 | 20.2290 | 20.0622 | 20.5706 |
| 25 | 24.5365 | 25.0519 | 24.5164 |
| 40 | 40.0763 | 40.0207 | 38.5977 |
| 50 | 49.5093 | 50.0000 | 50.0000 |
| 60 | 60.2508 | 59.9793 | 60.0193 |
| 75 | 75.0273 | 74.9481 | 74.8066 |
| 80 | 79.8800 | 79.9378 | 79.6712 |
| 90 | 90.0218 | 89.9170 | 89.8066 |
| 95 | 94.9509 | 94.9066 | 95.0677 |
| 99 | 98.9466 | 98.8983 | 98.8240 |
| 100 | 99.9455 | 99.8963 | 99.9033 |

### Histograma em intervalos de 10 pontos

| Intervalo | overall | theft | robbery |
| --- | ---: | ---: | ---: |
| [0, 10) | 79 | 48 | 41 |
| [10, 20) | 98 | 48 | 58 |
| [20, 30) | 93 | 49 | 58 |
| [30, 40) | 90 | 48 | 57 |
| [40, 50) | 100 | 48 | 44 |
| [50, 60) | 88 | 48 | 52 |
| [60, 70) | 95 | 48 | 54 |
| [70, 80) | 91 | 49 | 53 |
| [80, 90) | 90 | 48 | 50 |
| [90, 100] | 93 | 48 | 50 |

## Candidatos

Intervalos fechados à esquerda e abertos à direita; a última faixa inclui 100. Um índice exatamente no corte entra na faixa superior. Não arredondar antes de classificar.

| Escopo / candidato | Cortes | Contagens nas cinco faixas | Distribuição entre disponíveis | Células que mudam vs 20/40/60/80 |
| --- | --- | --- | --- | ---: |
| overall / equal_width | 20.0000 / 40.0000 / 60.0000 / 80.0000 | 177 / 183 / 188 / 186 / 183 | 19.30% / 19.96% / 20.50% / 20.28% / 19.96% | 0 |
| overall / published_quintiles | 20.2290 / 40.0763 / 60.2508 / 79.8800 | 177 / 183 / 188 / 183 / 186 | 19.30% / 19.96% / 20.50% / 19.96% / 20.28% | 3 |
| overall / wider_middle | 10.0000 / 30.0000 / 70.0000 / 90.0000 | 79 / 191 / 373 / 181 / 93 | 8.62% / 20.83% / 40.68% / 19.74% / 10.14% | 373 |
| theft / equal_width | 20.0000 / 40.0000 / 60.0000 / 80.0000 | 96 / 97 / 96 / 97 / 96 | 19.92% / 20.12% / 19.92% / 20.12% / 19.92% | 0 |
| theft / published_quintiles | 20.0622 / 40.0207 / 59.9793 / 79.9378 | 97 / 96 / 96 / 96 / 97 | 20.12% / 19.92% / 19.92% / 19.92% / 20.12% | 2 |
| theft / wider_middle | 10.0000 / 30.0000 / 70.0000 / 90.0000 | 48 / 97 / 192 / 97 / 48 | 9.96% / 20.12% / 39.83% / 20.12% / 9.96% | 192 |
| robbery / equal_width | 20.0000 / 40.0000 / 60.0000 / 80.0000 | 99 / 115 / 96 / 107 / 100 | 19.15% / 22.24% / 18.57% / 20.70% / 19.34% | 0 |
| robbery / published_quintiles | 20.5706 / 38.5977 / 60.0193 / 79.6712 | 104 / 103 / 103 / 103 / 104 | 20.12% / 19.92% / 19.92% / 19.92% / 20.12% | 16 |
| robbery / wider_middle | 10.0000 / 30.0000 / 70.0000 / 90.0000 | 41 / 116 / 207 / 103 / 50 | 7.93% / 22.44% / 40.04% / 19.92% / 9.67% | 219 |

## Concentrações e limites da interpretação

- overall: maior massa empatada = 31 células (3.38% das disponíveis); índice(s): 6.9248. Valores exatamente 0: 0; exatamente 100: 0.
- theft: maior massa empatada = 1 células (0.21% das disponíveis); índice(s): 0.1037, 0.3112, 0.5187, 0.7261, 0.9336, 1.1411, 1.3485, 1.5560, 1.7635, 1.9710 (saída limitada a 10 valores). Valores exatamente 0: 0; exatamente 100: 0.
- robbery: maior massa empatada = 3 células (0.58% das disponíveis); índice(s): 62.4758, 79.4971, 96.8085. Valores exatamente 0: 0; exatamente 100: 0.

Distribuição quase uniforme é esperada para índices relativos baseados em ranks; não demonstra distribuição uniforme de ocorrências nem calibração. O total possui empates: não quebrá-los artificialmente para obter quintis iguais. Roubo é uma combinação aprovada de componentes e sua posição não é um percentil exato do volume. A massa de NULL é a limitação dominante de cobertura, sobretudo nas categorias. Ausentes não são uma sexta faixa baixa.

## Proposta versionada — presentation_policy 0.1.0

Adotar provisoriamente 20/40/60/80, com cinco faixas de concentração histórica relativa: VERY_LOW, LOW, MODERATE, HIGH, VERY_HIGH. Esses cortes foram confrontados com quintis empíricos publicados e com 10/30/70/90. Neste snapshot, as faixas de largura igual já ficam próximas dos quintis; cortes empíricos acrescentam casas decimais e dependência do snapshot, sem benefício de UX demonstrado. O candidato com faixa central larga comprime diferenças e perde resolução de apresentação. Nenhum teste estabelece limiares finais ou significado absoluto de segurança.

A política vive exclusivamente em mobile/src/experience/presentation-policy-v0.1.ts, separada do modelo e do contrato HTTP. Não há recalibração, transformação do índice nem substituição de confidence. A proposta é aplicada ao MVP experimental para revisão humana; não é decisão irreversível de produto. Reavaliar as faixas por escopo quando o snapshot/modelo mudar; não refazer percentis no aparelho.

Os rótulos comparam apenas o universo elegível de cada escopo. Não comparar numericamente furto e roubo, não afirmar crescimento e não apresentar faixas como probabilidades. Usar texto genérico sobre posição relativa da concentração; não afirmar que todo índice, particularmente o blend de roubo, ordena diretamente contagens.

MEDIUM: “Há informações históricas suficientes para esta leitura.” LOW/NULL: “Ainda faltam informações históricas suficientes ou regulares nesta categoria.” Confidence não garante precisão geográfica, atualização da fonte ou cobertura completa.

Percentuais neste relatório descrevem distribuição de células; não atravessam a interface como risco. Período limitado, subnotificação, exposição desconhecida e ausência de teste de compreensão com usuários permanecem limitações. Sem novos rótulos públicos de segurança.
