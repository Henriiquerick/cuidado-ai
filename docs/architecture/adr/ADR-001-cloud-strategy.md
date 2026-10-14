# ADR-001: Cloud-agnostic data architecture

Status: Accepted

## Contexto
O projeto precisará obter dados públicos automaticamente, armazenar datasets e executar pipelines periódicos. A infraestrutura precisa permitir experimentação sem acoplar regras de negócio a um fornecedor.

## Decisão
O domínio será cloud-agnostic. AWS será inicialmente a plataforma preferencial de experimentação devido à disponibilidade e experiência da equipe, mas nenhuma regra de negócio poderá depender diretamente de AWS.

Possíveis serviços futuros incluem S3 para datasets, Lambda para execução e EventBridge para agendamento. Glue será considerado somente quando necessário. Essas possibilidades não autorizam nem configuram serviços nesta etapa.

O banco operacional inicialmente poderá utilizar Supabase/PostgreSQL/PostGIS. Azure continua sendo uma alternativa futura.

## Consequências
Integrações com infraestrutura deverão ficar em adaptadores, separadas do domínio. Contratos e lógica do pipeline e do Risk Engine devem permitir mudança de fornecedor. Essa separação exige limites explícitos entre código de negócio e implementação de infraestrutura.
