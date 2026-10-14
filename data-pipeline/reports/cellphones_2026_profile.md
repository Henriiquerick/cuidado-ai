# SSP-SP — perfil de celulares subtraídos

Arquivo: `CelularesSubtraidos_2026.xlsx`. Tamanho: 64660924 bytes.

SHA-256: `519a4acc7d90ef2f8c8ffa9dba0874772df992dccc9cd86bb757d91072247c3c`. Confirmado idêntico antes e após a leitura.

## Método e limites

Leitura somente leitura, todas as abas inventariadas, primeira linha como cabeçalho das abas de dados. Abas sem qualquer coluna principal são auxiliares, inventariadas mas não perfiladas. Linhas completamente vazias são contadas separadamente. Ausência = célula vazia, texto só com espaços ou marcador textual NULL (ignora caixa), observado na fonte. Zero não é ausência. Tipos são inferidos dos valores não vazios, sem coerção da base. Valores únicos distinguem tipos e valores originais; frequências textuais removem espaços nas extremidades.

Todos os percentuais usam linhas brutas da respectiva aba, salvo bairros (linhas da capital). BOs únicos excluem chaves incompletas e são calculados por aba; não some BOs entre abas. Datas aceitam objetos Excel, formatos brasileiros e ISO; números não formatados como data não são adivinhados. Horas numéricas aceitam apenas fração de dia Excel [0,1). Fórmulas não são executadas; serão textos e podem ser apontadas como inválidas.

Envelope brasileiro aproximado: latitude [-34,6], longitude [-74,-34]. Não é um teste de fronteira territorial; apenas plausibilidade. Nenhuma anomalia é descartada. Capital reconhecida por CIDADE = São Paulo ou S.PAULO (grafia observada na fonte), ignorando acentos, caixa e espaços repetidos; bairros não são unificados por grafia.

Somente agregados de campos solicitados são publicados; não há IDs de BO, nomes de pessoas, endereços, coordenadas individuais ou cópia linha a linha. Campos de status são apresentados como valores de origem, sem inferir identidade. Frequências limitadas aos 20 valores mais comuns, com desempate textual determinístico.

## Abas

| Aba | Linhas | Colunas | Status |
| --- | --- | --- | --- |
| METODOLOGIA | 11 | 4 | auxiliar; sem colunas de dados; não analisada |
| DICIONARIO DE DADOS | 62 | 2 | auxiliar; sem colunas de dados; não analisada |
| CELULAR_2026 | 227555 | 55 | analisada |

## Aba: CELULAR_2026

Linhas brutas não vazias: **227555**. Colunas: **55**.

### Estrutura e ausência

