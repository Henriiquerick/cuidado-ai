# Cuidado Aí

Aplicativo mobile de prevenção e segurança urbana baseado em dados públicos, localização e análise contextual de risco, inicialmente focado em São Paulo.

Status: **Sprint 0.2 — Estrutura e Governança do Repositório**. O aplicativo Expo existente está em `mobile/`; pipeline, infraestrutura e API ainda não foram implementados.

## Estrutura
- `mobile/`: React Native, Expo e TypeScript.
- `data-pipeline/`: preparação para pipelines Python.
- `supabase/`: espaço para migrations, functions e seed futuros.
- `contracts/`: contratos versionados de dados.
- `docs/`: arquitetura, produto, dados, segurança e decisões.
- `scripts/`: automações futuras.

## Documentação
Consulte [AGENTS.md](AGENTS.md), a [arquitetura](docs/architecture/overview.md), a [estratégia cloud](docs/architecture/adr/ADR-001-cloud-strategy.md), os [princípios do produto](docs/product/product-principles.md), o [Risk Engine](docs/data/risk-engine.md) e os [princípios de privacidade](docs/security/privacy-principles.md).

As instruções do aplicativo estão em [mobile/README.md](mobile/README.md). Esta sprint não altera seu comportamento, instala dependências ou configura serviços externos.
