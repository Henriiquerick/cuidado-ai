# Risk Query HTTP API — Sprints 2.3 e 2.4

## Atualização vigente — Sprint 2.4

`GET /v1/risk/location` agora retorna exclusivamente [Mobile Risk Assessment v1](mobile-risk-assessment-v1.md), definido no [schema público](../../contracts/mobile-risk-assessment.v1.schema.json). O serviço Python e seu contrato interno continuam intactos. A projeção remove H3, IDs/versões internos e reasons; preserva status, índices/confidence, período e NULL. Acrescenta versão do contrato mobile e disclaimer obrigatório. Clientes experimentais do HTTP anterior precisam migrar; não há endpoint que retorne o DTO interno.

A política de status HTTP, validação de entrada, reader obrigatório, logs sem coordenadas, CORS explícito e health/readiness continuam conforme abaixo. Os testes HTTP validam o schema mobile, enquanto os testes do serviço continuam verificando reasons/versões internos. O benchmark compara o HTTP à **projeção** da resposta do serviço.

Loopback permanece o padrão. A única extensão de bind é `--dev-lan-host <IPv4 privado local>`, desabilitada por padrão e validada contra interfaces Ethernet/Wi-Fi ativas do Windows. Não aceita wildcard ou endereço público. Veja [execução LAN, firewall e Expo](../mobile/risk-integration-v1.md). Não há deployment público ou autenticação nesta fase.

## Registro da implementação original — Sprint 2.3

As seções abaixo documentam o estado original, preservado para rastreabilidade. As referências a DTO interno integral, ausência de modo LAN e ausência de mobile foram substituídas pela atualização acima. O [relatório original](../../data-pipeline/reports/cellphones_2026_risk_http_api.md) continua histórico.

Transporte HTTP local e somente leitura sobre o [Location Risk Query v1](location-risk-query-v1.md). O [schema existente](../../contracts/location-risk-query.v1.schema.json) permanece a fonte de verdade para respostas de domínio. Não há alterações no Risk Engine, índices, modelos, snapshot, semântica H3, migrations ou mobile.

## Execução e escopo