| column | inferred_type | non_null_count | null_count | null_percentage | unique_count |
| --- | --- | --- | --- | --- | --- |
| TIPO_INTOLERANCIA | string | 22 | 227533 | 99.99% | 3 |
| DESDOBRAMENTO | string | 6020 | 221535 | 97.35% | 24 |
| CIRCUNSTANCIA | string | 37324 | 190231 | 83.60% | 93 |
| DESCR_UNIDADE | string | 76623 | 150932 | 66.33% | 1 |
| DESCR_PERIODO | string | 96604 | 130951 | 57.55% | 5 |
| DESCR_CONDUTA | string | 130172 | 97383 | 42.80% | 21 |
| HORA_OCORRENCIA | time | 130951 | 96604 | 42.45% | 7902 |
| CEP | integer | 209067 | 18488 | 8.12% | 49263 |
| LATITUDE | integer, number | 209876 | 17679 | 7.77% | 101515 |
| LONGITUDE | integer, number | 209876 | 17679 | 7.77% | 100785 |
| NUMERO_LOGRADOURO | integer | 212383 | 15172 | 6.67% | 6758 |
| FLAG_BLOQUEIO | string | 213015 | 14540 | 6.39% | 2 |
| FLAG_DESBLOQUEIO | string | 213015 | 14540 | 6.39% | 2 |
| BAIRRO | integer, string | 226008 | 1547 | 0.68% | 11915 |
| DATAHORA_IMPRESSAO_BO | datetime | 227490 | 65 | 0.03% | 253 |
| ANO_BO | integer | 227555 | 0 | 0.00% | 5 |
| ANO_REGISTRO_BO | integer | 227555 | 0 | 0.00% | 1 |
| AUTORIA_BO | string | 227555 | 0 | 0.00% | 3 |
| BTL | string | 227555 | 0 | 0.00% | 99 |
| CIA | string | 227555 | 0 | 0.00% | 14 |
| CIDADE | string | 227555 | 0 | 0.00% | 601 |
| CMD | string | 227555 | 0 | 0.00% | 23 |
| COD IBGE | integer | 227555 | 0 | 0.00% | 584 |
| CONT_OBJETO | integer | 227555 | 0 | 0.00% | 196652 |
| DATAHORA_REGISTRO_BO | datetime | 227555 | 0 | 0.00% | 243 |
| DATA_COMUNICACAO_BO | datetime | 227555 | 0 | 0.00% | 282 |
| DATA_OCORRENCIA_BO | datetime | 227555 | 0 | 0.00% | 830 |
| DESCRICAO_APRESENTACAO | string | 227555 | 0 | 0.00% | 5 |
| DESCR_MODO_OBJETO | string | 227555 | 0 | 0.00% | 1 |
| DESCR_SUBTIPOLOCAL | string | 227555 | 0 | 0.00% | 234 |
| DESCR_SUBTIPO_OBJETO | string | 227555 | 0 | 0.00% | 2 |
| DESCR_TIPOLOCAL | string | 227555 | 0 | 0.00% | 29 |
| DESCR_TIPO_OBJETO | string | 227555 | 0 | 0.00% | 1 |
| DESC_LEI | string | 227555 | 0 | 0.00% | 18 |
| FLAG_ATO_INFRACIONAL | string | 227555 | 0 | 0.00% | 2 |
| FLAG_FLAGRANTE | string | 227555 | 0 | 0.00% | 2 |
| FLAG_INTOLERANCIA | string | 227555 | 0 | 0.00% | 3 |
| FLAG_STATUS | string | 227555 | 0 | 0.00% | 1 |
| ID_DELEGACIA | integer | 227555 | 0 | 0.00% | 1072 |
| LOGRADOURO | integer, string | 227555 | 0 | 0.00% | 44072 |
| LOGRADOURO_VERSAO | integer | 227555 | 0 | 0.00% | 6 |
| MARCA_OBJETO | string | 227555 | 0 | 0.00% | 20 |
| MES_REGISTRO_BO | integer | 227555 | 0 | 0.00% | 8 |
| NOME_DELEGACIA | string | 227555 | 0 | 0.00% | 1072 |
| NOME_DELEGACIA_CIRC | string | 227555 | 0 | 0.00% | 1012 |
| NOME_DEPARTAMENTO | string | 227555 | 0 | 0.00% | 19 |
| NOME_DEPARTAMENTO_CIRC | string | 227555 | 0 | 0.00% | 14 |
| NOME_MUNICIPIO | string | 227555 | 0 | 0.00% | 601 |
| NOME_MUNICIPIO_CIRC | string | 227555 | 0 | 0.00% | 584 |
| NOME_SECCIONAL | string | 227555 | 0 | 0.00% | 87 |
| NOME_SECCIONAL_CIRC | string | 227555 | 0 | 0.00% | 73 |
| NUM_BO | string | 227555 | 0 | 0.00% | 188249 |
| QUANTIDADE_OBJETO | integer | 227555 | 0 | 0.00% | 45 |
| RUBRICA | string | 227555 | 0 | 0.00% | 122 |
| VERSAO | integer | 227555 | 0 | 0.00% | 8 |

### BOs únicos

