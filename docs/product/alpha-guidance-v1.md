# Orientações Alpha — catálogo 1.0.0

Implementação: `mobile/src/experience/guidance-v1.ts`. Camada de apresentação,
separada do Risk Engine e da política de faixas `0.1.0`, cujos limiares permanecem iguais.

Entradas por escopo: `band`, `available`, `confidence`. O adaptador da tela usa
apenas a projection mobile já recebida. O seletor não recebe índice, coordenadas,
hora, H3, reasons internos ou informação do aparelho. Não calcula novos sinais.

Suporte significa disponibilidade, faixa não nula e confidence MEDIUM no próprio
escopo. Elevado significa HIGH ou VERY_HIGH na política existente. Uma categoria
não herda suporte do geral, nem a faixa de outra categoria.

| Evidência disponível | Orientações, em ordem |
| --- | --- |
| Furto elevado e roubo elevado | Celular menos exposto; atenção ao entorno; planeje o próximo trecho |
| Somente furto elevado | Celular menos exposto; pertences próximos |
| Somente roubo elevado | Atenção ao entorno; planeje o próximo trecho |
| Demais combinações, inclusive categorias sem suporte | Uma pausa para se orientar; pertences próximos |

O limite é três orientações distintas. O catálogo é determinístico, sem geração
de texto por IA em runtime. Cada orientação possui código estável, título e texto.
Os códigos são exclusivos da apresentação e não substituem reasons do modelo.

Antes das dicas, a tela explica a leitura histórica. Quando há evidência específica
para furto ou roubo, informa essa base explicitamente. Geral disponível com uma ou
mais categorias indisponíveis mostra a limitação das categorias, sem inferir qual
crime domina. Geral baixo/muito baixo lembra que a leitura não significa ausência
de ocorrências nem garantia de segurança. Geral sem suporte nunca vira faixa baixa.
Um geral baixo não apaga uma categoria elevada com suporte próprio; suas referências
são distintas. Sem categoria elevada, as recomendações são gerais e não alarmistas.

As recomendações de iluminação e deslocamento são cuidados gerais: não inferem
horário, condição atual da rua, eficácia individual ou rota recomendada. Não há
promessa de prevenção, previsão individual, ranking público ou veto de trajeto.

## Hierarquia e acessibilidade

1. Nesta região: classificação qualitativa, texto e símbolo.
2. O que isso significa: explicação curta e limitações de suporte.
3. Como se cuidar agora: até três orientações, com títulos e numeração.
4. Furto/roubo, período, detalhes e feedback.

Detalhes agrupados em leitura simples, dados históricos, limitações e metodologia
resumida. Índices numéricos continuam somente em detalhes. NULL não vira zero.
Cabeçalhos acessíveis, recomendações agrupadas para leitura, símbolos decorativos
ocultos do leitor de tela, texto ampliável, contraste e botões de pelo menos 50 px.
Não há animações piscantes ou informação transmitida apenas por cor.

Mapa, marcador e centralização preservados; nenhum polígono, raio artificial,
heatmap ou consulta automática ao mover o mapa foi introduzido. Privacidade mudou
somente em organização e legibilidade, preservando os claims existentes.

## Revisão humana no próximo Preview

Testar standalone no Redmi: consulta DEVICE, orientação compreensível, detalhes,
fontes ampliadas e TalkBack; Sim/Não com motivos diferentes; troca de escolha limpa
o motivo; comentário vazio/válido/inválido; toque duplo durante envio; confirmação.
Casos de categorias sem suporte e faixas diferentes podem ser revisados com dados
artificiais localmente; não solicitar deslocamento real para produzir um estado.

Perguntas para aprovação: o que os dados dizem da região? É passado ou previsão?
Que decisão simples pode ser tomada agora? Por que estas dicas foram escolhidas?
Nenhum tester externo é incluído antes dessa revisão.
