# Sprint 2.6 — provisionamento mínimo e deploy privado

**Atualização:** o build único e o deploy privado foram concluídos após aprovação.
Consulte o [relatório final de validação](cellphones_2026_alpha_private_deploy_validation.md).
O restante deste arquivo registra a preparação anterior, não o estado atual.

Estado em 30/10/2026: infraestrutura mínima e credenciais de runtime provisionadas;
build real e deploy ainda pendentes. Snapshot não ativado. Este relatório não
declara o backend remoto validado antes dos smoke tests.

## Recursos aplicados

- Service account `cuidado-ai-alpha-runtime@cuidado-ai.iam.gserviceaccount.com`.
- Artifact Registry `projects/cuidado-ai/locations/us-east4/repositories/alpha`.
- Secrets `cuidado-ai-alpha-reader-dsn`, `cuidado-ai-alpha-feedback-dsn` e
  `cuidado-ai-alpha-supabase-ca`, cada um com versão **1**, réplica em `us-east4`.
- Secret Accessor concedido à conta de runtime apenas nos três secrets.
- Roles PostgreSQL existentes habilitadas para LOGIN com senhas geradas em memória;
  nenhum privilégio de owner adicionado.
- Exclusão `cuidado-ai-alpha-request-metadata` no sink `_Default`, limitada aos
  request logs automáticos de `cuidado-ai-alpha`. `_Required` contém apenas logs
  de auditoria obrigatória e não foi alterado.

APIs habilitadas nesta etapa: `artifactregistry.googleapis.com`,
`iam.googleapis.com`, `run.googleapis.com`, `secretmanager.googleapis.com`.
APIs preexistentes, inclusive Maps, não foram alteradas/desabilitadas.

## Credenciais e lifecycle

Os dois logins foram testados via Session Pooler 5432, com `verify-full`, CA
aprovado e usernames completos. `current_user` e `session_user` confirmam as roles
esperadas, sem superuser, CREATEDB, CREATEROLE, REPLICATION, BYPASSRLS ou memberships.
Checks confirmam ausência de acesso direto às tabelas privadas.

Reader chamou a função de consulta e recebeu zero linhas, conforme snapshot
inativo. Writer executou a função com feedback artificial e a transação foi
explicitamente revertida. Senhas são transformadas em verificadores SCRAM no
cliente antes de alterar roles; valores de secrets transitam diretamente da
memória para o Secret Manager. Nenhum DSN/senha foi gravado em arquivo, argv ou
relatório. A DSN administrativa não foi enviada ao Google Cloud.

## Build e implantação pendentes

Não há Docker/Podman disponível localmente nem conta de build preexistente.
Foi solicitada autorização específica para Cloud Build temporário em `us-east4`
e conta exclusiva de build removida ao terminar, evitando conceder escrita no
registry à identidade de runtime. Nenhum desses recursos adicionais foi criado
enquanto essa resposta está pendente.

O contexto preparado possui 14 arquivos, 23.609 bytes, allowlist explícita de
runtime e hashes individuais. Cloud Build foi preparado com `--no-source` e
contexto inline, sem bucket de fonte/logs adicional, timeout 600 s e logs somente
no Cloud Logging. O build deverá executar uma auditoria dentro da imagem real,
comparando todos os arquivos `/app` por hash, UID não-root, ausência de secrets
no ambiente da imagem e importação do serviço/H3. Essa auditoria **ainda não foi
executada em container**.

O renderer mantém IAM, imagem por digest, 0–1 instância, 1 CPU, 512 MiB,
concorrência 8 e timeout 20 s. O script de deploy valida ausência de concessão
pública e os testes esperados: anônimo 401/403, `/health` 200, `/ready` 503 e POST
sintético 503 com `NO_ACTIVE_SNAPSHOT`. URL e digest ainda não disponíveis.

## Verificações locais

Dois testes novos passaram: conteúdo permitido do archive de build e auditoria
planejada; rejeição de versões ambíguas de secrets antes de ler valores.
`git diff --check` passou. Smoke HTTPS, inspeção da imagem real e verificação dos
logs efetivos após requisições permanecem pendentes.

## Custos

O budget preventivo de R$ 10/mês foi preservado; não bloqueia consumo. Foram
criadas três versões de secrets em uma localização e um registry ainda vazio.
Não há Cloud Run ativo ou instância mínima. Não foi apurado valor faturado em BRL.

Referências consultadas em 30/10/2026: [Secret Manager](https://cloud.google.com/secret-manager/pricing)
tem franquia de 6 versões/10.000 acessos por conta de faturamento;
[Artifact Registry](https://cloud.google.com/artifact-registry/pricing) tem franquia
de 0,5 GiB por conta; [Cloud Build](https://cloud.google.com/build/pricing) informa
US$ 0,006/min para e2-standard-2 e franquia promocional de 2.500 min/mês.
Disponibilidade dessas franquias depende do consumo agregado da conta; não é
garantia de custo zero. A configuração de build planejada limita execução a
10 minutos, sem pool privado ou máquina de alta capacidade.

Nenhum allUsers, Preview APK, tester, ativação, nova feature ou commit.