| Métrica | Valor |
| --- | --- |
| Linhas brutas | 227555 |
| Chaves completas | 227555 |
| BOs únicos entre chaves completas | 188249 |
| Linhas duplicadas excedentes (após primeira por chave) | 39306 |
| Linhas pertencentes a grupos duplicados | 57998 |
| Duplicação sobre linhas brutas | 17.27% |
| Chaves incompletas | 0 |

Duplicação da chave não implica duplicação de ocorrência ou objeto; nenhuma linha é removida.

### Tempo

| Campo | % preenchido | Inválidos preenchidos |
| --- | --- | --- |
| DATA_OCORRENCIA_BO | 100.00% | 0 |
| HORA_OCORRENCIA | 57.55% | 0 |
| DESCR_PERIODO | 42.45% | não se aplica |
| DATAHORA_REGISTRO_BO | 100.00% | 0 |
| ANO_BO | 100.00% | 0 |
| ANO_REGISTRO_BO | 100.00% | 0 |

#### Registros por ano: DATA_OCORRENCIA_BO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| 2006 | 1 | 0.00% |
| 2007 | 5 | 0.00% |
| 2008 | 3 | 0.00% |
| 2009 | 1 | 0.00% |
| 2012 | 1 | 0.00% |
| 2014 | 3 | 0.00% |
| 2015 | 10 | 0.00% |
| 2016 | 57 | 0.03% |
| 2018 | 2 | 0.00% |
| 2019 | 4 | 0.00% |
| 2020 | 8 | 0.00% |
| 2021 | 11 | 0.00% |
| 2022 | 41 | 0.02% |
| 2023 | 74 | 0.03% |
| 2024 | 129 | 0.06% |
| 2025 | 3934 | 1.73% |
| 2026 | 223271 | 98.12% |

Valores únicos: 17. Linhas fora do top: 0.

#### Registros por ano: ANO_BO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| 2022 | 10 | 0.00% |
| 2023 | 13 | 0.01% |
| 2024 | 9 | 0.00% |
| 2025 | 115 | 0.05% |
| 2026 | 227408 | 99.94% |

Valores únicos: 5. Linhas fora do top: 0.

#### Registros por ano: ANO_REGISTRO_BO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| 2026 | 227555 | 100.00% |

Valores únicos: 1. Linhas fora do top: 0.

#### Período

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| A tarde | 27762 | 12.20% |
| A noite | 27193 | 11.95% |
| Pela manhã | 23501 | 10.33% |
| De madrugada | 15881 | 6.98% |
| Em hora incerta | 2267 | 1.00% |

Valores únicos: 5. Linhas fora do top: 0.

#### Hora

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| 0 | 3664 | 1.61% |
| 1 | 3121 | 1.37% |
| 2 | 2804 | 1.23% |
| 3 | 2722 | 1.20% |
| 4 | 3387 | 1.49% |
| 5 | 4314 | 1.90% |
| 6 | 4472 | 1.97% |
| 7 | 4638 | 2.04% |
| 8 | 4144 | 1.82% |
| 9 | 4079 | 1.79% |
| 10 | 4382 | 1.93% |
| 11 | 4837 | 2.13% |
| 12 | 5572 | 2.45% |
| 13 | 5364 | 2.36% |
| 14 | 6403 | 2.81% |
| 15 | 5636 | 2.48% |
| 16 | 6038 | 2.65% |
| 17 | 6483 | 2.85% |
| 18 | 8524 | 3.75% |
| 19 | 9198 | 4.04% |
| 20 | 9042 | 3.97% |
| 21 | 8385 | 3.68% |
| 22 | 7401 | 3.25% |
| 23 | 6341 | 2.79% |

Valores únicos: 24. Linhas fora do top: 0.

### Geografia

