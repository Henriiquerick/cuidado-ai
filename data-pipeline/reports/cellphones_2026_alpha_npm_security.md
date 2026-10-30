# Revisão npm — Alpha 2026-10-23

Auditoria atual: **11 avisos**, 6 moderate e 5 high. Não foram reproduzidos os 24 históricos. Nenhum audit fix --force ou upgrade de SDK foi executado.

| Pacote | Severidade | Direta? | Contexto inicial | Fix reportado |
|---|---|---|---|---|
| expo | high | sim | Agrega vulnerabilidades do CLI | Expo 44, major rejeitado |
| @expo/cli | high | não | Desenvolvimento/build | Expo 44, major rejeitado |
| @expo/code-signing-certificates | high | não | Assinatura no toolchain | Expo 44, major rejeitado |
| node-forge | high | não | Verificação RSA no toolchain; avaliar inputs de assinatura | Expo 44, major rejeitado |
| zod | high | não | Validação no toolchain: consumo de memória por coleções excessivas | Expo 44, major rejeitado |
| expo-router | moderate | sim | Runtime, parsing de links | Router 58, major fora do escopo |
| query-string | moderate | não | Runtime via Router | Router 58, major |
| decode-uri-component | moderate | não | DoS por percent-encoded malformado; avaliar bundle | Router 58, major |
| @expo/config-plugins | moderate | não | Geração nativa/build | fix disponível |
| xcode | moderate | não | Toolchain iOS | fix disponível |
| uuid | moderate | não | Transitiva de ferramenta, bounds check em variantes com buffer | fix disponível |

Dry-run de npm audit fix inspecionado: propõe patches Expo/Router SDK 57, mas também xcode 3→4, zod 3→4 e emite ERESOLVE overriding peer dependency. Não foi aplicado sem validar essas mudanças. A sugestão automática de Expo 44 não é uma migração aceitável.

Triagem inicial, não aceite de risco nem prova de ausência de exploração. Revisão de paths incluídos no APK, patches compatíveis e retestes permanecem gates do release. Advisories e dry-run completos estão na pasta local ignorada. Npm pode classificar ferramentas como dependências de produção sem que sejam executadas no aplicativo: distinguir categoria do pacote de alcance real no bundle.
