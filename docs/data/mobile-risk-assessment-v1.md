# Mobile Risk Assessment v1 — Sprint 2.4

O [schema público/mobile](../../contracts/mobile-risk-assessment.v1.schema.json) é uma projeção do [Location Risk Query v1](location-risk-query-v1.md). O contrato interno permanece intacto. A partir desta sprint, `GET /v1/risk/location` responde com a projeção mobile; consumidores experimentais anteriores do HTTP devem migrar. Não existe rota HTTP alternativa que exponha o DTO interno.

## Fronteira

`latitude/longitude → assess_location → DTO interno → project_mobile → JSON mobile`.

O serviço mantém a conversão canônica via r9 → parent r8. O adapter HTTP seleciona campos por allowlist, sem arredondamento ou recálculo. Nenhuma lógica espacial, fórmula, reason, ID de snapshot ou versão de modelo/dados atravessa essa fronteira. `contract_version = 1.0.0` identifica **este contrato mobile**, não uma versão do modelo.

Campos obrigatórios: `contract_version`, `status`, `reference: {start, end}`, `overall`, `theft`, `robbery`, `disclaimer`. Cada escopo observado contém somente `{index, confidence}`. Índice presente é um número de 0 a 100 com confidence `MEDIUM`; índice indisponível é `null` com `LOW`. Zero numérico continua sendo um índice disponível. `HIGH` não é aceito. Confidence não é recalculada no mobile.

| Status | HTTP | Referência | Escopos |
| --- | ---: | --- | --- |
| ASSESSMENT_AVAILABLE | 200 | Datas ISO presentes | Três índices disponíveis |
| ASSESSMENT_PARTIAL | 200 | Datas ISO presentes | Um ou mais índices NULL, inclusive todos |
| CELL_NOT_OBSERVED | 200 | Datas do snapshot | Três escopos NULL |
| NO_ACTIVE_SNAPSHOT | 503 | start/end NULL | Três escopos NULL |
| INVALID_LOCATION | 400 | start/end NULL | Três escopos NULL |

O parser TypeScript verifica chaves exatas, versão, status, datas reais/ordenadas, números finitos, pares índice/confidence e coerência entre status e conteúdo. Rejeita propriedades adicionais, incluindo metadados internos. O JSON Schema documenta as mesmas regras; a ordem das datas é uma validação adicional do parser.

Falhas técnicas continuam usando o envelope HTTP `{error: {code}}`, fora do contrato de assessment. O client distingue falha de conexão, resposta malformada, indisponibilidade do serviço e indisponibilidade de dados. Mensagens de exceção/servidor não são exibidas.

## Apresentação experimental

Índices são concentração histórica **relativa**, nunca estimativas de vitimização. O disclaimer obrigatório aparece na resposta e na tela, inclusive antes da primeira consulta:

> Índices representam concentração histórica relativa. Não representam probabilidade de crime ou chance de vitimização.

Os termos negados nesse disclaimer são a única exceção à restrição de linguagem da tela. Não há percentuais, rótulos de segurança, ranking público ou texto derivado de reasons. Valores são arredondados apenas para exibição, com uma casa decimal; o client mantém os valores recebidos. Confidence aparece como “Confiança dos dados: Média/Baixa”. Datas usam DD/MM/YYYY sem conversão de fuso.

Para índice NULL: “Dados insuficientes nesta categoria”. Para célula não observada: “Ainda não temos dados suficientes para avaliar esta região.” Nenhum estado de ausência de evidência é convertido em garantia de segurança.

Veja [execução local e localização](../mobile/risk-integration-v1.md) e [validação da Sprint 2.4](../../data-pipeline/reports/cellphones_2026_mobile_risk_integration.md).