| Métrica | Contagem | % das linhas |
| --- | --- | --- |
| Latitude preenchida | 209876 | 92.23% |
| Longitude preenchida | 209876 | 92.23% |
| Coordenadas completas (preenchidas) | 209876 | 92.23% |
| Pares globalmente válidos | 209774 | 92.19% |
| Latitude inválida (não numérica ou fora de [-90,90]) | 102 | 0.04% |
| Longitude inválida (não numérica ou fora de [-180,180]) | 102 | 0.04% |
| Latitude válida fora do envelope brasileiro | 0 | 0.00% |
| Longitude válida fora do envelope brasileiro | 13345 | 5.86% |
| Pares completos anômalos | 13447 | 5.91% |
| Cidade de São Paulo | 133754 | 58.78% |

#### Top 20 bairros da capital (% das linhas da capital)

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| PINHEIROS | 5372 | 4.02% |
| BELA VISTA | 3746 | 2.80% |
| BARRA FUNDA | 3146 | 2.35% |
| SANTO AMARO | 3144 | 2.35% |
| VILA MARIANA | 2951 | 2.21% |
| BRÁS | 2620 | 1.96% |
| CONSOLAÇÃO | 2354 | 1.76% |
| SANTANA | 2187 | 1.64% |
| JARDIM PAULISTA | 2175 | 1.63% |
| ITAIM BIBI | 2109 | 1.58% |
| REPUBLICA | 1886 | 1.41% |
| LIBERDADE | 1879 | 1.40% |
| CAPAO REDONDO | 1711 | 1.28% |
| IPIRANGA | 1658 | 1.24% |
| CONSOLACAO | 1593 | 1.19% |
| REPÚBLICA | 1474 | 1.10% |
| MOOCA | 1469 | 1.10% |
| ITAQUERA | 1398 | 1.05% |
| SANTA CECILIA | 1382 | 1.03% |
| BOM RETIRO | 1311 | 0.98% |

Valores únicos: 1834. Linhas fora do top: 87909.

### Criminalidade e objetos

#### RUBRICA

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Furto (art. 155) | 104931 | 46.11% |
| Roubo (art. 157) | 73445 | 32.28% |
| Perda/Extravio | 33070 | 14.53% |
| Localização/Apreensão e Entrega de veículo | 2801 | 1.23% |
| Outros não criminal | 2142 | 0.94% |
| Estelionato (art. 171) | 1598 | 0.70% |
| Lesão corporal (art. 129) | 1136 | 0.50% |
| Localização/Apreensão de veículo | 931 | 0.41% |
| Violência Doméstica | 830 | 0.36% |
| Ameaça (art. 147) | 801 | 0.35% |
| Apropriação indébita (art. 168) | 571 | 0.25% |
| Extorsão (art. 158) | 508 | 0.22% |
| Localização/Apreensão e Entrega de objeto | 464 | 0.20% |
| Apropriação de coisa havida por erro, caso fortuito, força da natureza (art 169) | 409 | 0.18% |
| Entrega de veículo localizado/apreendido | 408 | 0.18% |
| Localização/Apreensão de objeto | 400 | 0.18% |
| Dano (art. 163) | 336 | 0.15% |
| Injúria (art. 140) | 266 | 0.12% |
| Receptação (art. 180) | 228 | 0.10% |
| Invasão de dispositivo informático | 190 | 0.08% |

Valores únicos: 122. Linhas fora do top: 2090.

#### DESCR_CONDUTA

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Outros | 80683 | 35.46% |
| Transeunte | 22452 | 9.87% |
| Veículo | 9773 | 4.29% |
| Residência | 4373 | 1.92% |
| Interior de Veículo | 3604 | 1.58% |
| Estabelecimento Comercial | 2560 | 1.13% |
| Interior Transporte Coletivo | 1840 | 0.81% |
| Interior Estabelecimento | 1618 | 0.71% |
| Carga | 1029 | 0.45% |
| Estabelecimento-Outros | 581 | 0.26% |
| Pessoa | 507 | 0.22% |
| Aplicativo de Mobilidade Urbana | 474 | 0.21% |
| Estabelecimento Ensino | 198 | 0.09% |
| Condomínio Residêncial | 161 | 0.07% |
| Coletivo | 150 | 0.07% |
| Condomínio Comercial | 103 | 0.05% |
| Saidinha de Banco | 25 | 0.01% |
| Estabelecimento Bancário (Roubo/Furto a Banco) | 17 | 0.01% |
| Caixa Eletrônico | 11 | 0.00% |
| Fios e Cabos | 10 | 0.00% |

