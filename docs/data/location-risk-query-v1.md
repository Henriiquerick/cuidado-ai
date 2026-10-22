# Location Risk Query v1 — Sprints 2.2 e 2.2.1

Serviço Python interno, somente leitura, entre localização e [Risk Serving v1](risk-serving-v1.md) persistido. O [contrato de resposta](../../contracts/location-risk-query.v1.schema.json) é independente do contrato de apresentação mobile. A consulta não recalcula índices, confidence ou reasons. Os índices históricos não representam probabilidade de vitimização; indisponibilidade nunca significa segurança.

## Entrada e resolução

`assess_location(latitude, longitude, reader)` recebe dois números reais finitos, latitude entre −90 e 90 e longitude entre −180 e 180, inclusive. Booleanos, strings numéricas, NULL, NaN e infinitos são inválidos. Fora do Brasil não é coordenada globalmente inválida: a consulta pode resultar em célula não observada.

A conversão operacional usa exclusivamente [location_to_serving_cell(latitude, longitude)](../../data-pipeline/src/location_query/geography.py), com h3 4.5.0 já instalado:

```python
r9 = h3.latlng_to_cell(latitude, longitude, 9)
r8_parent = h3.cell_to_parent(r9, 8)
```

`h3_cell` no contrato representa esse **parent lógico r8 obtido através da resolução intermediária r9**; `h3_resolution` continua 8. A correção 2.2.1 substitui a conversão direta utilizada na Sprint 2.2, alinhando a chave consultada à semântica do serving. Não é fallback por suporte: o parent é sempre a única célula consultada. Nem mesmo um parent ausente permite consultar o r8 direto como alternativa.

Service e CLI importam a mesma função canônica; não mantêm implementações próprias. Futuras APIs deverão reutilizá-la. O mobile enviará latitude/longitude, sem calcular H3 localmente. Nenhum consumidor operacional deve chamar `latlng_to_cell(..., 8)`. Comparações diretas permanecem apenas nas análises históricas, auditoria offline e testes de regressão.

Somente o identificador H3 é enviado ao banco. Coordenadas não são persistidas, incluídas no DTO ou registradas em logs. O serviço não aceita resolução, snapshot ou SQL fornecidos pelo chamador. Não muda o formato ou versão do contrato externo, o Risk Engine, índices, modelos, persistência ou snapshot.

A hierarquia lógica não promete contenção geométrica perfeita entre polígonos de diferentes resoluções. Essa propriedade continua relevante para mapas/geofencing futuros; o erro de roteamento operacional desta sprint foi corrigido. A [auditoria 2.2.1](../../data-pipeline/reports/cellphones_2026_location_h3_semantics.md) quantifica as divergências e preserva os relatórios anteriores como históricos.

## Estados e resposta

| Estado | Semântica |
| --- | --- |
| `INVALID_LOCATION` | Entrada inválida; nenhuma consulta ao banco. H3, metadados de snapshot e escopos são NULL. |
| `NO_ACTIVE_SNAPSHOT` | Localização válida, sem snapshot ativo completo. H3 e resolução presentes; metadados de snapshot e escopos NULL. |
| `CELL_NOT_OBSERVED` | Existe snapshot ativo, mas a célula não está no seu universo. H3 e metadados presentes; escopos NULL. |
| `ASSESSMENT_PARTIAL` | Célula observada; pelo menos um dos três índices é NULL, inclusive quando os três são NULL. Cada escopo preserva seu índice, confidence e reasons. |
| `ASSESSMENT_AVAILABLE` | Os três índices estão presentes. Zero é um índice disponível. |

Como esta versão não recebe categoria solicitada, o estado considera os três escopos. Para avaliar um escopo isolado, observar seu `index`; não inferir que todos estão disponíveis porque o overall está disponível.

Todos os campos do DTO são obrigatórios. `contract_version=1.0.0` identifica esta resposta; `serving_contract_version=1.0.0` e `reasons_version=1.0.0` preservam os contratos de origem quando existe snapshot. Incluem-se `snapshot_id`, `h3_cell`, `h3_resolution`, `reference_start`, `reference_end`, `status`, `model_version`, `data_version` e os objetos `overall`, `theft`, `robbery`, cada um com `index`, `confidence`, `reasons`.

Uma categoria presente usa LOW/NULL ou MEDIUM/índice, como no serving. Categorias inexistentes por falta de célula/snapshot são objetos NULL, não avaliações LOW inventadas. Reasons são copiados sem recálculo. Não há sample_size, dias, meses, fórmulas, SQL, coordenadas, eventos ou campos SSP na resposta. Não há frases de interface, probabilidade ou classificação de segurança.

Falhas de conexão, permissão ou invariantes não viram `NO_ACTIVE_SNAPSHOT` ou `CELL_NOT_OBSERVED`. Exceções inesperadas propagam. A CLI informa classe e SQLSTATE de erros PostgreSQL, sem DSN, senha ou detalhes de linhas.

## Persistência e privilégios

