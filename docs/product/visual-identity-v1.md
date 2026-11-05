# Identidade visual Alpha — v1

A implementação local foi aprovada para teste físico em um Preview. Estado de
build, auditoria e instalação no [relatório da Sprint 2.8](../../data-pipeline/reports/cellphones_2026_sprint28_preview_validation.md).
As decisões e limites da preparação local estão registrados abaixo.

Sprint 2.8, preparada em 04/11/2026. Implementação local aguardando revisão humana;
sem EAS Build, OTA ou distribuição. SDK 57 e dependências existentes mantidos.

## Direção

Azul petróleo ancora a marca e as ações. Ciano informa, teal orienta, âmbar e coral
distinguem faixas de concentração. Verde aparece somente na confirmação de ações;
vermelho moderado fica reservado a mensagens de erro de formulário/envio. Nenhuma
cor afirma segurança, perigo ou chance individual.

Tokens em `mobile/src/design/tokens.ts`:

| Papel | Cor principal | Superfície |
| --- | --- | --- |
| Marca/ação | `#153F50` | `#E4F1F4` |
| Informação | `#256177` | `#E4F3FA` |
| Orientação | `#21665F` | `#E1F3EE` |
| Atenção | `#805110` | `#FFF1CF` |
| Concentração alta | `#9B4327` | `#FFE8DB` |
| Concentração muito alta | `#843C2B` | `#FFDDD1` |
| Confirmação de ação | `#256744` | `#E7F5EC` |
| Erro | `#983C46` | `#FCEEF0` |
| Sem suporte | `#526D78` | `#EDF3F4` |

Espaçamento: 4/8/12/16/20/24/32/40. Raios: 10/16/24/30. Escala tipográfica:
Display 30/38, H1 27/35, H2 21/29, H3 17/25, Body 16/25, Caption 14/22 e Label
12/18 (tamanho/entrelinha). Fonte do sistema, sem download de fonte tipográfica.
Sombra leve centralizada; ações com altura mínima de 50 e texto ampliável.

Ícones decorativos usam `expo-symbols`, já instalado, com Material Symbols no
Android/web e equivalentes SF Symbols no iOS. A fonte Material Symbols já pertence
às dependências instaladas. Texto/labels continuam suficientes sem o glifo.

## Faixas e hierarquia

`presentScope` continua sendo a fonte dos estados, rótulos e disponibilidade.
Limiar, índice, suporte e política 0.1.0 permanecem intactos. Os tokens visuais são
selecionados pelo código de faixa existente; não classificam índices.

Cada faixa tem texto explícito e marca ordinal de uma a cinco barras sólidas,
com as demais em contorno. Isso representa a ordem das cinco faixas, sem porcentagem
ou escala numérica de risco. O estado sem suporte usa ícone informativo e superfície
neutra; nunca a primeira barra/faixa. Labels de leitura assistiva incluem a faixa
por extenso e sua descrição histórica.

Home: marca → mapa → ação primária → hero Nesta região → explicação → guidance →
Furtos/Roubos → período e detalhes → feedback → privacidade resumida.

O hero mostra faixa por extenso, marca ordinal e período resumido (por exemplo,
Jan–Ago/2026). As datas completas continuam após as categorias. O aviso histórico
permanece visível e números aparecem somente em Ver detalhes. Retiradas repetições
de suporte, descrição longa do hero e texto extenso de privacidade da Home; as
explicações e limitações continuam em guidance, detalhes e Privacidade.

Guidance usa um bloco teal com bússola e recomendações numeradas. Catálogo, ordem,
condições, texto e limite de três recomendações são os mesmos da Sprint 2.7.

Mapa: moldura branca, sombra discreta e radius externo, sem clipping do host nativo
Android. Altura continua 290; mudanças de câmera, zoom, marker/position acquisition
e callbacks preservadas. Apenas a cor visual do pin acompanha o token da marca.

## Feedback progressivo

1. Sim/Não, ambos neutros até seleção explícita.
2. Motivos correspondentes à escolha; seleção em petróleo com check e estado
   acessível. Trocar Sim/Não continua limpando o motivo.
3. Ação Adicionar comentário (opcional) abre o campo. Não é necessário selecionar
   motivo nem escrever comentário para enviar. Recolher o campo mantém o texto e
   exibe Editar comentário adicionado quando houver conteúdo.
4. Envio bloqueia controles; sucesso recolhe o formulário e anuncia a confirmação
   em um bloco verde discreto. Erro mantém tentativa manual e aviso de possível
   recebimento anterior.

Taxonomia v2, payload, limite de 500, validação, timeout, proteção contra toque
duplo, confirmação de 8 segundos e transporte não foram alterados.

## Acessibilidade e limites da revisão

Combinações de texto verificadas com contraste mínimo 4,5:1, incluindo todas as
faixas e estados. Labels, selected/expanded/busy, live regions e controles de 50
continuam presentes. Nenhum significado só por cor, emoji principal, texto
truncado ou animação piscante. Categorias quebram em coluna conforme espaço;
onboarding é rolável para fontes ampliadas. Loading tem indicador e cancelamento.

Revisão reproduzível: em `mobile`, executar `node scripts/preview-identity.cjs` e
abrir `build/visual-review/index.html`. São componentes reais renderizados pelo
React Native Web, dados artificiais, sem requests. A galeria é estática, não
executa ações e não simula o Google Maps. Há uma amostra de largura 320 px.

O host de automação do navegador estava indisponível; não há screenshot ou inspeção
visual nativa concluída nesta sprint. Testes SSR não comprovam layout Android,
TalkBack, fonte ampliada ou funcionamento nativo dos glifos. Revisar esses pontos
após aprovação visual e autorização específica para um próximo Preview.

Referências consultadas: [Expo SDK 57](https://docs.expo.dev/versions/v57.0.0/),
[Expo Symbols SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/symbols/),
[acessibilidade React Native](https://reactnative.dev/docs/accessibility).
