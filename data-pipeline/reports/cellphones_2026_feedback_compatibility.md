# Sprint 2.7 — compatibilidade de feedback e rollback pós-commit

> Atualização posterior à autorização: migração e backend publicados em 03/11/2026;
> novo Preview aguarda teste físico do APK antigo. Este documento conserva a
> evidência da preparação local; o estado operacional está no
> [relatório de publicação](cellphones_2026_sprint27_backend_release.md).

Estado: implementação/testes locais concluídos em 03/11/2026. Nenhuma migração
remota, Cloud Build, EAS Build, alteração de infraestrutura ou commit executado.
A revisão substitui a proposta anterior que rejeitava legacy e usava NOT VALID.

## Arquivos para revisão

- Migração revisada: `supabase/migrations/20261103000100_feedback_reason_taxonomy.sql`.
- Rollback operacional: `supabase/rollbacks/20261103000100_feedback_reason_taxonomy.sql`.
- Transporte: `contracts/feedback.v1.schema.json`.
- Validação: `data-pipeline/src/alpha_api/feedback.py` e `app.py`.
- Transporte do Preview: `mobile/src/experience/feedback.ts` e chamada do painel.
- Testes: `test_feedback_compatibility.py`, `test_feedback_database.py`,
  `test_feedback_reasons.py`, `mobile/tests/feedback.test.ts`.

## Regra de compatibilidade

| Entrada | Resultado |
| --- | --- |
| Legacy sem versão, com Sim ou Não | Aceita sem conversão; grava versão 1 |
| Código exclusivo v2 sem versão, par coerente | Aceita sem conversão; grava versão 2 |
| OTHER/null sem versão | Aceita; grava versão 1 (convenção para clientes antigos) |
| Versão explícita 1 | Aceita apenas legacy/OTHER/null, nas duas escolhas |
| Versão explícita 2 | Aceita apenas códigos v2 coerentes/OTHER/null |
| Desconhecido ou par v2 incoerente | HTTP 400 antes do writer; banco também rejeita |
| Versão explícita inválida, null, booleano, texto ou fora de 1/2 | Rejeita |

Legacy v1: NOT_UNDERSTOOD, INCORRECT_DATA, MORE_DETAILS, MAP_UNHELPFUL, USEFUL,
OTHER e null. Compatibilidade mantém inclusive os pares antigos incoerentes.

V2 Sim: EASY_TO_UNDERSTAND, GUIDANCE_USEFUL, MAP_HELPFUL, ENOUGH_DETAIL,
HELPED_DECISION, OTHER e null. V2 Não: DID_NOT_UNDERSTAND, DATA_SEEMS_WRONG,
WANTED_MORE_DETAIL, MAP_NOT_HELPFUL, GUIDANCE_NOT_USEFUL, OTHER e null.

O Preview emite sempre versão 2, inclusive escolhas compartilhadas. Não mostra nem
emite legacy exclusivo. O campo opcional não altera a autenticação nem distingue
identidade de aparelhos; apenas documenta a taxonomia. Sem campo, OTHER/null não
permitem identificar o cliente com certeza, portanto aplica-se a convenção v1.

## Histórico e constraints

A coluna `taxonomy_version` é adicionada nullable e sem default. Histórico fica
NULL, sem reclassificação ou alteração dos campos existentes. A função compatível
define a versão somente em novas inserções. O domínio contém todos os códigos.
O CHECK de coerência permite explicitamente legacy em qualquer escolha e impõe
coerência a v2. O CHECK da versão também é compatível com histórico NULL.
Todos são plenamente validados; nenhuma exceção NOT VALID é necessária.

A migração e o rollback não contêm UPDATE/DELETE de feedback. Não modificam
Risk Engine, snapshot, contratos de risco, H3 ou permissões do writer. A migração
deve ser executada em uma transação pelo runner. Ainda não está registrada no
bootstrap remoto. Não executar automaticamente nenhum script remoto nesta revisão.

## Prova de rollback após commits reais

Teste `test_post_commit_rollback_keeps_every_v1_v2_row_and_restores_exact_function`:

1. Cria banco e role exclusivos de teste em servidor estritamente localhost.
2. Insere e confirma 14 registros legacy (seis códigos e null × Sim/Não).
3. Aplica e confirma a migração compatível.
4. Insere/confirma quatro v2: positivo, negativo, OTHER e null, com comentário.
5. Outra conexão confirma as **18 linhas**, das quais quatro marcadas v2.
6. Executa o arquivo de rollback, com BEGIN/COMMIT explícitos.
7. Compara a definição SQL restaurada com a definição anterior: igualdade exata.
8. Compara ACL da função e cada linha completa antes/depois, incluindo IDs, datas,
   códigos, comentários e versão: **18 preservadas, zero perdidas/reclassificadas**.
9. Outra conexão confirma os dados após o commit do rollback.
10. Valida novamente todos os CHECKs; todos passam.
11. Envio legacy volta a funcionar pela função v1; v2 é recusado como no contrato
    anterior. Uma nova linha legacy é acrescentada sem modificar as 18 anteriores.

Role e banco artificiais são removidos no encerramento do teste. Nenhum feedback
real foi consultado ou alterado. A prova é local, não uma execução no Supabase.

O rollback mantém coluna e domínio ampliado, em vez de tentar reinstalar o CHECK
antigo que excluiria v2. Restaura exatamente a função anterior; não remove as
proteções de comentário. Inserções posteriores dessa função deixam versão NULL.
Não é uma migração reversa estrutural completa, mas uma reversão operacional sem
perda dos dados acumulados. Não recriar a coluna numa futura reativação; preparar
uma operação explícita para restaurar a função compatível. Preservar o ledger da
expansão e registrar o rollback como operação separada quando houver publicação.

## Simulações de compatibilidade

`test_old_apk_and_new_preview_through_new_http_backend_and_real_database` usa a
aplicação HTTP real, writer de teste que chama a função SQL sob role restrita e
PostgreSQL local real:

- **14 payloads do APK antigo** sem versão: HTTP 201, códigos preservados, versão 1.
- **14 payloads do Preview novo** com versão 2: HTTP 201, códigos preservados,
  comentário normalizado e versão 2, incluindo OTHER/null.
- Desconhecido, par v2 inválido e legacy declarado como v2: HTTP 400 e nenhuma linha.

Não é teste físico de APK nem smoke remoto. A matriz direta do banco cobre todos
os códigos com Sim/Não e versão ausente/1/2, além de versões inválidas. O teste
exercita também UPDATE sem mudança de dados artificiais para provar que linhas
legacy não ficaram incompatíveis, e inserção direta inválida para verificar CHECK.

## Resultado das suítes

- Python: **179 testes, OK, zero skips**.
- Mobile: **50 testes, 50 aprovados, zero skips**.
- TypeScript: aprovado. Lint: aprovado.
- Teste mobile garante que a função usada pelo painel produz somente v2 e bloqueia
  legacy mesmo quando um valor é fornecido fora dos tipos TypeScript.
- Testes existentes de guidance, faixas, H3, persistência e consultas preservados.
- Avisos existentes de Node MODULE_TYPELESS_PACKAGE_JSON e TestClient/HTTPX mantidos;
  nenhuma dependência nova ou upgrade para suprimi-los.

## Ordem proposta, ainda não autorizada para execução

1. Registrar/aplicar somente a migração compatível, em transação e com reconciliação
   do snapshot antes/depois; registrar hash no ledger existente sem alterar entradas antigas.
2. Validar banco remoto com payload legacy (simula backend antigo) e v2.
3. Publicar backend compatível; preservar escala, secrets, budget e políticas.
4. Validar payloads do APK antigo contra backend novo e manter teste físico como etapa distinta.
5. Validar novos códigos, versões, erros e ausência de conteúdo nos logs.
6. Somente então gerar/publicar Preview novo, instalar e testar standalone.

Em caso de rollback: retornar primeiro à imagem v1 enquanto banco ainda é
compatível; depois executar a reversão da função. APK antigo permanece funcional.
O feedback do Preview v2 fica indisponível no backend v1; consultas de risco não
mudam. A reversão não promete suporte v2 num backend antigo. Nenhum build/retry,
alteração remota ou distribuição será feito sem nova autorização humana.

UX, guidance, presentation policy, Risk Engine, H3, snapshot, Maps, contrato de
risco, Cloud Run scale, secrets e budget foram preservados nesta revisão.