A nova [migration 20261022000100](../../supabase/migrations/20261022000100_location_risk_query.sql) adiciona o schema isolado `risk_query` e a função `lookup_active_cell(text)`. As duas migrations da Sprint 2.1 permanecem intactas. A operação SQL é uma única instrução: snapshot ativo/completo à esquerda, assessment filtrado por célula à direita. Zero linhas significa nenhum snapshot ativo; cabeçalho com célula NULL significa célula não observada. Uma troca concorrente não mistura cabeçalho de um snapshot com assessment de outro.

`cuidado_ai_risk_reader` recebe somente USAGE em `risk_query` e EXECUTE nessa função, além de CONNECT no banco local durante provisionamento. Não recebe USAGE em `risk_private`, SELECT nas tabelas/view privadas, INSERT/UPDATE/DELETE, DDL, finalização ou ativação. Não pertence a outras roles e não tem SUPERUSER, CREATEDB, CREATEROLE, REPLICATION ou BYPASSRLS. A migration cria a role NOLOGIN; provisionamento local separado habilita LOGIN com senha aleatória.

A função é SQL STABLE, SECURITY DEFINER, de projeção fixa e sem SQL dinâmico, com `search_path=pg_catalog,pg_temp` e referências qualificadas. Permanece sob o proprietário das migrations; esse privilégio está encapsulado na função, não na conexão do serviço. EXECUTE de PUBLIC é revogado na mesma transação. Não conceder acesso ao schema a anon, authenticated, mobile ou Data API. O desenho segue a [orientação oficial para SECURITY DEFINER](https://www.postgresql.org/docs/17/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY).

O adapter exige login e current_user da role dedicada, rejeitando conexão proprietária mesmo após SET ROLE. Cada busca usa autocommit e leitura somente, com timeout de conexão e statement de 5 segundos, evitando manter uma transação antiga durante troca de snapshot. O padrão read-only é defesa adicional; os grants continuam impedindo escrita mesmo se o cliente desabilitar esse padrão. Catálogos e permissões padrão de conexão/temporários do PostgreSQL não constituem acesso a dados da aplicação.

Credenciais locais ficam em `RISK_READER_DATABASE_URL`, no ambiente Windows do usuário. Não são gravadas no repositório nem usadas pelo mobile. `RISK_DATABASE_URL` continua exclusiva das operações administrativas. O serviço não abre Parquets nem importa o Risk Engine.

## Execução local

Provisionamento explícito, uma vez, com a conexão administrativa já configurada:

```powershell
$env:RISK_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/scripts/setup_location_query.py
```

O auxiliar é restrito ao PostgreSQL local `cuidado_ai_dev`, aplica somente a migration nova em uma transação e salva uma credencial aleatória no ambiente Windows. Reexecutar não reaplica schema existente, não troca senha e não ativa snapshots. Em outros ambientes, aplicar a migration pelo runner versionado e provisionar o login via gestão de segredos; esse auxiliar não é mecanismo de deploy remoto.

Consulta, somente com a identidade operacional:

```powershell
$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/location_query/cli.py -23.5505 -46.6333
```

Não registrar coordenadas de usuários na linha de comando de produção; a CLI é demonstração local com ponto fixo de teste. Integrações futuras devem chamar o serviço em memória e definir sua própria política de logs. Não existe endpoint nesta sprint.

## Performance, manutenção e testes

Os índices existentes são suficientes: PK `(snapshot_id,h3_cell)` nos assessments e índice único parcial `risk_snapshots_one_active`. Na base carregada, estatísticas ausentes inicialmente fizeram o planejador escolher uma varredura das 1.475 células. `ANALYZE` nas duas tabelas corrigiu as estimativas, sem mudar conteúdo. O plano final usa busca na PK com ambas as chaves. O cabeçalho de snapshot, com uma única linha, usa Seq Scan de custo mínimo. Não há novo índice redundante nem cache.

Após cargas relevantes, conferir estatísticas/autovacuum com a identidade administrativa. O serviço não executa manutenção. A [consulta de diagnóstico](../../data-pipeline/sql/query/explain_active_cell.sql) e o benchmark permitem verificar planos novamente com crescimento e retenção de snapshots.

```powershell
$env:RISK_TEST_ADMIN_DSN = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/scripts/benchmark_location_query.py
```

Testes de integração exigem os DSNs de administrador e reader, criam bancos `risk_query_test_<uuid>` e removem somente esses bancos descartáveis. Não alteram os snapshots de `cuidado_ai_dev` nem a senha do reader. Sem configuração, são explicitamente pulados. Dados de teste são artificiais. O benchmark requer também a conexão administrativa para selecionar uma amostra determinística por H3 e inspecionar o plano; todas as medições do serviço usam o reader. Mede conexão separadamente e não faz ativação.

O benchmark confere a projeção de todas as células contra a persistência, mede 100 células × 10 repetições, e salva somente evidências agregadas e a resposta do ponto fixo em `data-pipeline/data/processed/query/validation.json`, ignorado pelo Git. Os resultados e limites da medição estão no [relatório Sprint 2.2](../../data-pipeline/reports/cellphones_2026_location_risk_query.md).
