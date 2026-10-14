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
