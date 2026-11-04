> Atualização em 03/11/2026: o pedido da Sprint 2.7 confirma a validação humana do Preview 2.6 no Redmi standalone, sem Metro, API local ou PC, incluindo DEVICE, mapa, assessment, detalhes, privacidade e feedback. As pendências de teste físico abaixo descrevem o estado anterior a essa confirmação. A nova UX 2.7 ainda depende de outro Preview e revisão.

# Sprint 2.6 ? Alpha com coment?rio e Preview standalone

Estado em 31/10/2026: **backend atualizado, validado privadamente e reaberto; Preview atualizado em compila??o.** Instala??o e teste f?sico standalone pendentes. Nenhum tester inclu?do e nenhum commit autom?tico.

## Build adicional e implanta??o

O usu?rio autorizou uma ?nica execu??o adicional do Cloud Build exclusivamente para a altera??o j? testada de feedback. Execu??o `2963f4c5-6113-4ed9-952d-1c346c231636`: SUCCESS, E2_STANDARD_2, timeout 600 s, aproximadamente 26,90 s. Sem retry. Conta tempor?ria e grants de Artifact Registry/logging removidos e aus?ncia reconfirmada.

- Revis?o: `cuidado-ai-alpha-00002-4nh`.
- Imagem: `us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:523abb61bdf555903110b080d7952618c2a70a574a9ef3f6dcc426754c9909ca`.
- Contexto: 15 arquivos, 25.069 bytes; somente runtime permitido.
- Imagem auditada: UID 10001, hashes exatos dos arquivos de aplica??o, quatro rotas e aus?ncia de credenciais embutidas, dados SSP, loaders, mobile ou arquivos anal?ticos.
- **Ressalva de evid?ncia:** o stdout do build n?o foi recuperado do Cloud Logging. A auditoria foi comprovada pelo comando exato revisado registrado na execu??o, SUCCESS/exit code 0 nas tr?s etapas e resultado por digest. A expans?o literal `$$` ? `$` do Cloud Build foi considerada explicitamente. N?o foi feito outro build para obter logs.

A implanta??o ocorreu com IAM privado. Todo o spec do container/servi?o foi comparado antes/depois, permitindo somente a troca de imagem. Escala preservada: regi?o us-east4; min 0, max 1; CPU 1; 512 MiB; concorr?ncia 8; timeout 20 s. Mesma service account runtime e secrets reader/writer/CA na vers?o 1. Nenhum privil?gio de projeto para runtime; nenhum acesso direto a tabelas pelos logins operacionais.

## Snapshot e baseline

Snapshot `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2` continua completo e ?nico ativo. Reconcilia??o integral: **1.475 c?lulas distintas e 87.493 eventos agregados**, todos os campos, hashes e vers?es iguais ao bundle aprovado.

Risk Engine, ?ndices, H3 r9 ? parent r8, presentation policy e conte?do do snapshot n?o foram alterados. A proje??o mobile e os reasons/metadados internos coincidiram exatamente com o baseline. Vers?es completas permanecem no [relat?rio de ativa??o](cellphones_2026_alpha_activation.md).

## IAM e smoke p?blico

Ap?s validar o coment?rio remotamente com IAM, foi concedido somente `allUsers` / `roles/run.invoker` ao servi?o `cuidado-ai-alpha`. IAM de projeto, revis?o, escala, secrets e logging permaneceram iguais durante essa abertura. Invoker IAM check continua habilitado; a permiss?o p?blica ? expl?cita no servi?o.

URL: https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app

| Chamada sem IAM | Resultado | Roundtrip observado |
|---|---|---:|
| GET /health | 200 ALIVE | 386.46 ms |
| GET /ready | 200 READY | 401.44 ms |
| POST /v1/risk/location | 200 ASSESSMENT_AVAILABLE | 248.6 ms |

Somente o ponto sint?tico autorizado `(-23.559, -46.615)` foi utilizado no smoke.

| Escopo | ?ndice exato | Confidence |
|---|---:|---|
| Overall | 85.49618320610686 | MEDIUM |
| Theft | 76.2448132780083 | MEDIUM |
| Robbery | 52.176015473887816 | MEDIUM |

Contrato 1.0.0; refer?ncia 01/01/2026?31/08/2026; disclaimer preservado. ?ndices representam concentra??o hist?rica relativa, n?o probabilidade de vitimiza??o.

Invent?rio exato de rotas: GET /health, GET /ready, POST /v1/risk/location e POST /v1/feedback. Probes de docs/openapi/admin/debug/migrations/activate/load/sql/secrets retornaram 404. GET de localiza??o retorna 405. N?o h? rota administrativa ou SQL arbitr?rio.

## Coment?rio opcional

Migra??o aditiva `20261031000100_feedback_comment.sql` aplicada; registros anteriores preservados. Campo somente em `feedback_private.product_feedback`, sem v?nculo com localiza??o, H3, snapshot, pessoa ou aparelho.

