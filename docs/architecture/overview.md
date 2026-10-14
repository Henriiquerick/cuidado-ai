# Visão geral da arquitetura

O Cuidado Aí é um único produto mobile, inicialmente voltado para São Paulo. O mobile consome avaliações estruturadas; não calcula criminalidade nem conhece os detalhes internos do algoritmo de risco.

```text
External Data Sources
        ↓
Data Pipeline
        ↓
Normalization / Classification
        ↓
H3 geographic aggregation
        ↓
Risk Engine
        ↓
Operational Database/API
        ↓
Mobile App
```

O pipeline Python obterá, normalizará, sanitizará e classificará dados públicos antes da agregação geográfica H3. Dados originais e informações identificáveis de vítimas não serão exibidos diretamente. A resolução H3 será definida após analisar a densidade dos dados, sem escolha arbitrária nesta etapa.

O Risk Engine produzirá avaliações explicáveis, consumidas por contratos versionados em [contracts](../../contracts/). PostgreSQL/PostGIS, inicialmente via Supabase, é o banco operacional planejado. Não haverá backend Node.js separado inicialmente. Domínio, contratos e regras de negócio permanecerão independentes dos fornecedores; veja [ADR-001](adr/ADR-001-cloud-strategy.md).

## Modos do produto
- **Pedestrian Mode**: contexto de deslocamento a pé, segurança pessoal e transporte público.
- **Driver Mode**: contexto de veículos, estacionamento e caminhada entre estacionamento e destino.

Os modos compartilharão núcleo, contratos, serviços e componentes comuns, mantendo features independentes e permitindo alternância pelo usuário.

## Intenções futuras
- **Community**: relatos identificados como comunitários, com antispam e moderação, separados dos dados oficiais.
- **Parking**: consulta por abstração de fornecedor e avaliações de segurança separadas das avaliações comerciais.
- **Alerts**: alertas contextuais com cooldown; localização em segundo plano será best effort.
- **AI**: explicações a partir de contexto estruturado, sem calcular risco autonomamente.
- **Events**: modificadores contextuais; eventos não são ocorrências criminais.
- **Premium**: planejamento e recursos avançados, preservando acesso gratuito à segurança essencial.

Esses módulos não são implementados na Sprint 0.2. Esta etapa apenas organiza o repositório e documenta sua governança, sem configurar serviços externos ou alterar o aplicativo.

## Organização
- `mobile/`: aplicativo Expo existente.
- `data-pipeline/`: código, testes, schemas e notebooks futuros.
- `supabase/`: migrations, functions e seed futuros.
- `contracts/`: contratos independentes de infraestrutura.
- `docs/`: arquitetura, ADRs, produto, dados e segurança.
- `scripts/`: automações futuras do repositório.
