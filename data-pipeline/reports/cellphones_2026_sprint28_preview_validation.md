# Sprint 2.8 — Preview Android para revisão física

Revisão física posterior: o usuário aprovou a evolução da identidade visual, mas
relatou reset ao retornar de Privacidade e necessidade de melhorar a interação do
mapa. Esses pontos motivaram a [correção local 2.8.1](cellphones_2026_map_navigation_polish.md),
ainda sem novo build. O registro de instalação abaixo é histórico.

Em 04/11/2026, após aprovação humana da implementação local, foi submetido o único
EAS Preview Build autorizado: `64b9e287-e5eb-4123-b04c-f192ccd38bf6`.

Estado: build concluído, APK auditado e instalado como atualização no Redmi em
04/11/2026 às 14:17 BRT. Abertura confirmada pelo Android. **Parado para revisão
humana física**, sem distribuição externa.

## Auditoria e instalação

- EAS concluído em 04/11/2026 às 13:06 BRT; uma execução, sem retry.
- Package `com.cuidadoai.app`, SDK 57, perfil Preview, versão 1.0.0 / code 1.
- Assinatura SHA-1: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`.
- APK SHA-256: `fb395a7274baf22eaf4e92565c2f501a9521d534098d01f2cb558029954848bd`.
- Tamanho 107.876.776 bytes; 1.361 entradas auditadas.
- Release não debuggable, bundle incorporado e atividades de development launcher/menu ausentes.
- Chave nativa restrita do Maps comparada em memória com a configuração aprovada,
  sem expor seu valor; nenhuma chave Maps no bundle JavaScript.
- URL incorporada: `https://cuidado-ai-alpha-jjns2nicgq-uk.a.run.app`.
- Verificação não encontrou DSNs, chaves privadas, arquivos de credenciais, dados
  SSP, Parquets ou metadados internos proibidos. Configuração e fontes mobile
  conferidas por hashes, inalteradas desde a submissão.
- Marcadores da identidade 2.8, feedback progressivo e guidance encontrados no bundle.
- Instalação com `adb install -r`, sem limpar dados ou conceder permissões.
- Hash do APK instalado idêntico ao auditado; MainActivity abriu com status OK.

Abertura técnica não equivale à aprovação da experiência visual. Aguardando revisão
do usuário no aparelho; nenhum screenshot, coordenada ou log de localização coletado.

## Limites preservados

- Somente fontes mobile da Sprint 2.8, SDK 57, package `com.cuidadoai.app`.
- Perfil `preview`, distribuição interna, APK release, credenciais remotas existentes.
- `app.json`, `eas.json`, dependências, plugin Maps, domínio mobile e configuração
  de exclusão do arquivo EAS conferidos sem alterações contra HEAD.
- Backend, API, Supabase, Cloud Run, Risk Engine, snapshot, H3, taxonomia e guidance
  permanecem inalterados; nenhum Cloud Build ou deploy.
- Bloqueio local impede segunda submissão; quatro testes de guardrails passaram.
- Nenhum tester externo ou commit. Atualização concluída sem desinstalar, limpar
  dados ou conceder permissões automaticamente.

Evidências locais ignoradas pelo Git em
`data-pipeline/local/alpha/sprint28-visual-identity/`.
