# Risk Engine — conceitos v1

A primeira versão será determinística, explicável, baseada em dados históricos e independente de IA generativa. O mobile receberá uma avaliação estruturada, sem conhecer a implementação interna do algoritmo. Um score é um índice contextual, não uma probabilidade calibrada de crime nem uma garantia de segurança.

## Conceitos
- `officialRisk`: índice baseado em dados oficiais, sem alteração direta por relatos ou feedback.
- `communitySignal`: sinal comunitário separado, sujeito a moderação e avaliação de confiabilidade.
- `contextualRisk`: avaliação do contexto a partir dos sinais disponíveis, preservando a distinção entre suas origens.
- `confidence`: confiabilidade da estimativa, considerando qualidade e cobertura dos dados; não é probabilidade de ocorrência.

O contrato [risk-assessment.v1.schema.json](../../contracts/risk-assessment.v1.schema.json) define o formato inicial de apresentação. `overall` representa a avaliação contextual consolidada; não estabelece fórmula de combinação dos conceitos acima.

## Fatores possíveis
Quantidade de ocorrências, recência, hora, dia da semana, categoria, concentração espacial, tendência recente, sazonalidade, eventos e exposição populacional. São possibilidades de evolução, sem pesos matemáticos, limiares ou fórmula definidos nesta etapa. Eventos não constituem dados criminais por si sós.

## Níveis
| Código | Interface |
| --- | --- |
| `lower` | Risco menor |
| `attention` | Atenção |
| `high` | Risco elevado |
| `critical` | Risco crítico |

Ausência de dados não significa risco menor. Uma resposta não precisa incluir todas as categorias; indisponibilidade e limitações devem ser explicadas por códigos de razões. Categorias sensíveis somente podem ser usadas quando a fonte permitir identificá-las, sem inferir identidade ou gênero.

As razões serão códigos estáveis traduzidos pelo mobile. A atualização dos dados será informada separadamente do momento da avaliação. Nenhum limiar numérico de classificação é fixado pelo schema. Feedback de utilidade não altera o score e parceiros comerciais não influenciam o Risk Engine.

## Experimento interno v0 — Sprint 1.6

O primeiro experimento offline está em `data-pipeline/src/risk/`, com [configuração versionada](../../data-pipeline/src/risk/config_v0.json) e [relatório de validação](../../data-pipeline/reports/cellphones_2026_risk_engine_v0.md). `historical_risk_index` é uma posição relativa de volume histórico, com comparação explícita contra `train_event_count`; cenários de recência e composição são avaliados separadamente. Não há transformação em níveis públicos de segurança.

O treino usa janeiro–junho de 2026, inclusive disponibilidade por data de registro; julho–agosto serve à validação retrospectiva. A hierarquia usa exclusivamente r9 → parent lógico r8. Suporte, concentração temporal e confidence permanecem separados do índice; sem suporte, a avaliação é nula. A versão experimental não implementa o contrato de apresentação mobile acima nem define pesos ou limiares operacionais para ele.

O fallback uniforme e os demais cenários precisam ser julgados pelos resultados, inclusive perdas frente ao baseline. A configuração herdada da descoberta e a falta de snapshots históricos limitam a independência da validação. Uma nova janela e revisão humana são necessárias antes de qualquer uso no produto.

## Backtest rolling-origin — Sprint 1.7

O [backtest retrospectivo](../../data-pipeline/reports/cellphones_2026_risk_engine_backtest.md) avalia cinco origens expansivas com disponibilidade por data de registro. O Champion oficial é a contagem histórica / volume_rank em r8 parent. Challengers de recência e blends precisam de ganhos consistentes e limites de perda por janela conforme [config_backtest.json](../../data-pipeline/src/risk/config_backtest.json); uma média favorável não basta.

Furto e roubo têm suporte e confidence próprios em cada origem. r9 nativo é uma avaliação de detalhe separada; o fallback uniforme r9_hierarchy não é candidato operacional. Perfis EXACT e PERIOD_ONLY são validados separadamente e não modificam o índice principal. Os resultados produzem recomendações para revisão humana, sem promoção automática ou integração com produto.

## Contrato de serving experimental — Sprint 2.0

As decisões aprovadas são overall r8_parent/volume_rank, theft r8_parent/recency_90 e robbery r8_parent/volume_recency_w0.5. r9 permanece pesquisa e o modificador temporal fica desativado. A aprovação não altera os resultados históricos dos relatórios anteriores.

O [Risk Serving v1](risk-serving-v1.md) define a fronteira com a futura persistência/API, separado da apresentação. O [schema](../../data-pipeline/schemas/risk-serving-v1.schema.json) preserva índices NULL, confidence LOW/MEDIUM independente do índice e reasons versionados por escopo. Snapshots reproduzíveis carregam período, instante explícito, versão do modelo e hash dos dados. Não há banco, endpoints ou integração mobile nesta etapa.
