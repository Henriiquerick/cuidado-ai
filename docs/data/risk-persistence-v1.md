# Risk Serving v1 — persistência PostgreSQL

Sprint 2.1. A fonte de verdade é o [contrato de serving](risk-serving-v1.md), com [schema v1](../../data-pipeline/schemas/risk-serving-v1.schema.json). A persistência recebe somente `risk_serving_snapshot.parquet` e `manifest.json`. Não lê Parquets analíticos, não ajusta o modelo, não recalcula índices, confidence ou reasons e não altera o mobile.

## Migrations

| Migration | Conteúdo |
| --- | --- |
| [20261021000100_risk_persistence.sql](../../supabase/migrations/20261021000100_risk_persistence.sql) | Schema privado, tabelas, PK/FK, constraints, índice de snapshot ativo e RLS. |
| [20261021000200_risk_snapshot_lifecycle.sql](../../supabase/migrations/20261021000200_risk_snapshot_lifecycle.sql) | Imutabilidade, completude, finalização, ativação transacional e view interna. |

SQL para PostgreSQL 14+, sem extensão Supabase, H3 ou PostGIS. Execução validada em PostgreSQL 17.11. Compatibilidade com Supabase é de SQL/segurança; nenhum projeto remoto foi configurado ou testado nesta sprint.

`risk_private.risk_snapshots` armazena identidade, versões do contrato/modelo/dataset/reasons, geração, referência, estado ativo e criação. Acrescenta `expected_cell_count`, `expected_sample_size`, `content_sha256`, `parquet_sha256` e `is_complete` para integridade da carga. Esses campos não alteram o contrato do modelo e não são expostos pela view de consumo.

`risk_private.risk_cell_assessments` contém somente a projeção por célula solicitada: snapshot_id, H3/resolução, três pares índice/confidence, evidências totais e reasons JSONB. Chave primária `(snapshot_id, h3_cell)` e FK com exclusão restrita. Os metadados comuns do contrato são normalizados no cabeçalho do snapshot, incluindo `reasons_version`.

## Invariantes no banco

- Resolução 8, formato H3 esperado, números finitos entre 0 e 100 ou NULL; NaN/Infinity são rejeitados pelo intervalo PostgreSQL. Validade completa do identificador H3 é conferida pelo loader Python, sem exigir extensão no banco.
- Cada escopo aceita somente LOW/NULL ou MEDIUM/índice presente. Zero não substitui indisponibilidade. HIGH é rejeitado.
- JSONB mantém exatamente os códigos recebidos, por escopo, com vocabulário e relação com indisponibilidade definidos no contrato. Não há geração de frases nem recálculo das razões.
- Contagens positivas e consistentes com a referência; timestamp após o fechamento da referência local UTC−03:00; versões reconhecidas.
- Metadados e `snapshot_id` são imutáveis. Assessments não aceitam UPDATE/DELETE, nem INSERT depois da finalização. Não há exclusão automática; TRUNCATE também é rejeitado no ciclo normal.
- Trigger de constraint diferida impede COMMIT de snapshot incompleto. Finalização e ativação conciliam quantidade de células e soma de sample_size com os valores esperados.
- Índice único parcial permite no máximo um `is_active=true`, inclusive sob concorrência. Ativações são serializadas por advisory lock transacional. A view nunca vê uma troca parcialmente aplicada.

O administrador/proprietário do banco pode desabilitar triggers ou alterar DDL; isso está fora da interface de carga. Não se promete proteção contra administradores. Mesmo após corrupção privilegiada, recarregar compara cada valor persistido com o conteúdo de serving, não apenas o hash guardado no cabeçalho.

## Loader e idempotência

[cli.py](../../data-pipeline/src/persistence/cli.py) oferece operações explícitas `validate`, `migrate`, `load` e `activate`.

`validate` lê cada arquivo uma vez, verifica SHA-256 do Parquet/schema, identidade do snapshot, versões/metadados uniformes, contagens e contrato. Também rejeita timestamp com frações que seriam truncadas na projeção JSON. Não precisa de conexão PostgreSQL. Não recalcula `model_version` a partir do código atual: o snapshot histórico pode ter sido gerado por outra versão legítima.

`load` valida antes de abrir a transação. Em conexão ociosa, inicia BEGIN, obtém lock de ingestão, insere cabeçalho inativo/incompleto, insere assessments, relê e compara todo o conteúdo, finaliza e força constraints diferidas antes do COMMIT. Exceções de SQL ou Python causam rollback integral. Não se aceita conexão já dentro de transação, evitando um savepoint ser confundido com commit completo.

Repetir o snapshot faz uma comparação de metadados, versões, hashes, quantidade e conteúdo das células. Conteúdo igual resulta em `already_loaded`, sem duplicação e sem mudar o estado ativo. Divergência resulta em erro; não há UPSERT que sobrescreva dados históricos. A comparação de conteúdo usa JSON canônico UTF-8, chaves ordenadas, indentação 2, sem NaN e newline final, com linhas ordenadas por H3. A integridade física do Parquet também faz parte da identidade persistida; recompressão divergente não é aceita como retry silencioso.

Manifest e hashes detectam inconsistência/corrupção, não autenticam a origem contra um atacante capaz de substituir ambos. A procedência do arquivo continua sendo responsabilidade do processo interno autorizado.

## Ativação e consulta

Carregar não ativa. Depois de validar e revisar:

```bash
python data-pipeline/src/persistence/cli.py activate SNAPSHOT_ID
```