Valores únicos: 21. Linhas fora do top: 3.

#### DESCR_TIPOLOCAL

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Via Pública | 186633 | 82.02% |
| Residência | 9398 | 4.13% |
| Terminal/Estação | 8715 | 3.83% |
| Outros | 7578 | 3.33% |
| Comércio e Serviços | 3068 | 1.35% |
| Lazer e Recreação | 1647 | 0.72% |
| Restaurante e Afins | 1480 | 0.65% |
| Rodovia/Estrada | 1223 | 0.54% |
| Condomínio Comercial | 1001 | 0.44% |
| Shopping Center | 837 | 0.37% |
| Condomínio Residencial | 832 | 0.37% |
| Centro Comercial/Empresarial | 786 | 0.35% |
| Saúde | 700 | 0.31% |
| Estacionamento/Garagem | 535 | 0.24% |
| Unidade Rural | 481 | 0.21% |
| Area não Ocupada | 479 | 0.21% |
| Estabelecimento de Ensino | 397 | 0.17% |
| Repartição Pública | 367 | 0.16% |
| Hospedagem | 296 | 0.13% |
| Favela | 203 | 0.09% |

Valores únicos: 29. Linhas fora do top: 899.

#### DESCR_SUBTIPOLOCAL

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Via Pública | 181632 | 79.82% |
| Casa | 9039 | 3.97% |
| Outros | 7804 | 3.43% |
| Metroviário e Ferroviário Metropolitano | 6820 | 3.00% |
| Transeunte | 1676 | 0.74% |
| Lojas | 1357 | 0.60% |
| Interior de Transporte Coletivo | 1284 | 0.56% |
| Ônibus/Lotação/Trolebus | 1020 | 0.45% |
| Bar/Botequim | 988 | 0.43% |
| Veículo em movimento | 822 | 0.36% |
| Interior de Veículo Particular | 756 | 0.33% |
| Mercado | 692 | 0.30% |
| Praça | 631 | 0.28% |
| Área Comum | 591 | 0.26% |
| Casas | 587 | 0.26% |
| Acostamento | 432 | 0.19% |
| Rodoviário | 415 | 0.18% |
| Posto de Gasolina | 379 | 0.17% |
| Hospital | 359 | 0.16% |
| Apartamento | 304 | 0.13% |

Valores únicos: 234. Linhas fora do top: 9967.

#### DESCR_MODO_OBJETO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Subtraído | 227555 | 100.00% |

Valores únicos: 1. Linhas fora do top: 0.

#### DESCR_TIPO_OBJETO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Telecomunicação | 227555 | 100.00% |

Valores únicos: 1. Linhas fora do top: 0.

#### DESCR_SUBTIPO_OBJETO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Telefone Celular | 227242 | 99.86% |
| Telefone Celular-Rádio | 313 | 0.14% |

Valores únicos: 2. Linhas fora do top: 0.

#### MARCA_OBJETO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Apple | 77354 | 33.99% |
| Samsung | 70315 | 30.90% |
| Motorola | 42993 | 18.89% |
| Xiaomi | 22135 | 9.73% |
| Outros | 12403 | 5.45% |
| LG | 953 | 0.42% |
| Positivo | 418 | 0.18% |
| Multilaser | 217 | 0.10% |
| Asus | 201 | 0.09% |
| Nokia | 143 | 0.06% |
| Huawei | 93 | 0.04% |
| Alcatel | 90 | 0.04% |
| Lenovo | 75 | 0.03% |
| ZTE | 51 | 0.02% |
| Siemens | 39 | 0.02% |
| Microsoft | 31 | 0.01% |
| BLU | 17 | 0.01% |
| Sony | 14 | 0.01% |
| BlackBerry | 7 | 0.00% |
| HPE | 6 | 0.00% |

