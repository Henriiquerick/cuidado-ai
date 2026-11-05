# Feedback Alpha v1

## Compatibilidade da Sprint 2.7 — backend publicado, teste legacy aprovado

Atualização em 03/11/2026: migração compatível registrada/aplicada e backend
`cuidado-ai-alpha-00003-xgp` publicado após autorização. Banco e HTTP validados com
legacy/v2. O usuário confirmou DEVICE, assessment e feedback no APK antigo.
O novo Preview foi gerado, auditado e instalado. Em 04/11/2026, o usuário confirmou
o teste standalone: motivos positivos/negativos, envio com/sem comentário fictício
e confirmação de envio funcionaram. Distribuição externa aguarda revisão humana.
Ver [evidências da publicação](../../data-pipeline/reports/cellphones_2026_sprint27_backend_release.md).

O schema mantém compatibilidade temporária com a taxonomia v1 (legacy):
NOT_UNDERSTOOD, INCORRECT_DATA, MORE_DETAILS, MAP_UNHELPFUL, USEFUL, OTHER e null,
com qualquer escolha Sim/Não, exatamente como no APK anterior. Não há conversão
automática para códigos v2, nem reclassificação de histórico.

Na taxonomia **v2**, a escolha **Sim** aceita
EASY_TO_UNDERSTAND, GUIDANCE_USEFUL, MAP_HELPFUL, ENOUGH_DETAIL, HELPED_DECISION e
OTHER. A escolha **Não** aceita DID_NOT_UNDERSTAND, DATA_SEEMS_WRONG, WANTED_MORE_DETAIL,
MAP_NOT_HELPFUL, GUIDANCE_NOT_USEFUL e OTHER. `reason_code = null` é permitido em
ambas as escolhas. Pares v2 incompatíveis e códigos desconhecidos recebem
400 INVALID_FEEDBACK. O Preview novo só oferece/emite v2, sempre com
`taxonomy_version: 2`, inclusive OTHER/null. A UX permanece igual.

`taxonomy_version` é opcional no transporte (inteiro 1 ou 2; null explícito é
inválido). Sem o campo, códigos exclusivos de v2 implicam versão 2; legacy e
OTHER/null implicam versão 1. Com versão explícita 1, apenas legacy é aceito;
com versão 2, apenas os pares v2 válidos são aceitos. A inferência nunca altera
`reason_code`. A versão não é identidade do APK ou mecanismo de autenticação.

No banco, a coluna nullable `taxonomy_version` fica NULL nos registros históricos,
sem backfill/default ou UPDATE. A função compatível marca novos envios com 1/2.
Todos os CHECKs permitem legacy explicitamente e são validados integralmente;
não existe CHECK NOT VALID ou linha antiga excluída semanticamente.

O mobile limpa o motivo ao trocar Sim/Não. Envio em andamento e sucesso bloqueiam
novo toque. Agradecimento destacado dura oito segundos, seguido de indicação de
recebimento, mantendo o card. Não existe reenvio automático. Falha de rede após
recebimento pelo servidor ainda pode resultar em duplicação se houver retry manual.

Migração `20261103000100_feedback_reason_taxonomy.sql` registrada no runner e
aplicada no Supabase, somente após a autorização de publicação coordenada.
Ela preserva os motivos históricos e aplica coerência somente aos códigos v2.
O rollback em `supabase/rollbacks/20261103000100_feedback_reason_taxonomy.sql`
restaura a função anterior em transação, mantendo coluna, domínio ampliado,
CHECKs compatíveis e todas as linhas v1/v2. Foi testado após commits reais em
banco local descartável. Inserções pela função restaurada deixam a versão NULL,
como ausência de marcação, sem alterar os registros já marcados.

Ordem após autorização: migration compatível → validar banco → backend compatível
→ testar APK antigo/novos códigos → Preview. Durante o intervalo banco novo/backend
antigo, os payloads antigos continuam aceitos. Não gerar Preview contra backend antigo.
Para rollback operacional: restaurar primeiro o backend v1 enquanto o banco ainda
é compatível, depois executar o rollback SQL. O Preview v2 não terá feedback v2
disponível nessa reversão; consultas de risco permanecem inalteradas. Não reaplicar
a migração de expansão inteira: ela mantém a coluna após rollback; eventual
reativação da função compatível precisa de procedimento explícito e revisão.

O ledger de migrações preserva o registro da expansão; rollback operacional
é uma ocorrência separada, não apagamento da história. Ver
[evidências de compatibilidade](../../data-pipeline/reports/cellphones_2026_feedback_compatibility.md).

## Comportamento comum e publicação anterior

Contrato: [feedback.v1.schema.json](../../contracts/feedback.v1.schema.json).
Rota existente: `POST /v1/feedback`. Não há rota de leitura ou administração.

Campos obrigatórios: `helpful`, `reason_code` (pode ser null), `app_version`,
`platform`, `assessment_status`. `comment` é opcional, string ou null.
Clientes anteriores que não enviam comentário continuam válidos.

O backend normaliza o comentário com NFKC e trim. Ausente, null ou texto vazio
resulta em NULL. O limite é de 500 caracteres após normalização. Continua
existindo o limite global de body de 2.048 bytes, além do limite de caracteres;
sequências Unicode longas podem atingir o limite de bytes primeiro.

HTML, entidades/escapes, e-mail, links, padrões de telefone/coordenadas/H3/IDs,
controles invisíveis, apresentações pessoais e padrões comuns de nomes compostos
são rejeitados. A tela instrui a não enviar dados pessoais. Não se removem
trechos silenciosamente: entradas incompatíveis retornam 400 INVALID_FEEDBACK.
O erro nunca inclui o conteúdo recusado. Body excessivo retorna 413 e o rate
limit existente continua em 120 requisições/minuto por instância, sem IP como chave.

**Limitação conhecida:** detecção por padrões não identifica todo nome ou dado
pessoal em texto livre e pode recusar texto legítimo. Ela não é anonimização
infalível. Nomes escritos de forma ambígua/ofuscada e dados por extenso podem
escapar; esse risco precisa ser considerado na revisão antes de testers.
Por exemplo, sequências longas exclusivamente hexadecimais são bloqueadas de
forma conservadora como identificadores, mesmo quando forem texto artificial.

O campo fica somente em `feedback_private.product_feedback.comment`, sem FK ou
vínculo com célula, snapshot, localização ou aparelho. O login writer continua
com EXECUTE somente na função aprovada, sem SELECT/INSERT/UPDATE/DELETE diretos.
A função valida novamente o payload; comentário nunca integra o Risk Engine.
Migração aditiva: `20261031000100_feedback_comment.sql`.

No aplicativo, comentário fica em memória, sem AsyncStorage, histórico ou analytics.
É limpo após envio e descartado quando o componente é desmontado. Nenhum nome,
e-mail, device ID, localização ou H3 é anexado automaticamente ao feedback.
Não renderizamos HTML. Logs da aplicação contêm somente request_id, endpoint,
status e duration_ms. Não registrar body, comentário ou exceção do provedor.

Estado de 31/10/2026: migração aplicada; código validado localmente com o login
writer real via verify-full. Três linhas artificiais foram conferidas e removidas.
O build adicional autorizado publicou a revisão `cuidado-ai-alpha-00002-4nh`.
Validações HTTP privada e pública passaram; quatro registros artificiais de
cada rodada foram conferidos e removidos, sem texto nos logs. API reaberta
somente após a validação privada. Novo Preview auditado/instalado; teste físico
de feedback pelo usuário pendente. Nenhum tester incluído.
