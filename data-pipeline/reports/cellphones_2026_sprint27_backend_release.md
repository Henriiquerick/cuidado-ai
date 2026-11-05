# Sprint 2.7 — backend compatível publicado; APK antigo validado

Migração e backend publicados na ordem autorizada. O usuário confirmou no APK
antigo: **DEVICE, assessment e feedback funcionaram**. Após essa confirmação,
o único Preview autorizado foi gerado, auditado e instalado no Redmi. O teste físico
do novo APK foi confirmado pelo usuário em 04/11/2026, sem erro funcional relatado.
Nenhum tester externo incluído; sem commit. Parado para revisão humana.
Ver [validação do Preview](cellphones_2026_sprint27_preview_validation.md).

## Migração e preservação

Aplicada em transação às 20:29 BRT:
`20261103000100_feedback_reason_taxonomy.sql`.

SHA-256 registrado no ledger:
`5546966e17b69f5ea42fa55a81a01f4708d9d7403739b1a824a08f1e2c095161`.

O histórico anterior de migrações foi validado por hashes antes da aplicação.
Somente essa migração foi adicionada. Snapshot reconciliado antes, depois e após
commit, comparando todos os campos com o bundle aprovado:

- Snapshot: `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`.
- Completo, ativo e único: **1.475 células distintas; soma sample_size 87.493**.
- Contract/reasons version: `1.0.0`.
- Model: `risk-serving-model-1.0.0+a0bf84380d0fb4e714d98c227f9345f4c8fe3ca1cd1b8cfb063c6be221704296`.
- Data: `sha256:aca2e85955b46b5cc988a7905f535981d898a90b8d49375cbd9f3dc9b1567390`.
- Content hash: `f040369c53ecee927095696854b219ad6be18bb611cd9a614c3b080d4254136f`.
- Parquet hash: `d901bc4f4386398e6a3f458b583e5d488fcca68ebd029abe2dc18db770ac3989`.

Havia **um feedback existente** antes da migração. Seus campos foram comparados
por hashes calculados no banco, sem salvar conteúdo/IDs individuais nas evidências.
O registro permaneceu idêntico; a nova coluna ficou NULL, sem backfill. Todos os
CHECKs estão validados e permitem legacy explicitamente. Nenhum feedback existente
foi UPDATE/DELETE/reclassificado. A checagem foi repetida após os testes artificiais.

## Banco remoto antes do build

Validação feita com o login dedicado `cuidado_ai_feedback_writer`, usando o secret
existente versão 1, SSL verify-full e CA local oficial. Não foram ampliados grants.

- 14 combinações legacy aceitas: seis códigos e null, com Sim e Não.
- 14 combinações v2 aceitas: seis motivos de cada escolha e null.
- Quatro inválidos rejeitados: positivo/negativo incoerentes, código desconhecido
  e legacy declarado como v2.
- Códigos, helpful, taxonomy_version e comentário artificial normalizado reconciliados.
- **28 linhas artificiais removidas; zero restantes**. Exclusão limitada à versão
  sintética única desta execução, cuja inexistência foi verificada antes dos inserts.

Diagnóstico resolvido: a conexão administrativa não podia executar SET ROLE para
o writer, apesar de informar membership. As duas tentativas nessa etapa foram
revertidas; não ampliamos privilégios. Usamos então o login writer real já aprovado.

## Build e publicação

- Única execução Cloud Build: `bd1de452-c549-493b-805e-4122c288250b` — **SUCCESS**.
- Região us-east4; E2_STANDARD_2; timeout 600 s; duração aproximada 23,83 s.
- Sem retry de build. Antes dele, uma leitura REST do faturamento retornou 403;
  a leitura pela CLI existente funcionou, sem criação de build ou habilitação de
  API adicional nessa tentativa.
- Conta temporária exclusiva e grants de Artifact Registry/logging removidos;
  ausência reconfirmada após propagação do IAM.
- Imagem auditada: 15 arquivos de contexto, UID 10001, conteúdo /app com hashes
  exatos; sem dados SSP, Parquets, loaders administrativos, mobile, .env ou DSNs.