Normaliza??o NFKC + trim; ausente/null/vazio resulta em NULL; limite de 500 caracteres. Backend e fun??o PostgreSQL rejeitam HTML/entidades, padr?es de contatos, coordenadas/IDs e apresenta??es pessoais/nomes compostos. Erros nunca refletem o texto. Body m?ximo de 2.048 bytes e rate limit existente preservados.

**Limita??o:** regras determin?sticas n?o identificam todo nome ou informa??o pessoal amb?gua/ofuscada e podem gerar falsos positivos. N?o constituem anonimiza??o infal?vel. A tela orienta a n?o incluir dados pessoais. [Contrato e limites](../../docs/data/feedback-v1.md).

Valida??o privada e p?blica:

- Sim/N?o, coment?rio v?lido, vazio e com 500 caracteres: 201 RECEIVED.
- Excesso, HTML, booleano/motivo inv?lido e identificador extra: 400 INVALID_FEEDBACK.
- Quatro registros artificiais em cada rodada remota, conferidos e removidos; zero remanescentes.
- Coment?rio em mem?ria no app, sem AsyncStorage/hist?rico; limpo ap?s envio.

## Logs e lat?ncia

Nove logs de feedback privado e doze de smoke p?blico conferidos: somente request_id, endpoint, status e duration_ms. Nenhum body, coordenada, coment?rio, header sens?vel, DSN ou IP expl?cito. Exclus?o de request metadata preservada; zero logs autom?ticos de request retidos nas janelas verificadas. Isso n?o afirma aus?ncia de processamento interno de metadados pelo provedor.

O primeiro smoke da revis?o anterior observou in?cio por AUTOSCALING e primeira chamada de 5,58 s. O smoke atual ocorreu ap?s valida??o privada, portanto n?o ? uma medi??o de cold start. Min instances permanece 0. A experi?ncia da primeira abertura no aparelho ainda deve ser observada, sem ampliar capacidade.

## Preview Android

Build atualizado: `5cada279-044f-45f0-bb76-0204259677aa` ? [EAS](https://expo.dev/accounts/xucacodevs-team/projects/cuidadoai/builds/5cada279-044f-45f0-bb76-0204259677aa).

SDK 57; perfil preview/internal/APK, sem developmentClient, ambiente HTTPS Alpha via vari?vel EAS. Development preservado. Secret Maps reutilizado sem revelar/alterar valor. Arquivo de envio exclui .env, credentials, keystore, dados, loaders e relat?rios do pipeline.

O Preview anterior `897c3245-61be-4166-b484-88fc7cf7c8c5` ? obsoleto, sem coment?rio e n?o foi instalado. N?o usar seu link/artefato para validar esta entrega.

Package esperado: `com.cuidadoai.app`. SHA-1 aprovado do Development: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`. Auditoria do APK atualizado, compara??o do certificado/chave nativa e instala??o ainda pendentes. A API administrativa de chaves Google n?o foi habilitada; nenhum ajuste Maps foi feito.

## Testes e dispositivo

- 172 testes Python passaram, incluindo PostgreSQL local, migra??o incremental, privacidade, IAM e auditoria de execu??o.
- 39 testes mobile passaram; typecheck e lint passaram.
- Warnings existentes: Node MODULE_TYPELESS_PACKAGE_JSON; Starlette depreca o adaptador HTTPX atual. Nenhuma depend?ncia adicionada apenas para eliminar warnings.
- Avisos npm anteriores permanecem na [triagem](cellphones_2026_alpha_npm_security.md); sem upgrade for?ado/SDK 58.
- Redmi detectado autorizado no ADB. N?o foram coletados serial, coordenadas ou logs do aparelho.
- Na checagem anterior ? instala??o, nenhum listener Metro/API local foi encontrado nas portas configuradas.
- Teste f?sico de onboarding/mapa/DEVICE/assessment completo e parcial/detalhes/feedback/privacidade/reabertura sem cabo ou PC: **pendente**. Testes automatizados n?o substituem esse resultado.

## Recursos e custos

Um Cloud Build adicional autorizado e um Preview atualizado EAS, sem retries. Nova imagem/revis?o no servi?o existente, mesma escala, mesmos secrets e Supabase Free. Conta tempor?ria removida. Nenhum LB, dom?nio, VPC connector, Cloud SQL, banco adicional ou min instance.

Or?amento preventivo R$ 10/m?s e destinat?rios padr?o preservados; n?o ? um teto de cobran?a. Nenhuma API Google nova, upgrade ou aumento de capacidade. Consumo monet?rio consolidado do build/chamadas ainda n?o observado; n?o se afirma custo faturado zero.

Evid?ncias sanitizadas em `data-pipeline/local/alpha/feedback-comment-v1/` e arquivos de valida??o atuais em `data-pipeline/local/alpha/`, ignorados pelo Git. Ap?s teste f?sico, parar para revis?o antes de distribuir a qualquer tester.
