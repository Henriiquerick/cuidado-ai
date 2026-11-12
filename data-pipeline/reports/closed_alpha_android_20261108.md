# Closed Alpha Android — 08/11/2026

- Build: `ca8f1a6e-9d2e-4ed3-8fd2-31c3e3fbf79d` — uma única submissão autorizada, sem retry automático.
- App **1.0.0**, Android **versionCode 2** (anterior: 1), versionamento local explícito. Profile `preview`, ambiente `preview`, APK/internal distribution; sem developmentClient.
- Versões instaladas: Expo **58.0.23**, React Native **0.88.1**, Expo Router **58.0.30**. Nenhuma dependência atualizada nesta execução.
- Gates: **104 testes**, TypeScript, lint, Expo Doctor **20/20**, export Android, bundle audit e runtime dependency gate aprovados. `decode-uri-component` ausente do lock/runtime.
- Hotfix R8 preservado: construtores de subclasses RoomDatabase/InputMerger mantidos por regras específicas; minificação ativa. O APK hotfix anterior passou 3/3 cold launches no Redmi e teve os três construtores confirmados no DEX. Fontes atuais idênticas às daquele hotfix, exceto versionCode/appVersionSource.
- Ambiente EAS comparado em memória: API HTTPS Alpha, projeto Supabase, publishable key e presença da configuração Maps corretos; nomes de credenciais administrativas ausentes. Nenhum valor secreto publicado.
- Package `com.cuidadoai.app`, scheme `cuidadoai`, assinatura e configuração Maps preservados.
- Estado: **FINISHED**, download e auditoria final aprovados. R8 e `BUILD SUCCESSFUL` confirmados nos logs do build.
- [Página EAS](https://expo.dev/accounts/xucacodevs-team/projects/cuidadoai/builds/ca8f1a6e-9d2e-4ed3-8fd2-31c3e3fbf79d) · [APK instalável](https://expo.dev/artifacts/eas/3KvT-nHmTWLK87gZMyCr41yX5z_VPKl0fdvwNB5th04.apk).
- SHA-256: `0d32d9ff0396ed57497c52a940ae98ad1333fa830127bd854a05061474f71c0a`.
- Tamanho: **106.120.200 bytes (101,2 MiB)**. Cópia local ignorada pelo Git: `data-pipeline/local/alpha/closed-alpha-20261108/cuidado-ai-closed-alpha-1.0.0-2.apk`.
- Assinatura SHA-1: `8F:CE:90:7E:ED:B5:01:6C:33:08:23:11:36:17:AB:88:B3:BB:F2:38`, idêntica à aprovada. Package/scheme preservados; manifest confirma **1.0.0 / 2**, não debuggable e sem activity de development launcher. Bundle embarcado: standalone, sem Metro.
- DEX final confirma construtores públicos sem argumentos de `WorkDatabase_Impl`, `OverwritingInputMerger` e `ArrayCreatingInputMerger`, com WorkManager 2.9.1/Room 2.5.0 preservados.
- Auditoria de **1.420 entradas** aprovada: bundle JavaScript byte a byte idêntico ao aprovado; API, Maps e configuração pública Supabase conferem. Nenhum DSN, chave privilegiada, JWT literal, arquivo de ambiente, dados SSP/Excel/Parquet ou metadados internos de risco encontrado. A igualdade do bundle preserva a evidência anterior de ausência do email de enrollment e valores de autenticação do usuário.

## Limites da liberação

Entrega somente para revisão humana; sem envio a testers, novos usuários/enrollments, mudanças em Supabase/SMTP/Cloud Run ou commit. Não houve instalação automática deste novo APK.

Testes locais e startup anterior não substituem validação física completa de Auth, profile/preferences, mapa e alertas/background do novo APK. As últimas evidências não registram aprovação humana desses fluxos completos. Enrollment continua fechado; fornecer o APK não autoriza novos usuários. As dependências tinham 12 avisos moderados no último install; nenhum upgrade fora do escopo foi realizado.

A auditoria verifica arquivos, padrões de credenciais, configuração e igualdade do bundle aprovado; não comprova por formato a ausência de qualquer senha arbitrária desconhecida. O literal `sb_secret_` é usado pelo SDK Supabase para validar tipos de chave, sem conter uma chave secreta.
