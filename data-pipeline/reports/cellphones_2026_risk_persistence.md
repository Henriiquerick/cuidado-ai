# Risk Serving v1 — persistência PostgreSQL

Sprint 2.1, carga no banco de desenvolvimento solicitado concluída em 22/10/2026. Contrato, índices, fórmulas, reasons e arquivos originais do Risk Engine preservados. Nenhuma API pública, alteração mobile ou configuração de Supabase remoto.

## Migrations aplicadas

1. [20261021000100_risk_persistence.sql](../../supabase/migrations/20261021000100_risk_persistence.sql): schema privado, tabelas, constraints, PK/FK, RLS e índice único de snapshot ativo.
2. [20261021000200_risk_snapshot_lifecycle.sql](../../supabase/migrations/20261021000200_risk_snapshot_lifecycle.sql): imutabilidade, finalização, completude no commit, ativação transacional e view interna.

Banco de desenvolvimento definitivo desta sprint: **`cuidado_ai_dev`**, PostgreSQL **17.11**, em **`localhost:5432`**, conforme solicitado. O banco foi criado, as duas migrations foram aplicadas e o snapshot foi carregado com as credenciais configuradas localmente pelo usuário. `RISK_DATABASE_URL` no ambiente do usuário agora aponta para `cuidado_ai_dev`; nenhuma credencial foi registrada no relatório ou no código.

A validação inicial de 21/10/2026 também utilizou `risk_serving_development` na instância isolada `127.0.0.1:55432`. Essa cópia anterior não foi apagada. A carga final usou uma cópia dos dois arquivos de serving em `data-pipeline/local/serving-import/<snapshot_id>/`, necessária pelas permissões da conta Windows que gerou o original. Os hashes da cópia e do original são idênticos; ambos permanecem ignorados pelo Git.

## Resultado do loader

Snapshot: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`.

| Verificação | Resultado |
| --- | --- |
| Validação antes da conexão | 1.475 linhas válidas |
| Primeira carga | loaded |
| Segunda carga | already_loaded |
| Repetição após parar/reiniciar a instância isolada inicial | already_loaded; o serviço em 5432 não precisou ser reiniciado |
| risk_snapshots | 1 snapshot |
| risk_cell_assessments | 1.475 células |
| Soma de sample_size | 87.493 eventos agregados |
| is_complete | true |
| is_active | false |
| Linhas na view ativa | 0, esperado enquanto não ativado |

O snapshot real foi carregado, conciliado e mantido **inativo para revisão humana**. Ativações e trocas de snapshot foram testadas somente em banco descartável com dados artificiais. A carga não substitui snapshot ativo e não apaga versões anteriores.

| Escopo | MEDIUM | LOW | Índices NULL |
| --- | --- | --- | --- |
| overall | 917 | 558 | 558 |
| theft | 482 | 993 | 993 |
| robbery | 517 | 958 | 958 |

Reasons foram preservados como JSONB, sem frases ou recálculo. A reconciliação compara todos os campos de cada assessment com o contrato de origem. Não foram armazenados BOs, coordenadas individuais, endereços, dados SSP brutos ou eventos individuais.

| Identidade | SHA-256 |
| --- | --- |
| Parquet de serving | d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989 |
| Conteúdo lógico de serving persistido | f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f |

## Testes e segurança

**102 testes passaram, sem skips**, com a suíte completa reexecutada em 22/10/2026 no PostgreSQL real de `localhost:5432`. Destes, 21 são novos: 5 validam bundles artificiais e 16 exercitam PostgreSQL. Os testes criaram seu próprio banco descartável, removido ao final; `cuidado_ai_dev` foi conferido depois e permaneceu com 1 snapshot completo/inativo e 1.475 células.

Cobertura inclui criação das tabelas, validação de manifest/hash, tipos/versões, índices e confidence em cada escopo, NULL, reasons JSON, duplicidade, FK, rollback no meio da inserção e na reconciliação, commit incompleto, idempotência, divergência de conteúdo/versionamento, imutabilidade, ativação separada, concorrência na carga/ativação, somente um ativo e ausência de grants para role não confiável.

Foi testada também a detecção de conteúdo alterado por um administrador que desabilitou temporariamente o trigger em banco de teste: cabeçalho idêntico não basta para passar a reconciliação. Isso não altera o fato de que administradores têm controle sobre DDL.

O schema privado tem RLS e nenhum grant para PUBLIC/roles mobile. As operações offline usam o proprietário das migrations no ambiente de desenvolvimento. Credenciais locais não são exibidas nem versionadas. Nenhuma service-role key foi usada. A view interna não foi exposta por endpoint.

Os hashes de todos os arquivos de código registrados no manifest original, do schema e do Parquet de serving foram conferidos e continuam iguais. `git diff --check` passou; diretório de banco e credenciais locais estão ignorados pelo Git.

Dependência direta instalada: `psycopg[binary]==3.3.6`, isolada em `requirements-persistence.txt`, com suas dependências transitivas. Nenhuma dependência foi adicionada ao Risk Engine.

## Operação e limites

[Documentação e comandos](../../docs/data/risk-persistence-v1.md). A ativação futura exige a operação explícita `activate SNAPSHOT_ID`, após revisão. O snapshot permanece um índice histórico experimental, não probabilidade de vitimização.

A compatibilidade PostgreSQL/Supabase foi preparada por migrations sem extensões específicas. A execução foi validada localmente em PostgreSQL 17.11; não houve validação em um projeto Supabase hospedado. Grants de um futuro serviço operacional com privilégio mínimo exigem configuração própria; não conceder as permissões do proprietário ao mobile.

Sem commit automático. Pronto para revisão humana.
