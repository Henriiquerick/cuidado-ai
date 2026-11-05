# Sprint 2.8.1 — Preview Android para teste físico

Em 04/11/2026, após aprovação humana, foi submetido o único EAS Preview
autorizado: `39e6636c-54f8-4796-a3b3-b13b30a22564`.

Estado: build concluído, APK auditado e instalado como atualização no Redmi em
05/11/2026 às 00:15 BRT. Abertura confirmada. Parado para teste físico humano.

## Auditoria e instalação

- Uma execução EAS, concluída em 04/11/2026 às 15:44 BRT; sem retry.
- Package `com.cuidadoai.app`, SDK 57, versão 1.0.0 / code 1, perfil Preview.
- SHA-1: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`.
- APK SHA-256: `83e897dff36f8fabd586243e90d30f537fb501e91d72faece01aa173df3cfc0f`.
- 107.887.724 bytes, 1.361 entradas auditadas.
- Release não debuggable, bundle incorporado, sem atividades development launcher/menu.
- Configuração nativa Maps comparada sem expor a chave; assinatura corresponde
  ao par aprovado. Nenhuma chave Maps no bundle JavaScript.
- URL Alpha preservada: `https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app`.
- Auditoria não encontrou DSNs, credenciais administrativas, secrets indevidos,
  dados SSP, Parquets ou metadados internos proibidos.
- Hashes dos fontes conferem com a submissão; marcadores do novo controle de mapa,
  guidance e feedback presentes no bundle.
- Atualização com `adb install -r`, sem desinstalação, limpeza de dados ou concessão
  automática de permissões. Hash instalado idêntico ao APK auditado.
- MainActivity aberta com status OK. Nenhuma coordenada, screenshot ou log do
  aparelho coletado. Aprovação funcional depende do teste humano abaixo.

## Escopo e verificações locais

- Mudanças mobile de sessão volátil, navegação e câmera da Sprint 2.8.1.
- Package `com.cuidadoai.app`, SDK 57, perfil `preview`, assinatura remota existente.
- Configuração Maps, URL HTTPS Alpha, dependências e perfil preservados.
- 67 testes mobile passaram novamente; TypeScript e lint passaram.
- Nenhum Cloud Build, deploy de backend, alteração de banco, secrets ou budget.
- Sem mudanças no Risk Engine, H3, snapshot, taxonomia, guidance ou presentation policy.
- A submissão registra hashes dos fontes e bloqueia uma segunda tentativa automática.
- Instalação condicionada à auditoria do APK, exclusivamente como atualização com
  `adb install -r`, sem limpar dados nem conceder permissões automaticamente.
- Sem distribuição externa ou commit. Após instalação, parar para teste humano.

Evidências sanitizadas locais ignoradas pelo Git:
`data-pipeline/local/alpha/sprint281-map-navigation/`.

## Teste físico esperado após instalação

Com USB desconectado e PC/Metro/API local fora do fluxo: consultar DEVICE,
verificar zoom e marcador, explorar mapa com pan/pinch/zoom, retornar ao ponto
consultado e confirmar que mover câmera não altera assessment. Abrir Privacidade
e retornar para conferir resultado/câmera/detalhes/feedback preservados; testar nova
consulta, cancelamento e feedback. Não enviar coordenadas nem dados pessoais.
