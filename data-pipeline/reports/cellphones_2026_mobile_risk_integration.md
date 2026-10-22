# Sprint 2.4 — Mobile Risk Integration Foundation

Validação local em 22/10/2026. Integração experimental, sem commit automático.

## Entrega

- [Contrato mobile separado](../../contracts/mobile-risk-assessment.v1.schema.json): allowlist de status, período, três escopos índice/confidence, versão do contrato e disclaimer. Preserva NULL e não expõe H3, snapshot, versões do modelo/dados ou reasons.
- Projeção em `data-pipeline/src/risk_http/mobile_projection.py`. O endpoint `/v1/risk/location` passou a retornar esse contrato; o DTO interno continua exclusivo do backend.
- LAN opt-in em `--dev-lan-host`, com validação da interface local; loopback continua padrão.
- Client TypeScript, parser estrito, controller cancelável, estados de disponibilidade e tela experimental em `mobile/src/risk/` e `mobile/src/app/index.tsx`.
- DEV por coordenada sintética configurada e DEVICE por posição única com permissão foreground. Sem persistência de localização, watch, histórico ou tarefa em background.

Risk Engine, modelos, fórmulas, índices, serviço H3, contrato interno, persistência e migrations não foram alterados. Não houve carga, recálculo ou ativação de snapshot nesta sprint.

## Consulta real pelo client do mobile

API usada: **http://192.168.15.20:8080**, interface local Ethernet 5, IPv4 privado validado. A configuração está somente no `.env.local` ignorado, não no código versionado. A API em loopback também foi atualizada; ambos os processos usam exclusivamente `RISK_READER_DATABASE_URL` e a role restrita existente.

Ponto **sintético** DEV: latitude `-23.559`, longitude `-46.615`. Não é geolocalização do aparelho nem registro SSP copiado.

```http
GET /v1/risk/location?lat=-23.559&lon=-46.615
HTTP/1.0 200
```

Resposta recebida pelo mesmo `fetchAssessment` importado pela tela:

```json
{
  "contract_version": "1.0.0",
  "status": "ASSESSMENT_AVAILABLE",
  "reference": {"start": "2026-01-01", "end": "2026-08-31"},
  "overall": {"index": 85.49618320610686, "confidence": "MEDIUM"},
  "theft": {"index": 76.2448132780083, "confidence": "MEDIUM"},
  "robbery": {"index": 52.176015473887816, "confidence": "MEDIUM"},
  "disclaimer": "Índices representam concentração histórica relativa. Não representam probabilidade de crime ou chance de vitimização."
}
```

O parser aceitou o contrato e o estado final foi `success`. Roundtrip dessa chamada Node/TypeScript pela interface LAN da própria máquina: **147,32 ms**. Isso valida client → HTTP → serviço → PostgreSQL local; não mede rádio/Wi-Fi, aparelho, renderização nativa ou produção.

Para rastreabilidade exclusivamente neste relatório/backend, o log identificou o snapshot já ativo `767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2`. Esse identificador não está no corpo público nem no bundle.

O benchmark existente foi adaptado à projeção e reexecutado com 15 chamadas por cenário:

| Cenário local | Mediana ms | p95 ms |
| --- | ---: | ---: |
| Serviço, conexão DB reutilizada | 0,28 | 1,15 |
| Serviço, nova conexão DB | 35,12 | 146,79 |
| Roundtrip HTTP, novas conexões | 33,55 | 142,55 |

Health e readiness: 200. Saída detalhada em `data-pipeline/local/risk-http/mobile-benchmark.json`, ignorada. Amostra curta, sequencial, somente diagnóstico local.

## Descrição da tela

Tela clara, de uma coluna rolável, com “Cuidado Aí”, “Segurança nesta região” e indicação de versão experimental. Dois botões oferecem ponto de desenvolvimento ou localização atual com permissão. Antes da consulta não há acesso automático à localização/API. Durante a consulta há indicador e opção Cancelar.

Para a resposta acima, os três cartões exibem **Geral 85,5**, **Furto 76,2** e **Roubo 52,2**, cada um com “Confiança dos dados: Média”. O período aparece como **01/01/2026 – 31/08/2026**. O disclaimer permanece visível como texto, sem depender de cor. A formatação arredonda somente a exibição; não há símbolo de percentual nem classificação de segurança. Os termos “probabilidade” e “chance” aparecem apenas na negação exigida pelo disclaimer obrigatório.

