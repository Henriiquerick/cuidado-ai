# Integração mobile experimental — Sprint 2.4

Esta fundação conecta a tela React Native ao PostgreSQL local por meio da API read-only existente. Não há mapa, notificações, localização em background, autenticação, cloud ou deployment público.

## Backend em loopback ou LAN explícita

Na raiz do repositório, em PowerShell:

```powershell
$env:RISK_READER_DATABASE_URL = [Environment]::GetEnvironmentVariable('RISK_READER_DATABASE_URL', 'User')
# Para Expo Web, origins exatas; clientes nativos não dependem de CORS.
$env:RISK_HTTP_ALLOWED_ORIGINS = 'http://localhost:8081,http://127.0.0.1:8081'
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk_http/server.py --port 8080
```

Sem outras opções, o bind é somente `127.0.0.1`. Para aparelho na mesma rede, escolha conscientemente o IPv4 privado da interface local:

```powershell
# Substitua <IP_LOCAL> pelo IPv4 da interface Ethernet/Wi-Fi ativa.
data-pipeline/.venv-spatial/Scripts/python.exe data-pipeline/src/risk_http/server.py --port 8080 --dev-lan-host <IP_LOCAL>
```

A validação LAN atual suporta Windows: enumera interfaces ativas via .NET, permite Ethernet/Wi-Fi, exige endereço IPv4 RFC1918 atribuído à máquina. Rejeita wildcard, loopback explícito, IP público, link-local, hostname, IPv6, interface indisponível e falha de inventário. Em outros sistemas, LAN falha explicitamente; loopback continua disponível. Interfaces virtuais Ethernet podem existir: a verificação técnica não decide se a rede é confiável. Escolha uma rede privada de desenvolvimento. O processo falha se o endereço deixar de estar disponível antes do bind. Não existe fallback para `0.0.0.0`.

O servidor é de desenvolvimento, sem autenticação/TLS; LAN permite acesso de outros hosts que o firewall autorizar. Não exponha por port forwarding, túnel público ou rede compartilhada não confiável. Para encerrar, Ctrl+C no terminal que executa a API. CORS não é autenticação e não impede requests nativos.

### Windows Firewall

Não foi alterado automaticamente. No ambiente validado, Ethernet 5 estava no perfil **Público**. Requests pela própria máquina funcionaram, mas isso não demonstra acesso de outro aparelho. Somente se a rede for confiável, configure seu perfil como Privado e autorize uma regra temporária, restrita à porta, interface/endereço e sub-rede local. Exemplo para terminal administrativo, após substituir os placeholders:

```powershell
New-NetFirewallRule -DisplayName 'Cuidado Ai API DEV' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8080 -LocalAddress <IP_LOCAL> -RemoteAddress LocalSubnet -Profile Private
# Remover a regra ao terminar o desenvolvimento:
Remove-NetFirewallRule -DisplayName 'Cuidado Ai API DEV'
```

Não desabilite o firewall nem libere o perfil Público como solução automática. Isolamento de clientes Wi-Fi/VPN também pode impedir o acesso. Confira `/health` e `/ready` a partir do aparelho; falha de rede não é ausência de ocorrências.

## Expo e configuração

```powershell
cd mobile
Copy-Item .env.example .env.local
# Edite EXPO_PUBLIC_RISK_API_URL para http://<IP_LOCAL>:8080.
# As coordenadas DEV do exemplo são sintéticas, não dados SSP nem localização do usuário.
npm.cmd start
```

`.env.local` é ignorado pelo Git. Nunca coloque credenciais nele: `EXPO_PUBLIC_*` é incorporado ao bundle e visível ao cliente. O runtime só lê estaticamente `EXPO_PUBLIC_RISK_API_URL`, `EXPO_PUBLIC_RISK_DEV_LATITUDE` e `EXPO_PUBLIC_RISK_DEV_LONGITUDE`. Não há URL padrão nem endereço do desenvolvedor no código. Recarregue completamente o app após editar o ambiente. A URL deve ser uma origem http(s), sem usuário/senha, path, query ou fragment.

Para Web: `npm.cmd run web -- --localhost --port 8081`. Para dispositivo, use a conexão LAN do Metro (`npx.cmd expo start --lan`) na rede de desenvolvimento; ela é separada da porta da API. Não use túnel público. O build nativo deve ser compatível com Expo SDK 57. A adição de módulo nativo requer reconstruir um development build existente; no Android, `npx.cmd expo run:android` exige o SDK/emulador ou aparelho disponível. Não foi criado build cloud. A documentação do SDK lista `expo-location` também no Expo Go compatível, mas isso não substitui validar o build do aplicativo.

HTTP local é apenas para desenvolvimento. Builds Android debug normalmente têm permissão de cleartext para o dev server; não foi habilitado cleartext global em release. iOS declara uso da rede local e `NSAllowsLocalNetworking`, sem `NSAllowsArbitraryLoads`. Mudanças nativas requerem rebuild. Um build release/customizado pode bloquear HTTP; não altere proteções de produção para contornar esse teste. No browser, localização DEVICE exige contexto seguro (localhost/HTTPS); use DEV no Web servido por IP HTTP.

## Fluxo da tela

- Ao abrir: `idle`, sem request ou permissão automática.
- “Consultar ponto de desenvolvimento”: usa somente as coordenadas sintéticas configuradas.
- “Usar minha localização agora”: solicita permissão foreground; só após concessão obtém uma posição atual. Sem watch, background task, storage ou histórico.
- Durante a consulta: `loading`, indicador, botões desabilitados e Cancelar.
- `success`: available ou partial com ao menos um índice disponível; `unavailable`: célula ausente, snapshot ausente ou todos os índices NULL; `error`: entrada inválida, permissão negada, conexão/contrato inválido ou falha técnica.

O controller cancela requests anteriores e ignora resultados obsoletos. Ao entrar em background, cancela a consulta e limpa o assessment da tela. Se uma permissão pendente terminar após cancelamento, não inicia a aquisição da posição. A API de posição única do sistema não oferece cancelamento via AbortSignal; uma aquisição já iniciada pode terminar internamente, mas seu resultado não é enviado nem armazenado após cancelamento. Fetch tem timeout de 15 segundos; aquisição pode ser cancelada pelo usuário. Não há retry automático, cache ou logs de coordenadas.

O mesmo client usado pela tela tem um smoke test local explícito:

```powershell
npm.cmd run test:integration
```

Ele imprime apenas o endpoint base, resultado público e tempo, usando o ponto DEV configurado. Não use coordenadas reais nesse teste. Credenciais PostgreSQL pertencem exclusivamente ao backend, sob a role reader existente.

## Validações

```powershell
npm.cmd test
npm.cmd run typecheck
npm.cmd run lint
npx.cmd expo export --platform web
npm.cmd run test:bundle
```

Testes usam o runner nativo do Node 24 instalado, sem framework adicional. O audit do bundle inspeciona arquivos exportados para marcadores de credenciais e metadados internos. Não substitui revisão de segredos; variáveis públicas devem permanecer estritamente públicas.

Dependências adicionadas: `expo-location ~57.0.22` para foreground; `eslint ^9.39.5` e `eslint-config-expo ~57.0.2` como devDependencies para o lint exigido por `mobile/AGENTS.md`. Instaladas por `expo install`; nenhuma versão preexistente do lockfile mudou. Referências: [Location SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/location/), [ambiente Expo](https://docs.expo.dev/guides/environment-variables/) e [lint Expo](https://docs.expo.dev/guides/using-eslint/).
