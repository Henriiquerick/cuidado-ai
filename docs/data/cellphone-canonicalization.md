# Canonicalização de celulares — v1.2

Fluxo: `RAW SSP → cellphone_records → cellphone_events`. Esta camada organiza dados históricos; não implementa Risk Score, H3 ou integrações. O arquivo fonte permanece imutável.

## Unidade dos dados e proveniência

Cada linha não vazia das abas de dados gera exatamente um record, inclusive linhas com chave de BO repetida ou conteúdo idêntico. As abas auxiliares são inventariadas, sem tratá-las como ocorrências. Não se filtra por rubrica, ano ou qualidade geográfica.

`record_id` é SHA-256 de uma tupla JSON com hash do arquivo bruto, aba e número físico da linha. É determinístico no mesmo snapshot e distingue cópias idênticas em posições distintas. Se o arquivo for reordenado ou revisado, seus record IDs mudam. Não se promete identidade de registros entre snapshots.

`bo_key` usa SHA-256 da tupla `NOME_DELEGACIA`, `ANO_BO`, `NUM_BO`, convertida para texto com remoção apenas de espaços externos, compatível com o profiler. A tupla evita colisões por concatenação de delimitadores. Não se normalizam acentos ou nomes de delegacias para agrupar BOs. Chaves incompletas recebem uma chave individual derivada de record_id e `bo_key_quality=INCOMPLETE`, evitando unir BOs desconhecidos.

`event_id` depende de bo_key. `source_dataset`, `source_file`, `source_sha256`, `source_sheet`, `source_row` e `pipeline_version` permitem rastreabilidade. `CONT_OBJETO`, `QUANTIDADE_OBJETO` e `VERSAO`, quando disponíveis, são preservados como referência, quantidade bruta e versão da fonte, sem assumir que linhas contam aparelhos únicos ou versões substituem registros anteriores.

## Texto e campos brutos

Cidades e bairros analíticos removem acentos, colapsam espaços e usam caixa alta. `S.PAULO` é alias explícito de `SAO PAULO`. As colunas `*_raw` mantêm o texto original, inclusive espaços e o marcador `NULL`. Escalares numéricos/datas são serializados em texto e seu tipo Python fica em `raw_cell_types`. O XLSX permanece a fonte dos tipos e formatos nativos de célula.

Nas colunas normalizadas, ausência inclui célula vazia, texto vazio e `NULL`, ignorando caixa e espaços externos. Zero não é ausência. Não há correção de logradouro, geocodificação ou inferência de atributos pessoais.

## Tempo e ano

Datas são `date32`, horários `time64[us]` e registro `timestamp[us]` sem fuso inventado. Valores brutos de tempo são preservados. Parsing inválido deixa o campo normalizado nulo e adiciona um código a `normalization_issues`.

- `EXACT`: hora interpretável, incluindo meia-noite. Não atesta exatidão factual do relato.
- `PERIOD_ONLY`: sem hora válida, com um dos períodos observados: A tarde, A noite, Pela manhã ou De madrugada.
- `UNKNOWN`: sem hora válida e sem período delimitado. Inclui Em hora incerta.

`hour_present` e `period_present` permitem medir coexistência e ausência diretamente. Se ambos forem preenchidos, ambos são mantidos; hora válida define EXACT sem presumir coerência com o período. O relatório mede essa combinação em cada execução.

`occurrence_year` deriva da data da ocorrência. `registration_year` deriva de ANO_REGISTRO_BO. ANO_BO participa da chave e é preservado em `bo_year_raw`; nenhum dos três vem do nome do arquivo.

## Categorias e uso criminal futuro

| Rubrica normalizada | crime_category |
| --- | --- |
| Furto (art. 155) | phone_theft |
| Roubo (art. 157) | phone_robbery |
| Perda/Extravio | lost_or_misplaced |
| Qualquer outra ou ausente | other |

A comparação é por igualdade após normalização textual, nunca por trecho como “furto” ou “roubo”. Estas são categorias da camada canônica, autorizadas na Sprint 1.2. O contrato de risco existente não foi alterado; uma integração futura precisará definir o mapeamento explicitamente.

`criminal_risk_excluded=true` para registros lost_or_misplaced/other e eventos ambíguos. Isso impede tratar perdas como dados criminais nesta camada. Um consumidor futuro precisa respeitar essa exclusão. `false` não representa prontidão ou aprovação para risco: qualidade, exposição e regras do futuro motor ainda precisam ser avaliadas.