A operação executa `risk_private.activate_snapshot(snapshot_id)` em transação. Primeiro exige snapshot completo e reconcilia contagens; depois desativa o anterior e ativa o escolhido atomicamente. Falha preserva o estado anterior. Reativar o mesmo snapshot é idempotente. Snapshots antigos e suas células são mantidos.

A [consulta interna parametrizada](../../data-pipeline/sql/persistence/active_assessment.sql) lê `risk_private.active_risk_cell_assessments` por `h3_cell`, retornando os 19 campos de serving mais `snapshot_id`. Não há endpoint, API pública nem associação com localização de usuários. Sem snapshot ativo, a view retorna zero linhas.

## Conexão e permissões

Instalar o transporte no ambiente Python do pipeline quando necessário:

```bash
python -m pip install -r data-pipeline/requirements-persistence.txt
```

`psycopg[binary]==3.3.6` é a única dependência direta adicional; suas dependências transitivas são instaladas pelo pip. O engine mantém seus requisitos anteriores. Definir `RISK_DATABASE_URL` localmente, sem senha no código, histórico de comandos compartilhado ou arquivos versionados. A CLI recebe somente o nome opcional da variável via `--connection-env`; nunca registra a string de conexão. Erros PostgreSQL mostram classe e SQLSTATE, sem detalhes que possam conter credenciais ou linhas.

```bash
python data-pipeline/src/persistence/cli.py validate CAMINHO_DO_SNAPSHOT
python data-pipeline/src/persistence/cli.py migrate
python data-pipeline/src/persistence/cli.py load CAMINHO_DO_SNAPSHOT
```

`migrate` é um bootstrap explícito e transacional de banco de desenvolvimento vazio. Não executa automaticamente durante load e falha se o schema já existir. Em um projeto Supabase futuro, usar seu runner de migrations versionadas, uma vez por arquivo, na ordem dos nomes. Não reaplicar o bootstrap sobre banco existente.

No ambiente local desta sprint, o destino configurado é `cuidado_ai_dev` em `localhost:5432`. As migrations já foram aplicadas e o snapshot real permanece inativo. `RISK_DATABASE_URL` foi salva no ambiente Windows do usuário apontando para esse banco. Abrir um novo terminal para herdar a variável; em um PowerShell já aberto, recarregá-la sem exibir seu conteúdo:

```powershell
$env:RISK_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'User')
```

O script [configure_risk_database.ps1](../../data-pipeline/scripts/configure_risk_database.ps1) é um auxiliar de configuração inicial: pede senha de forma oculta e testa a conexão ao banco administrativo `postgres` antes de salvar a variável. Não precisa ser executado novamente após a configuração do destino `cuidado_ai_dev`.

O schema `risk_private` não deve entrar nos schemas expostos pela Data API. Não há grants para PUBLIC, anon, authenticated ou service_role. Funções são SECURITY INVOKER, com search_path fixado; tabelas têm RLS habilitado sem políticas para usuários comuns. O fluxo offline atual usa a identidade proprietária das migrations, em banco de desenvolvimento. Não há login ou senha criados pelas migrations nem concessões para consumidores mobile. Grants de operação com privilégio mínimo para um futuro serviço devem ser definidos separadamente, sem conceder DDL, DML ou ativação ao mobile.

A view permanece privada: não conceder acesso a roles de API por simples conveniência. O contrato anterior de apresentação mobile não é usado pela persistência. Nunca inserir service-role credentials no aplicativo.

## Ambiente local isolado e testes

[local_postgres.py](../../data-pipeline/scripts/local_postgres.py) usa binários já instalados; não baixa servidor nem altera o serviço existente. Cria cluster em `data-pipeline/local/risk-postgres/`, com senha aleatória, autenticação SCRAM e escuta somente em 127.0.0.1:55432. Credenciais e logs permanecem nessa pasta ignorada; não publicar seu conteúdo. Não há autostart do sistema.

```bash
python data-pipeline/scripts/local_postgres.py init --pg-bin CAMINHO_DOS_BINARIOS_POSTGRES
python data-pipeline/scripts/local_postgres.py start
python data-pipeline/scripts/local_postgres.py run -- python data-pipeline/src/persistence/cli.py migrate
python data-pipeline/scripts/local_postgres.py run -- python data-pipeline/src/persistence/cli.py load CAMINHO_DO_SNAPSHOT
python data-pipeline/scripts/local_postgres.py run -- python -m unittest discover -s data-pipeline/tests -v
python data-pipeline/scripts/local_postgres.py stop
```

`init` executa uma única vez. `run` injeta as variáveis somente no subprocesso, sem exibir segredos. O banco de desenvolvimento é `risk_serving_development`; os testes criam um banco descartável separado com nome aleatório `risk_persistence_test_*`, aplicam migrations e removem somente esse banco ao concluir. O usuário de teste precisa de CREATE DATABASE e CREATE ROLE em servidor de desenvolvimento. Não apontar testes para produção.

Alternativamente, definir `RISK_TEST_ADMIN_DSN` para um servidor local de teste. Sem essa variável, a suíte informa explicitamente que os testes PostgreSQL foram pulados; testes de arquivo não simulam garantias de transação do banco.

Referências: [constraints e índices parciais PostgreSQL](https://www.postgresql.org/docs/current/indexes-partial.html), [RLS e comportamento padrão de negação](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [transações Psycopg](https://www.psycopg.org/psycopg3/docs/basic/transactions.html) e [segurança de schemas/grants na Data API Supabase](https://supabase.com/docs/guides/api/securing-your-api).
