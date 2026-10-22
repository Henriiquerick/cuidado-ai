# Location Query — alinhamento H3, Sprint 2.2.1

Auditoria executada em 22/10/2026, h3-py 4.5.0. Corrige exclusivamente o roteamento de localização para a chave já usada pelo Risk Serving. Os relatórios 1.4, 1.5 e 2.2 permanecem históricos; a conversão direta documentada na Sprint 2.2 foi substituída.

## Implementação canônica

[location_to_serving_cell(latitude, longitude)](../src/location_query/geography.py) valida a entrada e executa **lat/lon → H3 r9 → cell_to_parent(r9, 8)**. Service e CLI importam essa única implementação. A resposta preserva o formato/versão do contrato, com `h3_resolution=8`; `h3_cell` representa o parent lógico r8 derivado de r9.

O mobile futuro enviará latitude/longitude, sem calcular H3. APIs futuras deverão chamar o serviço canônico. Não há conversão direta r8 no código operacional nem fallback para outra célula quando o parent está ausente. A indexação direta sobrevive somente nas análises históricas, na comparação offline e nos testes que demonstram a divergência.

Não foram alterados o engine, modelos aprovados, fórmulas, índices, schemas de serving, snapshot, persistência, migrations ou mobile. Nenhuma dependência foi instalada.

## População e método

A auditoria leu os 116.178 eventos canônicos da capital e reaplicou **a mesma seleção da Sprint 1.4**, sem mudar suas regras: capital confirmada, criminal_risk_excluded=false, furto/roubo sem ambiguidade, um único par de coordenadas válidas e envelope local de plausibilidade. Exclusões: 17.837 por exclusão criminal, 9.442 sem localização válida, 103 com localizações válidas conflitantes e 9 fora do envelope. Restam **88.787 eventos espacialmente elegíveis**, de todos os anos presentes.

Cada evento contribui uma vez; registros de objetos e observações repetidas não multiplicam o peso. Para cada coordenada elegível, calculou-se r8 direto e a função canônica r9 → parent r8. Os IDs e conversões foram conciliados com os Parquets r8/r9 existentes, sem diferenças. Não foram regravados eventos, classificações ou histórico.

O percentual tem como denominador **eventos elegíveis**, não área territorial, população, coordenadas distintas nem consultas reais de usuários.

| População | Eventos | Divergências | Percentual |
| --- | ---: | ---: | ---: |
| Todos os anos espacialmente elegíveis | 88.787 | 6.440 | **7,253314%** |
| Ocorrência em 2026 | 87.494 | 6.345 | **7,251926%** |
| Furtos, todos os anos | 56.930 | 4.203 | 7,382751% |
| Roubos, todos os anos | 31.857 | 2.237 | 7,022005% |

O recorte de 2026 reproduz exatamente os 6.345 eventos divergentes da Sprint 1.5. A população completa ocupa 1.466 células diretas e 1.475 parents. Há 2.019 pares distintos de células divergentes, envolvendo 999 células diretas e 1.004 parents. Essas contagens são diagnósticos da indexação, não alteração do universo do snapshot.

## Impacto potencial no mesmo snapshot

Comparação offline das duas chaves contra as **mesmas avaliações congeladas** do snapshot `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`, referência janeiro–agosto de 2026. Os números abaixo contam posições de eventos divergentes; não representam tráfego real nem ganho preditivo. A população de 2026 da auditoria tem 87.494 eventos; o serving foi treinado com 87.493 após seu filtro adicional de disponibilidade por registro. Não foi refeita essa seleção nem o treino.

| Efeito potencial ao consultar parent em vez de direto | Todos os anos | Ocorrências 2026 |
| --- | ---: | ---: |
| Chave consultada diferente | 6.440 | 6.345 |
| Status de resposta diferente | 1.356 | 1.333 |
| Célula direta ausente no universo do snapshot | 16 | 16 |
| Parent ausente no universo do snapshot | 0 | 0 |
| Overall diferente, incluindo transição NULL ↔ valor | 6.236 | 6.143 |
| Theft diferente, incluindo transição NULL ↔ valor | 5.473 | 5.394 |
| Robbery diferente, incluindo transição NULL ↔ valor | 5.591 | 5.505 |
| Disponibilidade overall diferente | 603 | 595 |
| Disponibilidade theft diferente | 1.064 | 1.046 |
| Disponibilidade robbery diferente | 1.323 | 1.298 |