## Geografia

`latitude_raw` e `longitude_raw` preservam a origem. As colunas numéricas conservam valores finitos mesmo quando fora dos limites; entradas não numéricas/não finitas viram nulo, com o valor bruto preservado.

Ordem das regras de `location_quality`:

1. `INVALID_GLOBAL`: valor informado não interpretável ou latitude fora de [-90,90] ou longitude fora de [-180,180]. Tem prioridade mesmo se a outra coordenada estiver ausente.
2. `MISSING`: ao menos uma coordenada ausente, sem erro global na outra.
3. `OUTSIDE_EXPECTED_REGION`: par globalmente válido fora do envelope aproximado brasileiro latitude [-34,6], longitude [-74,-34].
4. `VALID`: par dentro desse envelope. Não comprova fronteira, município ou precisão.

Nenhum registro é descartado por localização. O envelope é o mesmo usado no profiler, não um polígono territorial.

## Contexto veicular

`vehicle_context` é booleano. True exige um dos valores normalizados explicitamente conhecidos em DESCR_CONDUTA, DESCR_TIPOLOCAL ou DESCR_SUBTIPOLOCAL: Interior de Veículo, Interior de Veículo Particular, Interior de Veículo de Carga, Veículo em movimento ou Veículo. `vehicle_evidence` guarda o campo e o valor que sustentam a marcação.

False significa ausência de evidência mapeada, não prova ausência de contexto veicular. Não se usa mera menção em RUBRICA e não se cria vehicle_break_in.

## Agregação em eventos

Cada bo_key gera um evento. O algoritmo é independente da ordem dos registros no grupo:

- `record_ids` e `record_count` retêm todos os vínculos, inclusive linhas idênticas.
- Cada campo restante de records recebe uma lista de valores distintos não nulos em `<campo>_values`, ordenada deterministicamente.
- `field_null_counts` guarda a quantidade de nulos por campo; `conflict_fields` lista campos com múltiplos valores não nulos, inclusive diferenças de proveniência.
- `location_observations` mantém pares de latitude/longitude, qualidade e contagem juntos. Listas independentes não devem ser combinadas para inventar pares.
- Associações completas entre objetos, datas e locais continuam nos records ligados pelos IDs. `category_counts` preserva as frequências criminais por registro.

Mais de uma rubrica textual normalizada no BO gera `crime_ambiguous=true` e `crime_category=ambiguous`, inclusive duas rubricas diferentes mapeadas para other. Como não há regra aprovada de compatibilidade entre rubricas diferentes, adota-se sinalização conservadora. Variações apenas de caixa, acento ou espaço da mesma rubrica não geram ambiguidade. Nulo junto de rubrica conhecida é preservado em null counts e gera composição de categorias other/conhecida, também ambígua.

Em evento não ambíguo, crime_category é a categoria compartilhada. Em evento ambíguo, nenhuma rubrica prevalece por ordem, frequência ou gravidade.

O recorte da capital exige todas as cidades normalizadas presentes e iguais a SAO PAULO (`capital_status=CONFIRMED`). Se São Paulo coexistir com outra cidade ou ausência, o evento recebe CONFLICT_OR_MISSING e fica apenas na camada geral. Eventos sem cidade são UNKNOWN. Um evento criminalmente ambíguo pode estar geograficamente confirmado na capital.

## Armazenamento e verificação

Schemas explícitos em `data-pipeline/src/normalization/schemas.py`. Dependências fixadas em `requirements.txt`; PyArrow escreve Parquet com compressão ZSTD ([documentação oficial](https://arrow.apache.org/docs/python/parquet.html)). A leitura XLSX é streaming; a ordenação da camada records para agrupar eventos usa uma tabela Arrow em memória, limitação a rever para datasets maiores.

Saídas temporárias ficam dentro de `data/processed/`. Após validar schemas, contagens, soma dos vínculos e SHA-256 bruto, cada arquivo é substituído individualmente e o relatório é escrito. Não é uma transação atômica dos quatro arquivos; os hashes no relatório permitem identificar o conjunto concluído. Uma interrupção durante publicação exige nova execução.

Os Parquets são dados internos sob `data/`, ignorados pelo Git. O relatório contém somente agregados, sem endereços ou coordenadas individuais. Os testes usam dados artificiais e verificam regras, conflitos, vínculos, schemas, leitura após escrita e determinismo dos arquivos.