NULL mostra “Dados insuficientes nesta categoria”. Célula ausente e todos os índices NULL recebem a mensagem de evidência insuficiente. Snapshot ausente, falha de conexão, permissão negada e contrato malformado têm estados/mensagens distintos. Não há histórico de respostas ou coordenadas persistido.

O Expo Web exportou a rota inicial e os assets com sucesso. **Não houve screenshot ou verificação interativa**, pois o inventário de navegadores conectados estava vazio. **Não houve teste em aparelho físico/emulador**, nem concessão real de localização: DEVICE foi verificado com providers artificiais e checks de configuração. A descrição acima corresponde à implementação, não a uma captura de aparelho.

## Testes e verificações

| Verificação executada | Resultado |
| --- | --- |
| Toda a suíte Python, com PostgreSQL local e bancos de teste descartáveis | **139 testes passaram, zero skips** |
| Mobile: Node test runner com dados artificiais | **16 testes passaram** |
| TypeScript estrito (`tsc --noEmit`) | Passou |
| Expo lint | Passou, sem warnings de lint |
| Expo export Web | Passou |
| Audit do bundle exportado | 6 assets inspecionados, nenhum marcador de credencial PostgreSQL/metadado H3/modelo/snapshot |
| Smoke test com o client real | HTTP 200, ASSESSMENT_AVAILABLE, success |
| Benchmark HTTP herdado | Respostas iguais à projeção do serviço |
| Privacidade dos logs LAN | Somente request_id/status/duration_ms/snapshot_id; sem coordenadas/URL/credenciais |
| Git ignore | `.env.local`, bundle e artefatos locais ignorados |

Cobertura mobile: parsing/allowlist, versão, available/partial/todos NULL, cinco status, índices 0 versus NULL, dados malformados, limites geográficos, URL configurável, offline/timeout, loading, cancelamento e respostas obsoletas, permissão explícita, negação de permissão, cancelamento durante o prompt, formatação de data/índice e ausência de storage/logs/conversão espacial no client. Testes backend incluem domínio, mapping canônico, banco/role, projeção pública, default loopback e rejeição de binds indevidos.

## Dependências e warnings

- Adicionados `expo-location ~57.0.22` e, apenas em desenvolvimento, `eslint ^9.39.5` / `eslint-config-expo ~57.0.2`, usando `expo install` após explicar a necessidade. Nenhuma dependência Python nova; nenhum framework de testes novo. A comparação dos lockfiles confirmou **zero versões preexistentes alteradas**.
- `npm audit`: **24 avisos (18 high, 6 moderate)** na árvore Expo/React Native/tooling. Não foi executado `audit fix --force` ou upgrade de SDK fora do escopo. Resultado completo em `data-pipeline/local/mobile-npm-audit.json`, ignorado. Exigem revisão de dependências antes de avançar para distribuição.
- O instalador marcou ESLint 9.39.5 como fora de suporte; foi a linha compatível selecionada pelo Expo atual. Indicou também script opcional não aprovado de `unrs-resolver`; lint/build passaram sem executá-lo separadamente.
- Node emite aviso de detecção de módulo ESM nos testes `.ts`; Metro também emite aviso de conflito NO_COLOR/FORCE_COLOR. Não foram silenciados e não causaram falha.
- A correção de lint no hook web herdado substituiu setState em effect por snapshot de hidratação, preservando o comportamento de tema. Não houve novo design ou migração de navegação.
- A interface Windows está no perfil **Público**. Nenhuma regra de firewall/perfil foi alterada. O sucesso pela própria máquina não garante conexão a partir do telefone. O [guia local](../../docs/mobile/risk-integration-v1.md) documenta a regra temporária restrita a rede privada, a validação no aparelho e as limitações de HTTP/build nativo.

Revisão humana pendente. Próxima verificação manual: abrir o app em aparelho/build compatível, confirmar conectividade na rede privada e testar concessão/negação da permissão foreground. Não há mapa, heatmap, geofencing, notificações, autenticação ou integração cloud nesta entrega.
