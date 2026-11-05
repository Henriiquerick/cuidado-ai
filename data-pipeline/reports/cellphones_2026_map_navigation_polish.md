# Sprint 2.8.1 — Map & Navigation Polish

Estado em 04/11/2026: implementação local e validações concluídas. **Parado para
revisão humana antes de EAS Preview.** O APK instalado continua sendo o da 2.8.

## Diagnóstico e correção

A Home usava estado local, um Slot sem retenção de pilha e cleanup que cancelava
a consulta quando desmontava. Privacidade retornava por link à Home. A experiência
agora pertence a um provider de sessão acima do Stack; o retorno usa back quando
possível. Detalhes, feedback, assessment e último ponto não dependem da montagem
da Home. Não há nova chamada DEVICE/API no retorno.

O mapa tinha centralização imediata via região, sem câmera de sessão. Agora permite
pan/zoom/rotação, guarda apenas a última câmera em memória e centraliza consultas
DEVICE em zoom 17.5 com 450 ms de animação (sem animação se reduzir movimento).
Recenter restaura o marcador/zoom de consulta; explorar não altera os dados.

Loading preserva o último resultado completo com aviso; nova resposta substitui
ponto e assessment atomicamente. Erro/cancelamento identifica explicitamente o
resultado anterior. Uma nova resposta sem suporte não reutiliza índices antigos.

Funcionamento exato e parâmetros em [Sessão e mapa v1](../../docs/product/session-map-v1.md).

## Arquivos desta correção

- Sessão: `experience/session.ts`, `session-provider.tsx`, `feedback-session.ts`.
- Transporte de feedback extraído sem mudança de contrato: `feedback-client.ts`.
- Câmera: `experience/map-camera.ts`; controles acessíveis: `components/map-controls.tsx`.
- Integração: `app/_layout.tsx`, `app/index.tsx`, `app/privacy.tsx`,
  `components/region-map.tsx`, `components/feedback-panel.tsx`.
- Testes: `session.test.ts`, atualizações de `experience`, `feedback`, `risk` e `ui-render`.

## Testes e evidências

- **67 testes mobile aprovados**, zero falhas/skips.
- **183 testes Python existentes aprovados**, zero falhas/skips, em PostgreSQL
  estritamente local e banco base temporário isolado, removido ao concluir.
- TypeScript estrito, lint e `git diff --check` aprovados.
- Exportação JS Android local e `test:bundle` aprovados; sem credenciais de banco
  ou metadados internos. Nenhum APK gerado, nenhum EAS/Cloud Build.
- Casos artificiais: retorno de Privacidade/Detalhes com remontagem de assinantes,
  chamadas DEVICE/API contadas, preservação de feedback/câmera, pan/zoom sem troca
  de assessment/marcador, recenter, nova consulta atômica, erro/cancelamento,
  resposta atrasada, câmera atrasada/inválida, resposta sem registros, sessão
  nova vazia, payload v2 sem coordenadas e labels de acessibilidade.

Warnings existentes: Node MODULE_TYPELESS_PACKAGE_JSON, depreciação Starlette/httpx
e avisos Git LF/CRLF. Sem dependências adicionadas ou upgrades.

## Privacidade e preservação

Uma consulta e uma câmera atuais apenas em memória; nenhum histórico de posições.
Nenhuma persistência de localização, coordenadas em logs, URL de rota ou feedback.
Os textos de privacidade continuam semanticamente verdadeiros e **não foram
alterados nesta correção**. Nenhum tracking ou nova aquisição automática.

Backend, API, infraestrutura, Risk Engine, H3, snapshot, scores, taxonomia, catálogo
e regras de guidance, thresholds, tokens visuais, secrets e budget preservados.
Nenhuma distribuição externa ou commit.

## Revisão física pendente

Os testes de sessão não executam um navegador nativo Android; a suavidade de
pan/zoom, a escala real no Redmi, o retorno nativo da pilha e TalkBack ainda
precisam ser confirmados num próximo Preview explicitamente autorizado.