Valores únicos: 20. Linhas fora do top: 0.

#### FLAG_STATUS

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| CONSUMADO | 227555 | 100.00% |

Valores únicos: 1. Linhas fora do top: 0.

#### FLAG_INTOLERANCIA

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| N | 226510 | 99.54% |
| X | 1022 | 0.45% |
| S | 23 | 0.01% |

Valores únicos: 3. Linhas fora do top: 0.

#### TIPO_INTOLERANCIA

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| Homofobia/Transfobia | 15 | 0.01% |
| Religioso | 5 | 0.00% |
| Origem | 2 | 0.00% |

Valores únicos: 3. Linhas fora do top: 0.

#### FLAG_BLOQUEIO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| S | 142735 | 62.73% |
| N | 70280 | 30.88% |

Valores únicos: 2. Linhas fora do top: 0.

#### FLAG_DESBLOQUEIO

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| N | 212366 | 93.33% |
| S | 649 | 0.29% |

Valores únicos: 2. Linhas fora do top: 0.

### Menções relacionadas a veículos

Busca textual sem acentos nas colunas de criminalidade/objetos. Termos se sobrepõem; contagens não devem ser somadas. Não constitui classificação definitiva.

| Termo | Linhas com ao menos uma menção | % das linhas |
| --- | --- | --- |
| interior de veiculo | 3971 | 1.75% |
| veiculo | 18503 | 8.13% |
| automovel | 0 | 0.00% |
| motocicleta | 0 | 0.00% |

#### Valores encontrados: interior de veiculo

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| DESCR_CONDUTA: Interior de Veículo | 3604 | 1.58% |
| DESCR_SUBTIPOLOCAL: Interior de Veículo Particular | 756 | 0.33% |
| DESCR_SUBTIPOLOCAL: Interior de Veículo de Carga | 129 | 0.06% |

Valores únicos: 3. Linhas fora do top: 0.

#### Valores encontrados: veiculo

| Valor | Contagem | % das linhas |
| --- | --- | --- |
| DESCR_CONDUTA: Veículo | 9773 | 4.29% |
| DESCR_CONDUTA: Interior de Veículo | 3604 | 1.58% |
| RUBRICA: Localização/Apreensão e Entrega de veículo | 2801 | 1.23% |
| RUBRICA: Localização/Apreensão de veículo | 931 | 0.41% |
| DESCR_SUBTIPOLOCAL: Veículo em movimento | 822 | 0.36% |
| DESCR_SUBTIPOLOCAL: Interior de Veículo Particular | 756 | 0.33% |
| RUBRICA: Entrega de veículo localizado/apreendido | 408 | 0.18% |
| RUBRICA: Adulteração de sinal identificador de veículo automotor (art. 311) | 179 | 0.08% |
| DESCR_SUBTIPOLOCAL: Interior de Veículo de Carga | 129 | 0.06% |
| RUBRICA: Lesão corporal culposa na direção de veículo automotor (Art. 303) | 69 | 0.03% |
| DESCR_SUBTIPOLOCAL: Concessionária de Veículos | 51 | 0.02% |
| RUBRICA: Homicídio culposo na direção de veículo automotor (Art. 302) | 5 | 0.00% |
| RUBRICA: Permitir direção de veículo automotor a pessoa não habilitada (Art. 310) | 5 | 0.00% |

Valores únicos: 13. Linhas fora do top: 0.

#### Valores encontrados: automovel

| Valor | Contagem | % das linhas |
| --- | --- | --- |

Valores únicos: 0. Linhas fora do top: 0.

#### Valores encontrados: motocicleta

| Valor | Contagem | % das linhas |
| --- | --- | --- |

Valores únicos: 0. Linhas fora do top: 0.

### Warnings

- 13447 pares completos com anomalias geográficas.
