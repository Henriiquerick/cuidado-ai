# Sprint 2.9.4 — Alpha APK Release Gate

## Gates locais

- Mobile: **102 testes aprovados**, incluindo Auth/deep-link, resend PKCE do SDK real com fetch artificial, cooldown, alertas e UX 2.9.3A.
- TypeScript e lint: aprovados.
- Expo Doctor: **20/20 checks aprovados**.
- Export Android local e gates de bundle/dependências de runtime: aprovados.
- Python/banco/infra: suites omitidas por não serem afetadas; nenhum novo teste remoto de Auth/envio nesta etapa.
- Warnings de teste: interpretação ESM de arquivos TS e texto artificial em View na fixture de disclosure; não são falhas de runtime comprovadas.

## Build autorizado

- EAS build ID: `271258d7-33f5-43ec-94ea-13a747972647`.
- SDK 58; versão 1.0.0, build 1; perfil Preview, distribuição interna, credenciais remotas existentes.
- Uma única submissão. Não autorizar retry automaticamente.
- Estado: **FINISHED**, APK auditado, instalado como atualização e aberto no Redmi. Hash instalado idêntico ao artefato; nenhum dado limpo e nenhuma permissão concedida automaticamente. Teste funcional humano pendente.
- SHA-256 APK: `d845a83d2c82158f4b948dde50f74fcba8e1f4748c8aa20021528d9a205952bb`.
- SHA-1 da assinatura: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`, igual à aprovada.
- R8: habilitado por config plugin `with-release-r8.cjs`, propriedade `android.enableMinifyInReleaseBuilds=true`; log final confirma `:app:minifyReleaseWithR8` e `BUILD SUCCESSFUL`.
- Manifest final: versão 1.0.0/build 1, package e scheme esperados, não debuggable, sem activity de development launcher; bundle embarcado.
- Auditoria de 1.420 entradas: Maps idêntico ao aprovado, URL Alpha e configuração pública Supabase corretas, fontes idênticas às submetidas. Não encontrados DSNs, chaves privilegiadas, JWT literal, email de enrollment, arquivos `.env`, dados SSP/Excel/Parquet ou metadados internos de risco.
- O prefixo literal `sb_secret_` pertence à verificação de tipos do SDK Supabase: a tabela de strings Hermes confirma somente esse prefixo, sem valor de chave. Nenhum código mobile foi alterado para resolver esse falso positivo. Senhas SMTP não foram fornecidas ao build; a auditoria não afirma detectar qualquer senha arbitrária por seu formato.

## Configurações preservadas e ajustes mínimos

Package `com.cuidadoai.app`, scheme `cuidadoai`, assinatura e Maps existentes, API HTTPS Alpha, UX 2.9.3A e regras de risco/feedback/guidance/alertas preservados. Nenhum backend, Cloud Run, banco, snapshot, SMTP ou limite alterado.

As duas variáveis públicas Supabase estavam ausentes no EAS Preview; foram adicionadas a partir da configuração local validada. Nenhuma credencial privilegiada ou SMTP enviada ao EAS. `.env.local` não modificado e continua excluído do archive.

Conta não confirmada tem caminho para reenvio explícito. SDK oficial gera PKCE e armazena verifier pelo adapter SecureStore existente; redirect exato. Cooldown local de 60s e limites do servidor mantidos. Não há envio automático ao abrir o app. Google oculto.

Falha no exchange oferece login por senha. Sem prova de confirmação remota, a mensagem é condicional (“Se o email já foi confirmado…”), evitando afirmar sucesso inexistente. Consulta manual e feedback permanecem independentes de identidade.

## Checklist físico após APK auditado e instalado

1. Desconectar USB; PC/Metro/API local fora do fluxo. Abrir, mapa, consulta manual, assessment, guidance, privacidade/voltar e Home preservada.
2. Conta: digitar o email/senha do usuário existente para obter estado de confirmação, ou usar a ação de reenvio com o email existente. O APK não contém o email nem a sessão criados no PC; não deve reconhecê-los automaticamente.
3. Reenviar confirmação no Redmi, respeitando limite de emails. Usar **o novo email**, abrir link no Redmi, confirmar abertura do app e sessão; se necessário, entrar com senha.
4. Profile artificial mínimo, preferences OFF por padrão, fechar/reabrir e restaurar sessão. Feedback.
5. Alertas: opt-in → notificações → foreground → background; verificar task e notificação somente com condição legítima ou fixture claramente identificada. Não fabricar faixas remotas.

## Riscos e pendências deferidas

### Hotfix de startup R8 (07/11/2026)

O teste físico revelou crash antes da Home. O `am start` anterior confirmou apenas a solicitação de abertura, não sobrevivência do processo; não constituía aprovação funcional.

- Causa confirmada por `dexdump`: `WorkDatabase_Impl`, `OverwritingInputMerger` e `ArrayCreatingInputMerger` presentes, sem construtor público sem argumentos no APK anterior. `javap` no AAR original WorkManager 2.9.1 do Maven Google confirma os três construtores antes da otimização.
- Cadeia: `react-native-maps 1.29.11` → `androidx.work:work-runtime 2.9.1` → Room runtime/ktx `2.5.0`. Inspeção do Gradle instalado do Maps, resolução Maven isolada com Gradle e metadados de versões do APK concordam. Não é uma dependência de `expo-background-task`/`expo-widgets` neste projeto. AsyncStorage tem caminho Room opcional, desativado por padrão aqui.
- Workaround: `expo-build-properties 58.0.12`, `extraProguardRules` com somente `-keep class * extends androidx.room.RoomDatabase { <init>(); }` e `-keep class * extends androidx.work.InputMerger { <init>(); }`. Prebuild local confirmou as regras resultantes e minificação `true`. Nenhuma versão existente atualizada; adicionado plugin e seu semver auxiliar.
- Referências: [reprodução e workaround Expo #51337](https://github.com/expo/expo/issues/51337), [#52173](https://github.com/expo/expo/issues/52173). A correção de widgets não cobre a cadeia Maps; o PR de background-task permanece aberto. Nenhum upgrade arbitrário aplicado.
- Gates: **104 testes**, typecheck, lint, Doctor **20/20**, export/bundle/runtime dependencies aprovados. Guard de regressão cobre construtores e R8 ativo. npm informou 12 vulnerabilidades moderadas; nenhum `audit fix` ou upgrade fora do escopo.
- Único build hotfix: `7f583605-e26d-44a2-a2bd-ba74e8c2e4ff`, **FINISHED**, `minifyReleaseWithR8` e `BUILD SUCCESSFUL` confirmados. SHA-256: `2c78d176939779d863f4cdab32d9f2c6a0e34c0bcb4722f0f1b584a3584ef7d5`.
- DEX pós-fix: os três construtores públicos sem argumentos estão presentes. WorkManager 2.9.1 e Room 2.5.0 preservados. Bundle JavaScript **byte a byte idêntico** ao anterior; package, assinatura SHA-1, Maps, API e configuração pública Auth preservados. APK release não debuggable, sem development launcher; auditoria de conteúdo aprovada.
- Atualização instalada no Redmi, sem limpar dados ou conceder permissões automaticamente; hash instalado confere. Após desbloqueio pelo usuário, **3/3 ciclos force-stop → cold launch passaram**: MainActivity retomada, processo vivo após 7s e buffer de crash do UID do app vazio em cada ciclo; zero ocorrências de `InitializationProvider`, `WorkDatabase` ou `FATAL EXCEPTION`. Logs brutos não foram salvos. Confirmação visual da Home e testes funcionais de Auth/mapa/alertas aguardam usuário. Não houve alteração de domínio, Auth, API ou infraestrutura.

Confirmação/callback real, RLS com sessão real, funcionamento de bibliotecas no APK R8 e background Redmi dependem do teste físico. Não confundir testes locais com aprovação de aparelho. Sem promessa de funcionamento contínuo de background; eventual falha de fabricante deve ser registrada sem invalidar automaticamente consulta manual.

Google OAuth, lifecycle profundo/múltiplos aparelhos, exclusão, templates finais, links expirados, SMTP definitivo, domínio, iOS e distribuição a testers ficam para depois. Sem nova feature, Cloud Build, segundo EAS Build, limpeza de dados ou commit automático.
