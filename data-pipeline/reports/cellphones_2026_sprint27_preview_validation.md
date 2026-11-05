# Sprint 2.7 — validação do Preview Android

Estado em 04/11/2026: build concluído, auditoria aprovada e APK instalado no Redmi
às 09:16 BRT. Hash do APK instalado idêntico ao auditado; abertura confirmada pelo
Android. Dados do aplicativo preservados, sem concessão automática de permissões.
Teste físico standalone concluído pelo usuário em 04/11/2026, sem erro funcional
relatado. Publicação parada para revisão humana, sem distribuição externa.

## Gate de compatibilidade

Antes da submissão, o usuário confirmou que DEVICE, assessment e feedback
funcionaram no APK antigo contra backend/banco novos. Nenhum APK foi substituído
antes dessa confirmação.

## Artefato auditado

- EAS build: `6d043585-dc05-48b9-8c52-309e96ca011a`; única execução, sem retry.
- Perfil `preview`, distribuição interna, SDK 57, app 1.0.0 / versionCode 1.
- Package: `com.cuidadoai.app`; debuggable: false.
- SHA-256 APK: `71113f468bfbca55c648a7d3a613eb9e1f4a63166b2ac3ca22f90a111737cb22`.
- Tamanho: 107.863.384 bytes; 1.361 entradas auditadas.
- Certificado SHA-1: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`.
- Certificado e chave Maps correspondem ao par aprovado; chave não exibida.
- API incorporada: `https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app`.
- Bundle incorporado, fontes mobile inalteradas desde a submissão.
- Marcadores de guidance, motivos v2, taxonomy_version, comentário opcional e
  confirmação de feedback encontrados no bundle.
- Auditoria não encontrou conteúdo proibido; isso não substitui teste funcional.

Evidências e APK locais em `data-pipeline/local/alpha/sprint27-compatibility/`,
ignorados pelo Git. Os três testes de guardrails de publicação passaram.

## Validação física confirmada pelo usuário

O usuário confirmou o teste com USB desconectado e PC fora do fluxo:

- Abertura, mapa, localização DEVICE e assessment funcionaram.
- Guidance “Como se cuidar agora”, detalhes e privacidade funcionaram.
- “Dados insuficientes” apareceu em algumas categorias com a mensagem correta.
- Fechar e reabrir o aplicativo funcionou.
- Feedback Sim exibiu motivos positivos; Não exibiu motivos negativos.
- Os motivos mudaram corretamente conforme Sim/Não.
- Envio sem comentário e com comentário fictício funcionaram.
- A confirmação de envio apareceu corretamente.

Nenhum erro funcional foi relatado. A evidência funcional é a confirmação humana;
não foram coletadas coordenadas, conteúdo dos comentários ou logs do aparelho.
Isso não equivale a uma validação em todos os aparelhos ou condições de rede.

Risk Engine, snapshot, H3, Maps, escala, secrets e orçamento preservados.
Nenhum tester externo, commit ou novo build autorizado nesta etapa.
