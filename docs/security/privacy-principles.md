# Princípios de segurança e privacidade

- **Data minimization**: coletar e conservar apenas dados necessários à finalidade declarada.
- **Privacy by design**: incorporar proteção de dados desde a concepção de contratos, armazenamento e funcionalidades.
- **Local-first** quando possível: preferências e rotinas pessoais ficam localmente por padrão.
- **Opt-in** para funções sensíveis: ativação consciente, com finalidade clara.
- **Menor privilégio**: restringir acessos ao mínimo necessário; planejar RLS, validação de entrada e limites de requisição no backend.
- Segredos nunca entram no Git nem no aplicativo; credenciais privadas ficam no backend. `.env.example` documenta apenas configuração sem segredos.
- Localização precisa não deve ser usada para publicidade.
- Não armazenar histórico de localização por padrão.
- Dados pessoais não devem entrar no Risk Engine sem necessidade; sanitizar dados de origem antes da análise e evitar identificação de vítimas.
- Logs não devem registrar coordenadas precisas desnecessariamente; analytics também não registra localização precisa.
- Desenvolvimento, staging e produção terão separação; não utilizar banco de produção no desenvolvimento.

Estes são princípios de implementação futura. Nenhum serviço externo ou controle de infraestrutura é configurado nesta sprint.
