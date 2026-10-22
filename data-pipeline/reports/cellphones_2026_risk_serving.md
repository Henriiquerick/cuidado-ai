# Risk Serving v1 — snapshot experimental

Sprint 2.0. Contrato estável entre Risk Engine e futura persistência/API. Nenhuma integração de produto.

Período inclusivo: 2026-01-01 a 2026-08-31. Gerado em 2026-10-16T22:50:36Z.
Células exportadas: **1475**. Eventos elegíveis disponíveis: **87493**.

Índices 0–100 representam posições relativas internas, não probabilidade de crime, percentual de risco ou chance de vitimização.

| Escopo | Modelo aprovado (interno) | LOW | MEDIUM | Índices NULL |
| --- | --- | --- | --- | --- |
| overall | r8_parent / volume_rank | 558 | 917 | 558 |
| theft | r8_parent / recency_90 | 993 | 482 | 993 |
| robbery | r8_parent / volume_recency_w0.5 | 958 | 517 | 958 |

HIGH não é emitido. Suporte e confidence são calculados separadamente por categoria, sem depender do valor do índice.

## Contrato e disponibilidade

Schema: [risk-serving-v1.schema.json](../schemas/risk-serving-v1.schema.json). Semântica e versões: [risk-serving-v1.md](../../docs/data/risk-serving-v1.md).

Uma linha por parent r8 ocupado no período, inclusive sem suporte. Células ausentes não significam zero ocorrências ou segurança. Nenhuma linha r9 é exportada; modificador temporal permanece desativado.

Índice indisponível é NULL e confidence LOW no respectivo escopo. Índice disponível tem confidence MEDIUM. O total não substitui categorias sem suporte. sample_size, active_days e active_months descrevem somente o total.

| Campo | Nulos |
| --- | --- |
| generated_at | 0 |
| reference_start | 0 |
| reference_end | 0 |
| model_version | 0 |
| data_version | 0 |
| contract_version | 0 |
| reasons_version | 0 |
| h3_cell | 0 |
| h3_resolution | 0 |
| sample_size | 0 |
| active_days | 0 |
| active_months | 0 |
| reasons | 0 |
| overall_index | 558 |
| overall_confidence | 0 |
| theft_index | 993 |
| theft_confidence | 0 |
| robbery_index | 958 |
| robbery_confidence | 0 |

## Auditoria de disponibilidade

| Destino | Eventos |
| --- | --- |
| outside_reference_period | 1293 |
| train | 87493 |
| train_inconsistent_registration | 1 |

Os eventos são revalidados contra a camada canônica; ocorrência e maior data de registro devem estar dentro dos cortes aplicáveis. Registros ausentes, posteriores ao corte ou anteriores à ocorrência não participam do ajuste.

## Reasons versionados

| Escopo | Código | Células |
| --- | --- | --- |
| overall | HIGH_HISTORICAL_CONCENTRATION | 93 |
| overall | LIMITED_SAMPLE | 558 |
| theft | INSUFFICIENT_CATEGORY_SUPPORT | 993 |
| theft | RECENT_THEFT_CONCENTRATION | 48 |
| robbery | INSUFFICIENT_CATEGORY_SUPPORT | 958 |
| robbery | RECENT_ROBBERY_CONCENTRATION | 52 |

Reasons não contêm frases. As razões de concentração são explicações de componentes históricos; não afirmam tendência de crescimento nem perigo.

## Reprodutibilidade e validação

- contract_version: `1.0.0`; reasons_version: `1.0.0`.
- model_version: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`.
- data_version: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`.
- snapshot_id: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`.
- Parquet SHA-256: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`.

Saída ignorada: `data/processed/risk/serving/767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2/risk_serving_snapshot.parquet`, acompanhada de `manifest.json` interno.

O timestamp é argumento explícito. Reproduzir exige os mesmos dados, parâmetros, código, versões de bibliotecas e timestamp. O manifest guarda hashes, configuração e ambiente; os detalhes internos não são colunas do serving.

Validação executada: campos e tipos do schema, H3 r8 válido, unicidade, metadados uniformes, limites finitos 0–100, consistência NULL/confidence/reasons, reconciliação de eventos, leitura de retorno do Parquet e hashes das entradas antes/depois.

```bash
python data-pipeline/src/risk/run_serving.py --reference-start 2026-01-01 --reference-end 2026-08-31 --generated-at 2026-10-16T22:50:36Z
```

## Limitações e warnings

- Reajuste do modelo aprovado usando janeiro–agosto; este snapshot não é uma nova validação fora da amostra. Resultados retrospectivos das Sprints 1.6/1.7 permanecem válidos apenas no seu protocolo.
- Não existem snapshots históricos de revisões de BO/geocodificação; corte por registro não reconstrói integralmente a disponibilidade histórica.
- Agosto pode ter registros tardios ainda não observados. O período não representa todo o ano de 2026; generated_at não comprova atualização da fonte até esse instante.
- Persistem subnotificação, seleção geográfica aproximada, dependência entre eventos e ausência de denominador de exposição.
- LOW inclui insuficiência de quantidade ou diversidade temporal. Nulos não devem ser convertidos em zero, interpolados ou preenchidos com outra categoria.
- Índices relativos têm universos próprios por escopo/snapshot; não são aditivos ou diretamente comparáveis entre categorias/períodos.
- O contrato de apresentação atual exige score não nulo, níveis e confidence numérica; não é compatível diretamente. Um futuro adaptador exige decisão explícita, sem inventar tradução LOW/MEDIUM para percentuais.
- Validação local cobre o vocabulário usado neste schema; não é um validador JSON Schema genérico. Nenhuma dependência foi adicionada.

Sem commit automático. Snapshot experimental aguardando revisão humana.
