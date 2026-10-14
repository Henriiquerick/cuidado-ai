# Cuidado Aí — regras para agentes

## Produto
Aplicativo mobile de prevenção e segurança urbana baseado em dados públicos, localização e análise contextual de risco, inicialmente focado em São Paulo.

## Stack
- Mobile: React Native, Expo e TypeScript.
- Data: Python.
- Banco operacional planejado: PostgreSQL/PostGIS, inicialmente via Supabase.
- Cloud/Data Platform: arquitetura cloud-agnostic; AWS é a primeira opção prática atual. Nenhum serviço deve ser acoplado ao domínio.

## Regras fundamentais
1. Não instalar dependências sem necessidade explícita.
2. Não trocar frameworks ou tecnologias arquiteturais sem aprovação.
3. Não introduzir serviços externos sem aprovação.
4. Código técnico em inglês.
5. Interface do usuário em português brasileiro.
6. TypeScript estrito.
7. Priorizar funções pequenas, módulos coesos e baixo acoplamento.
8. Segurança e privacidade desde o início.
9. Não armazenar localização histórica do usuário por padrão.
10. Informações de risco nunca devem afirmar que uma região é 100% segura.
11. Informações críticas nunca podem depender apenas de cor.
12. Dados oficiais e relatos comunitários são conceitos diferentes.
13. IA generativa nunca deve calcular sozinha o Risk Score.
14. O aplicativo mobile não deve conhecer detalhes internos do algoritmo de risco.
15. O domínio deve permanecer independente de AWS, Supabase, Google ou outros fornecedores.

## Fonte de verdade
Antes de alterar arquitetura ou domínio, consulte:
- [Visão geral](docs/architecture/overview.md)
- [Princípios do produto](docs/product/product-principles.md)
- [Risk Engine](docs/data/risk-engine.md)
- [Privacidade](docs/security/privacy-principles.md)
- [Contratos](contracts/)

Observe também as instruções locais do diretório em que trabalhar.