As linhas de impacto se sobrepõem; não devem ser somadas. Mudança de disponibilidade significa exatamente NULL ↔ índice presente. Uma mudança de chave pode manter o mesmo status ou índices NULL. Os valores associados a cada célula permanecem intactos: a correção seleciona a avaliação da célula semanticamente correta. Nem ausência de célula nem NULL significam segurança.

## Exemplos sintéticos e consulta local

O ponto comum reaproveita a referência fixa da Sprint 2.2. Os três pontos divergentes foram escolhidos em uma grade decimal sintética de passo 0,001°, sem copiar coordenadas SSP. Nenhuma coordenada individual da base é publicada.

| Latitude, longitude | r9 | r8 direto | r8 parent / efetivamente consultado |
| --- | --- | --- | --- |
| −23.5505, −46.6333 | 89a8100c02fffff | 88a8100c03fffff | 88a8100c03fffff |
| **−23.559, −46.615** | **89a8100c297ffff** | **88a8100c05fffff** | **88a8100c29fffff** |
| −23.558, −46.634 | 89a8100c0abffff | 88a8100c01fffff | 88a8100c0bfffff |
| −23.558, −46.624 | 89a8100c00bffff | 88a8100c05fffff | 88a8100c01fffff |

Consultas reais em `localhost:5432/cuidado_ai_dev`, com a role `cuidado_ai_risk_reader`, confirmaram o snapshot ativo acima para todos os exemplos:

| Ponto | Status | Overall | Theft | Robbery |
| --- | --- | ---: | ---: | ---: |
| −23.5505, −46.6333 | ASSESSMENT_AVAILABLE | 99,182116 | 98,236515 | 98,646035 |
| **−23.559, −46.615** | **ASSESSMENT_AVAILABLE** | **85,496183** | **76,244813** | **52,176015** |
| −23.558, −46.634 | ASSESSMENT_AVAILABLE | 97,764449 | 96,161826 | 96,711799 |
| −23.558, −46.624 | ASSESSMENT_AVAILABLE | 98,091603 | 95,746888 | 96,808511 |

Todos os escopos dos exemplos têm confidence MEDIUM. No ponto destacado, as três listas de reasons são vazias, preservadas do snapshot. Índices arredondados apenas nesta tabela; o DTO não arredonda ou recalcula os valores. **Não são probabilidades de vitimização.**

## Testes e integridade

**120 testes passaram, sem skips**, incluindo os testes PostgreSQL em bancos descartáveis. Cobertura adicional: ponto comum, três divergências fixas, determinismo, polos/antimeridiano, limites globais inclusivos, entradas inválidas, resolução final 8, igualdade exata ao parent do r9, serviço/CLI impedidos de pedir r8 direto e verificação estrutural da centralização. O teste PostgreSQL de borda coloca índices distintos em direct/parent, confirma o parent e prova que parent ausente não aciona fallback para direct.

A auditoria possui testes artificiais de denominador por evento, contagens de impacto, ausência de mutação e invariância à ordem. Os testes não incluem registros reais SSP.

Os 83 arquivos protegidos por hashes antes/depois (engine, persistência, migrations, mobile, schema de serving e artefatos do snapshot) permaneceram idênticos. Também foram conferidos os hashes das cinco entradas da auditoria antes/depois. Reconciliação PostgreSQL em sessão read-only confirmou as 1.475 células, conteúdo e metadados originais, snapshot completo/ativo e exatamente um ativo. Não houve operação de carga ou ativação nesta correção.

SHA-256 do conteúdo lógico de serving: `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f`.

## Reprodução e arquivos

```powershell
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/scripts/audit_location_h3.py --serving-dir CAMINHO_DO_SNAPSHOT

$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/location_query/cli.py -23.559 -46.615

$env:RISK_TEST_ADMIN_DSN = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
```

A auditoria aceita `--processed-dir` e grava `data/processed/query/h3_semantics_audit.json`, somente agregados e exemplos sintéticos, ignorado pelo Git. As respostas locais dos exemplos estão em `data/processed/query/h3_semantics_live_examples.json`, também ignorado. Nenhum dataset por evento foi produzido.

A correção resolve a consistência de indexação; não melhora precisão das coordenadas de origem, não comprova limites municipais nem converte contenção lógica H3 em contenção geométrica exata. Não houve integração mobile, alteração de modelo ou commit automático.