- Source SHA-256: `d0b7014415761174be15c6567904bbab676056c21efe8b45ddb1e9f6e285574b`.
- Digest publicado:
  `us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:850510e68b095bbcc7556bad0ebdf691b7af52e3951fe88141d135788122bb0e`.
- Revisão: `cuidado-ai-alpha-00003-xgp`, pronta e recebendo 100% do tráfego.
- URL: https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app

O spec completo do container foi comparado: somente a imagem mudou. Conta runtime,
env/secret references, volumes, recursos, concorrência e timeout permaneceram iguais.
Anotações da revisão mudaram somente para registrar cliente `gcloud`/`590.0.1`.
Guardrails confirmados: min 0, max 1, CPU 1, memória 512 MiB, concorrência 8,
timeout 20 s. IAM do serviço/projeto e política de logs permaneceram iguais; o
acesso público já aprovado foi preservado, sem novos grants de invocação.

Os três secrets continuam na versão 1 e com as mesmas políticas. Orçamento de
R$ 10 e seus parâmetros foram reconfirmados antes/depois, sem alteração. O alerta
não é teto de gastos. Não foi apurado custo monetário consolidado; não se afirma
custo zero. Nenhum recurso adicional, aumento de escala ou upgrade foi criado.

Ressalva: stdout da auditoria do Cloud Build não apareceu na consulta de logs.
Foram verificados o comando exato da auditoria registrado na execução, sucesso das
três etapas e resultado por digest. Não houve nova build para recuperar stdout.

## Smoke remoto e privacidade

| Consulta | Resultado | Roundtrip observado |
| --- | --- | --- |
| GET /health | 200 / ALIVE | 430,09 ms |
| GET /ready | 200 / READY | 547,73 ms |
| POST /v1/risk/location, ponto sintético aprovado | 200 / ASSESSMENT_AVAILABLE | 256,35 ms |

Resposta de risco integralmente igual ao baseline, incluindo contrato, período e
disclaimer. Overall **85,49618320610686**, theft **76,2448132780083**, robbery
**52,176015473887816**, todos MEDIUM. Índices não representam probabilidade.
Tempo do handler de risco no log: 65,13 ms. Medições pontuais, não SLA de produção.

HTTP feedback: **14 legacy e 14 v2 retornaram 201/RECEIVED**; quatro inválidos
retornaram 400/INVALID_FEEDBACK. Conteúdo sintético conferido no banco; **28 linhas
artificiais removidas, zero restantes**. Snapshot e feedback existente intactos.

35 logs dos request IDs artificiais verificados. Somente request_id, endpoint,
status e duration_ms. Nenhum body, coordenada, comentário, header ou DSN nos logs
verificados. Zero logs automáticos de request retidos na janela consultada. Não
foram coletados logs do aparelho ou localização do usuário.

## Testes e próximos passos

- Suíte Python reexecutada: **181 testes OK**, incluindo registro da migração,
  compatibilidade, rollback pós-commit e guard contra segunda submissão de build.
- Mobile: última execução **50 testes OK**, TypeScript e lint aprovados; código
  mobile não mudou nesta publicação.
- Rollback preparado preservado e não executado. Em falha, não reverter
  automaticamente: primeiro backend v1 e depois função SQL, conforme autorização.

Agora o usuário deve testar no APK antigo, sem atualização: consulta DEVICE,
assessment e envio de feedback com um motivo antigo. Sem compartilhar coordenadas.
Só após sua confirmação será iniciado o único EAS Preview Build autorizado para
a Sprint 2.7, seguido de auditoria do APK, instalação e teste standalone novo.

Evidências operacionais ignoradas pelo Git: `data-pipeline/local/alpha/sprint27-compatibility/`.
Executor por etapas: `scripts/alpha/publish_feedback_compatibility.py`. As evidências
da Sprint 2.6 permanecem preservadas; os scripts antigos que fixam revisão 00002
não devem ser usados como verificadores do estado atual.