Implementação em [risk_http](../../data-pipeline/src/risk_http/), com `http.server` da biblioteca padrão do Python. Nenhuma dependência adicional. O servidor aceita conexões **somente em 127.0.0.1**, sem opção de bind público, sem autenticação de usuários, TLS ou deployment remoto. A [documentação Python](https://docs.python.org/3.12/library/http.server.html) delimita `http.server` a usos que não sejam produção; esta implementação serve à integração e validação interna local. Uma futura publicação exige revisar o transporte e os controles de acesso, preservando este serviço de domínio.

```powershell
$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
# Opcional: somente origins de desenvolvimento explicitamente autorizadas.
$env:RISK_HTTP_ALLOWED_ORIGINS = 'http://localhost:8081,http://localhost:19006'
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk_http/server.py --port 8080
```

Encerrar com Ctrl+C. O runtime lê apenas `RISK_READER_DATABASE_URL` para conexão, nunca `RISK_DATABASE_URL` ou DSN administrativo. A string deve nomear explicitamente `cuidado_ai_risk_reader`; owner ou usuário implícito são rejeitados antes de conectar. O adapter existente confirma novamente a identidade efetiva e os privilégios no PostgreSQL.

## Endpoint e contrato

```http
GET /v1/risk/location?lat=-23.559&lon=-46.615
```

Somente `lat` e `lon`, cada um exatamente uma vez. Ausência, vazio, duplicação, parâmetros adicionais (incluindo H3), booleanos textuais, números malformados, NaN e Infinity resultam em 400. Aceita decimal com sinal e notação científica. Limites globais inclusivos de latitude/longitude são validados pelo serviço canônico; não existe cópia da regra geográfica na camada HTTP. GET com corpo é rejeitado. Querystring limitada a 2.048 caracteres e valores numéricos a 64 caracteres.

A aplicação chama `assess_location`, que chama **location_to_serving_cell**: lat/lon → r9 → parent r8. A camada HTTP não importa H3, não recebe células calculadas pelo cliente e não escolhe snapshot. A função SQL restrita consulta somente o snapshot ativo. Não há SELECT genérico, recálculo de índices/reasons, escrita, carga ou ativação na API.

| Estado do domínio | HTTP | Corpo |
| --- | ---: | --- |
| ASSESSMENT_AVAILABLE | 200 | Location Risk Query v1 integral |
| ASSESSMENT_PARTIAL | 200 | Location Risk Query v1, preservando NULL |
| CELL_NOT_OBSERVED | 200 | Location Risk Query v1, metadados presentes e escopos NULL |
| INVALID_LOCATION | 400 | Location Risk Query v1, H3/metadados/escopos NULL |
| NO_ACTIVE_SNAPSHOT | 503 | Location Risk Query v1, H3 presente e metadados/escopos NULL |

`CELL_NOT_OBSERVED` é resultado normal e não significa área segura. Índices históricos não são probabilidades de vitimização. Confidence, reasons e versões atravessam o transporte sem recálculo, arredondamento ou novos campos de domínio.

Falha PostgreSQL retorna **503** com `{"error":{"code":"SERVICE_UNAVAILABLE"}}`; erro inesperado retorna **500** com `{"error":{"code":"INTERNAL_ERROR"}}`. São falhas de infraestrutura/processamento, fora do contrato de assessment, nunca convertidas em ausência de snapshot/célula. Respostas genéricas não incluem mensagens de exceção, SQL, DSNs, schemas, tabelas ou traceback. Rotas desconhecidas usam 404; métodos de escrita usam 405; origem bloqueada usa 403. OPTIONS existe apenas para preflight CORS, sem acessar o banco.

`h3_cell` permanece nesta fronteira **interna**, com semântica de parent r8. A decisão proposta para a futura fronteira pública/mobile é **não expô-lo por padrão**: retornar apenas os campos necessários à experiência, por um contrato público revisado. Isso reduz acoplamento à grade. O cliente continuará enviando coordenadas; não deve depender do ID H3 interno nem conhecer r9 intermediário. Esta sprint não cria nem modifica esse contrato público.

## Health e readiness

- `GET /health`: 200 `{"status":"ALIVE"}`. Não acessa o banco.
- `GET /ready`: 200 `{"status":"READY"}` se banco e snapshot ativo completo estiverem disponíveis; 503 `{"status":"NOT_READY"}` para falha PostgreSQL ou ausência de snapshot ativo.

Readiness usa uma localização sintética fixa `(0,0)` no mesmo serviço restrito. Não precisa que essa célula tenha assessment: a presença do cabeçalho do snapshot ativo é suficiente. Não retorna identificadores ou detalhes da conexão. Falha inesperada continua 500 genérico.

## Logs, CORS e segurança

Cada resposta recebe `X-Request-ID`, UUID gerado pelo servidor. IDs enviados pelo cliente não são copiados. Logs JSON têm exclusivamente:

```json
{"request_id":"<uuid>","status":"ASSESSMENT_AVAILABLE","duration_ms":34.0,"snapshot_id":"<snapshot-id>"}
```

Não há lat/lon, URL/querystring, IP, headers, credenciais, SQL ou traceback. O access log padrão do servidor foi desabilitado, inclusive em erros de parsing. `duration_ms` mede o processamento até os headers, sem garantir o tempo de entrega ao cliente; o benchmark roundtrip mede a leitura completa. Falha de transporte pode produzir `TRANSPORT_ERROR`, com duração NULL, sem endereço/exception text. Erros de domínio/processamento continuam identificáveis pelo status e request_id.

Todas as respostas usam `Cache-Control: no-store`, Content-Type JSON e `X-Content-Type-Options: nosniff`; não há cache da aplicação. Não publicar logs de terminais que tenham comandos com coordenadas reais. GET em proxies/ambientes futuros exigirá desabilitar querystrings também nos logs dessas camadas.

`RISK_HTTP_ALLOWED_ORIGINS` é uma lista separada por vírgulas, vazia por padrão. Só permite origins http(s) exatas, sem wildcard, credenciais ou paths. Origens não listadas são recusadas; não há `Access-Control-Allow-Credentials`. Preflight autoriza somente GET e o header Accept. Requisições locais sem Origin continuam permitidas. CORS não autentica clientes nem substitui autorização.

A conexão PostgreSQL é curta, uma por lookup, e sempre usa o adapter read-only existente. Não há pool ou cursor compartilhado entre threads. Socket e consulta têm timeouts de 5 segundos; conexão PostgreSQL também usa connect_timeout=5. Requests inválidos e health não abrem conexão. A role não possui DML ou ativação, mesmo se um cliente tentar desabilitar o padrão read-only. Não existem permissões ou migrations novas nesta sprint.

## Testes e benchmark

```powershell
$env:RISK_TEST_ADMIN_DSN = [Environment]::GetEnvironmentVariable('RISK_DATABASE_URL', 'User')
data-pipeline/.venv-spatial/Scripts/python.exe -m unittest discover -s data-pipeline/tests -v
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/scripts/benchmark_risk_http.py
```

O DSN administrativo é exclusivo dos testes de bancos descartáveis e da verificação de rejeição; não é lido pelo runtime HTTP ou benchmark. Os testes HTTP fazem requests reais no loopback com fixtures artificiais. Validam os cinco estados, contrato JSON, razões/versões, mapping de borda, validação de entrada, logs, CORS, health/readiness e ausência de rotas de escrita. Um checker restrito ao vocabulário do schema versionado valida os corpos nos testes, falhando se aparecer keyword não suportada; não é um validador JSON Schema genérico de produção.

O benchmark usa apenas o reader e o snapshot já ativo, abre porta efêmera local e encerra seu servidor ao final. Compara 100 chamadas por cenário: serviço com conexão DB reutilizada, serviço com nova conexão DB e roundtrip HTTP com nova conexão HTTP/DB. As duas últimas linhas são a comparação de transporte com o mesmo ciclo de conexão; a primeira evidencia o custo de abertura do banco. Os mesmos três pontos sintéticos se repetem e as respostas HTTP são comparadas integralmente com o serviço.

Resultados em `data-pipeline/data/processed/query/http_benchmark.json`, ignorado pelo Git, e [relatório Sprint 2.3](../../data-pipeline/reports/cellphones_2026_risk_http_api.md). Não interpretar localhost, banco aquecido e requests sequenciais como SLO de produção ou teste de capacidade concorrente.
