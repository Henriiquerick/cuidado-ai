"""Aggregate-only Portuguese report for the reproducible internal experiment."""

from discovery.analyze_cellphones import table


def display(value):
    return 'indefinido' if value is None else f'{value:.4f}' if isinstance(value,float) else str(value)


def rows_table(rows, columns):
    return table([title for key,title in columns],[[display(row[key]) for key,title in columns] for row in rows])


def render_report(results, manifest):
    config=manifest['config']
    metrics=results['metrics']
    primary=[r for r in metrics if r['cohort']=='supported' and r['target']=='total' and r['scenario'] in ('volume_rank','train_event_count')]
    quality=[r for r in metrics if r['cohort']=='category_supported']
    parts=['# Risk Engine v0 — índice histórico experimental e validação temporal',
        f"Versão `{config['version']}`. {results['training_events']} eventos no treino e {results['validation_events']} na validação. "
        'O índice mede posição relativa de concentração histórica. Não é probabilidade de crime, percentual de risco ou chance de vitimização. Não há rótulos públicos de segurança, integração de produto ou frases para usuários.',
        '## Resultado principal',
        'O cenário principal foi fixado como `volume_rank` antes de executar a validação. Em uma resolução nativa, a transformação monotônica preserva o ranking da contagem histórica: igualdade com esse baseline é esperada e não constitui ganho preditivo. O fallback pode alterar o ranking e deve ser julgado separadamente. Nenhum vencedor do holdout é promovido automaticamente.',
        rows_table(primary,[('view','Avaliação'),('scenario','Cenário'),('cells','Células avaliadas'),('spearman','Spearman'),('top_10_capture_percentage','% futuro no top 10%'),('top_20_capture_percentage','% futuro no top 20%'),('top_30_capture_percentage','% futuro no top 30%')]),
        '## Split, disponibilidade e leakage',
        f"Treino: {config['train_start']} a {config['train_end']}, inclusive. Validação: {config['validation_start']} a {config['validation_end']}, inclusive. "
        'Data da ocorrência define a janela, não o nome do arquivo nem o ano de registro. Para o treino exige-se também que todas as datas de registro disponíveis estejam preenchidas e que a maior seja anterior ou igual ao fim do treino; registros posteriores, ausentes ou anteriores à ocorrência são excluídos do treino.',
        rows_table(results['audit']['population'],[('split','Destino'),('events','Eventos'),('first_occurrence','Primeira ocorrência'),('last_occurrence','Última ocorrência'),('last_report','Último registro')]),
        'A função de ajuste recebe apenas eventos de treino e rejeita datas fora da janela. Priors, recência, quantis, ranks, suporte, universo geográfico e perfis temporais são calculados exclusivamente desse conjunto. A avaliação recebe o modelo congelado; seu hash é verificado antes/depois. O audit SQL exige zero violações. Testes alteram eventos futuros e confirmam que o ajuste permanece idêntico.',
        '**Limite da afirmação de ausência de leakage:** isso verifica separação computacional e a data de registro, mas não reconstrói um snapshot realmente disponível em junho. Revisões posteriores de rubrica, geocodificação ou BO não têm histórico suficiente na fonte. Além disso, os limiares solicitados vieram da Sprint 1.5, que já explorou janeiro–agosto: este holdout é retrospectivo e não totalmente intocado no desenho do experimento. Uma nova janela ainda não explorada é necessária para confirmação independente.',
        '## Geografia e população de avaliação',
        'São usados apenas eventos da capital confirmada, criminal_risk_excluded=false, furto/roubo não ambíguos e localização elegível da Sprint 1.4, revalidada contra os canônicos. A única entrada espacial é r9. Toda célula r8 é `cell_to_parent(r9, 8)`; r8_direct não é lido nem combinado. A [hierarquia lógica H3](https://h3geo.org/docs/api/hierarchy/) determina o ancestral.',
        'Universo r8: parents ocupados no treino. Universo r9: todos os filhos lógicos desses parents, incluindo filhos com zero eventos de treino. Esse universo é congelado antes de ler os resultados futuros; eventos de validação fora dele são contabilizados como fora de cobertura. Não representa todas as células do município.',
        'r8_parent e r9_native usam suporte local. r9_hierarchy tenta r9 e depois seu parent r8. Quando o parent é usado, volume e massa de recência são divididos pelo número de filhos H3, usualmente sete. Isso cria uma hipótese explícita de distribuição uniforme para comparar volumes na mesma escala r9, sem atribuir todo o volume do parent a cada filho. As evidências de amostra continuam sendo as do parent. O índice relativo é recalibrado no conjunto de consultas suportadas de cada avaliação; valores entre avaliações diferentes não são intercambiáveis.',
        rows_table(results['coverage'],[('view','Avaliação'),('universe_cells','Universo'),('train_occupied_cells','Ocupadas no treino'),('supported_cells','Com suporte'),('fallback_cells','Fallback'),('unsupported_cells','Sem suporte'),('future_events_supported','Futuro com suporte'),('future_events_using_parent','Futuro via parent'),('future_events_unsupported','Futuro sem suporte'),('future_events_outside_training_grid','Futuro fora do universo')]),
        'Células sem suporte recebem índice nulo, nunca zero como substituto de indisponibilidade. Na avaliação suportada, células com zero ocorrências futuras continuam incluídas. Percentuais de captura usam todos os eventos futuros da categoria como denominador, inclusive os sem cobertura. A correlação usa apenas o mesmo conjunto suportado para modelo e baseline. Métricas adicionais do baseline em todo o universo estão no JSON interno.',
        '## Fórmulas e cenários fixados',
        'Seja n a contagem de treino na origem escolhida e d=1 em nível nativo, ou d=número de filhos em fallback. O volume comparável é v=n/d. `spatial_volume_signal=v`; `theft_signal` e `robbery_signal` são volumes da categoria com suporte próprio e fallback próprio. `sample_support` é um predicado de evidências, não um peso do índice.',
        'Índice principal: **historical_risk_index = 100 × (midrank(v) − 0,5) / M**, onde M é o número de células suportadas da avaliação. Empates recebem rank médio; um conjunto constante recebe 50. A escala 0–100 é uma posição relativa interna, não uma calibração de probabilidade. `theft_index` e `robbery_index` usam a mesma fórmula no respectivo conjunto suportado da categoria.',
        f"Normalização alternativa: `volume_log = 100 × min(log1p(v) / log1p(q{100*config['log_cap_quantile']:g}(v)), 1)`. O corte é aprendido no treino; a saturação reduz a dominância das maiores células, mas também cria empates e pode piorar a ordenação.",
        f"Composição global do treino: p0 = roubos/total = {results['global_train_robbery_share']:.6f}. Suavização: **p_s = (r + k × p0)/(n + k)**, com k em {config['composition_prior_strengths']} e referência diagnóstica k={config['primary_prior_strength']}. Equivale à média posterior de uma proporção binomial com prior Beta(k×p0, k×(1−p0)), quando 0<p0<1. Quanto menor n, maior a contração para p0. Os extremos p0=0/1 são tratados como suavização algébrica. Nenhuma proporção bruta alimenta os cenários de composição.",
        'A referência p0 não é uma taxa de vitimização: é a composição das ocorrências registradas no treino. Os cenários de composição combinam rank de volume e rank de p_s; não atribuem peso de gravidade moral a categorias. A proporção bruta aparece apenas como comparador diagnóstico na validação da suavização.',
        f"Recência: `R_h = sum(2**(-idade_em_dias/h))/d`, idade em relação a {config['train_end']}, h em {config['recency_half_lives_days']}. Cenários isolados usam rank(R_h). Misturas usam `(1−w)×rank(v) + w×rank(R_90)`, w em {config['recency_blend_weights']}. Para composição, a mesma mistura usa rank(p_s), w em {config['composition_blend_weights']}, cruzado com os três k. São hipóteses de sensibilidade declaradas, não pesos otimizados no holdout.",
        '`temporal_signal = 1−max_day_share` descreve dispersão temporal do treino. O cenário `diffuse_volume` ordena `v×temporal_signal`; testa penalização adicional de concentração diária. Ele não converte períodos em horas nem infere uma distribuição horária.',
        '## Suporte e confidence',
        rows_table([config['support']],[('minimum_sample_size','n mínimo'),('min_active_days','Dias ativos mínimos'),('min_active_months','Meses ativos mínimos'),('max_day_share','Máximo em 1 dia'),('max_top3_day_share','Máximo em 3 dias')]),
        'Todos os limites ficam em `src/risk/config_v0.json`, versionado e registrado no manifest. O mesmo predicado é reaplicado por categoria e por precisão temporal; suporte total não garante suporte de um recorte. active_days/active_months medem presença de registros, não disponibilidade da fonte ou exposição.',
        f"Confidence experimental: `{config['confidence_supported']}` quando a origem escolhida atende à triagem; `{config['confidence_unsupported']}` quando nenhuma origem atende. HIGH não é emitido: não há calibração de confiabilidade que o justifique. Mantêm-se separados sample_size, active_days, active_months, max_day_share, top3_day_share, time_precision_coverage, spatial_resolution_used, fallback_used e evidências por categoria. Confidence não varia com o percentil do índice.",
        '## Precisão temporal e fallback',
        rows_table(results['audit']['precision'],[('split','Janela'),('time_precision','Precisão'),('events','Eventos')]),
        'O v0 é avaliado em contexto ALL_TIMES: temporal_modifier=1, com razão ALL_TIMES_CONTEXT. Não há ajuste horário aplicado ao índice. EXACT gera somente contagens de hora observada; PERIOD_ONLY gera somente contagens dos períodos originais; UNKNOWN não recebe hora nem período artificial. Os perfis ficam em Parquet separado.',
        'Uma função diagnóstica de contexto consulta a mesma precisão no nível local; se insuficiente, tenta parent lógico; depois perfil global do treino; sem suporte global ou bucket nunca observado, retorna modificador neutro. A distribuição de uma precisão nunca é substituída pela de outra. Para bucket observado, o modificador local é p_s(bucket)/p_global(bucket), com a mesma fórmula de suavização e k configurado. No fallback global, ele é 1. O suporte é da distribuição por precisão, não uma afirmação de suficiência de cada hora isolada. Esses modificadores não foram validados por horário e não alimentam o índice principal.',
        rows_table(results['temporal_routing'],[('view','Avaliação'),('precision','Precisão'),('LOCAL','Local'),('PARENT','Parent'),('GLOBAL','Global'),('NEUTRAL','Neutro')]),
        '## Validação dos cenários',
        'Spearman é a correlação de Pearson dos ranks médios, com empates. Entrada constante ou menos de duas células resulta em indefinido, não zero ([referência estatística](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html)). Não se calculam p-values que presumam independência espacial. As células não são observações independentes.',
        'Top 10/20/30% e decis usam alocação fracionária de empates: no corte, todos os membros empatados recebem a mesma fração. Assim, identificadores H3 e volumes futuros não desempatarão scores. Contagens fracionárias representam alocação esperada dentro do empate; não são eventos adicionais. Os decis são frações de células suportadas, em ordem decrescente, não intervalos fixos da escala 0–100.']
    # Keep table rendering separate from the model; report selection never changes a scenario.
    for view in ('r8_parent','r9_native','r9_hierarchy'):
        subset=[r for r in metrics if r['view']==view and r['cohort']=='supported' and r['target']=='total']
        parts += [f'### {view}', rows_table(subset,[('scenario','Cenário'),('spearman','Spearman'),('top_10_capture_percentage','% top 10'),('top_20_capture_percentage','% top 20'),('top_30_capture_percentage','% top 30')])]
    parts += ['## Eventos futuros por decil',
        rows_table(results['deciles'],[('view','Avaliação'),('scenario','Cenário'),('decile_from_highest','Decil (1 = maior)'),('weighted_cells','Células ponderadas'),('future_events','Eventos futuros'),('future_events_per_cell','Eventos/célula')]),
        '## Furto e roubo separadamente',
        'Cada índice de categoria exige suporte próprio. A comparação abaixo usa exatamente as mesmas células para índice da categoria e contagem histórica da categoria. O JSON também contém a capacidade de todos os cenários de ordenar furtos e roubos futuros, inclusive quando o alvo difere do sinal.',
        rows_table(quality,[('view','Avaliação'),('target','Alvo'),('scenario','Cenário'),('cells','Células'),('future_coverage_percentage','% cobertura futura'),('spearman','Spearman'),('top_20_capture_percentage','% top 20')]),
        '### Estabilidade entre julho e agosto',
        rows_table(results['monthly_metrics'],[('view','Avaliação'),('window','Mês'),('target','Alvo'),('scenario','Cenário'),('spearman','Spearman'),('top_20_capture_percentage','% top 20')]),
        '### Suavização da composição',
        'Erro absoluto entre composição estimada no treino e composição observada no futuro, ponderado pelo número de eventos futuros. Duas coortes distintas: células com suporte total no treino e células observadas com n abaixo do mínimo. Ambas exigem pelo menos um evento futuro, com o mesmo conjunto para todos os k. A segunda é somente diagnóstico da suavização em baixa amostra; não habilita índices sem suporte. Menor é melhor; não há seleção automática de k. A proporção futura também é ruidosa e não representa verdade populacional.',
        rows_table(results['composition_validation'],[('resolution','Resolução'),('cohort','Coorte'),('variant','Estimador'),('cells','Células'),('future_events','Eventos futuros'),('weighted_absolute_composition_error','Erro absoluto ponderado')]),
        '## Falhas e resultados negativos',
        rows_table(results['coverage'],[('view','Avaliação'),('supported_cells_with_zero_future_events','Com suporte mas zero no futuro'),('count_sufficient_but_temporal_failure','n suficiente, triagem temporal falha'),('future_events_unsupported','Eventos futuros sem suporte'),('future_events_outside_training_grid','Eventos futuros fora do universo')]),
        conclusion(results,config),
        'O fallback uniforme pode atribuir concentração a filhos sem histórico próprio e diluir diferenças entre filhos. Os volumes divididos são proxies para comparação, não previsões aditivas: somar sinais nativos e sinais herdados pode exceder a massa do parent. Pais e filhos não devem ser somados como populações independentes. Na validação, somente eventos futuros reais são contados, uma vez por célula da avaliação. Categoria com índice nulo é indisponibilidade, não ausência de ocorrências. Recência pode reagir a atrasos de registro; penalização diária pode reduzir eventos reais concentrados. Aumentar composição de roubo pode piorar previsão do volume total. Todos os cenários, inclusive os piores, permanecem na tabela e no JSON.',
        '## Artefatos e reprodutibilidade',
        'Execução: `python data-pipeline/src/risk/run_v0.py`. Testes: `python -m unittest discover -s data-pipeline/tests -v`. Usa Python, h3, pyarrow existentes e SQLite da biblioteca padrão em memória; nenhuma dependência nova. SQL auxiliar em `data-pipeline/sql/risk/` reconcilia população, datas e contagens de validação.',
        'Saídas internas em `data/processed/risk/v0/`: risk_assessments_v0.parquet, risk_scenarios_v0.parquet, risk_temporal_profiles_v0.parquet, validation_metrics.json e manifest.json. Ignoradas pelo Git. O relatório não publica identificadores de células ou ranking de locais. Os Parquets não contêm cópias de registros SSP individuais. O schema experimental é separado do contrato mobile existente: reasons são códigos internos em maiúsculas; não há integração com os níveis públicos do contrato.',
        'Razões emitidas: ALL_TIMES_CONTEXT, LIMITED_LOCAL_SAMPLE, NO_SUPPORTED_SPATIAL_LEVEL, USED_PARENT_CELL, UNIFORM_PARENT_ALLOCATION e HIGH_HISTORICAL_CONCENTRATION. A última significa percentil histórico >= limite configurado; não é rótulo de segurança. Não é emitida NIGHTTIME_ROBBERY_PATTERN sem validação específica.',
        table(['Item','SHA-256'], [('config',manifest['config_sha256']),('frozen_training_model',manifest['frozen_training_model_sha256']),*sorted(manifest['input_sha256'].items())]),
        table(['Saída','SHA-256'],sorted(manifest['output_sha256'].items())),
        'O manifest guarda configuração integral, hashes de código/SQL, entradas, IDs de treino (somente hash), modelo congelado e versões. Nenhum relógio de execução participa do índice. Fontes são somente leitura e verificadas por hash antes/depois; testes cobrem determinismo, limites, empates, suavização, recência, hierarquia, indisponibilidade e separação temporal.',
        '## Limitações e recomendações para v1',
        'O resultado é uma avaliação retrospectiva descritiva, sem denominador de população, fluxo de pessoas ou exposição. Subnotificação, registro tardio, qualidade de coordenadas, envelope municipal aproximado e geocodificação concentrada podem dominar os sinais. Não há intervalo de incerteza validado nem garantia de estabilidade em outra janela.',
        'Manter o volume histórico como referência e o v0 como artefato experimental. Não há ganho automático por transformá-lo em percentil. Examinar os cenários de recência e composição com validação rolling-origin dentro de períodos de desenvolvimento e depois uma janela realmente nova, sem selecionar e confirmar no mesmo holdout. Medir diferenças com reamostragem por blocos espaciais/temporais antes de afirmar superioridade.',
        'Na v1, reconstruir disponibilidade por snapshots/versionamento de BO, investigar geocodificação e concentrações diárias, comparar fallback uniforme com alternativas estimadas somente no treino, validar perfis temporais de EXACT e PERIOD_ONLY separadamente e definir suporte por categoria/janela. Preservar índices nulos, evidências de confidence e o nível espacial utilizado. Não publicar classificação de segurança nem integrar o índice ao produto antes de revisão humana.']
    return '\n\n'.join(parts)+'\n'


def conclusion(results,config):
    lines=[]
    for view in ('r8_parent','r9_native','r9_hierarchy'):
        rows={r['scenario']:r for r in results['metrics'] if r['view']==view and r['cohort']=='supported' and r['target']=='total'}
        base,primary=rows['train_event_count'],rows.get('volume_rank')
        if primary is None or base['spearman'] is None or primary['spearman'] is None:
            lines.append(f'{view}: amostra insuficiente para comparação de ranking.')
            continue
        difference=primary['spearman']-base['spearman']
        delta=primary['top_20_capture_percentage']-base['top_20_capture_percentage']
        lines.append(f"{view}: v0 − baseline = {difference:+.4f} em Spearman e {delta:+.4f} pontos percentuais na captura top 20%. "
                     'A comparação não demonstra significância estatística nem autoriza promoção a produção.')
        if view=='r9_hierarchy' and difference<0 and delta<0:
            lines.append('O fallback uniforme falhou frente ao baseline local nas duas métricas acima. A cobertura adicional não compensa automaticamente essa perda de ordenação; não recomendamos promover essa estratégia para uso operacional.')
        if 'recency_90' in rows and rows['recency_90']['spearman'] is not None:
            recency=rows['recency_90']
            lines.append(f"{view}, recência 90 dias: delta Spearman {recency['spearman']-base['spearman']:+.4f}; "
                         f"delta captura top 20% {recency['top_20_capture_percentage']-base['top_20_capture_percentage']:+.4f} p.p. "
                         'É uma hipótese para nova validação, sem mudança do cenário principal.')
    for resolution in (8,9):
        rows={r['variant']:r for r in results['composition_validation'] if r['resolution']==resolution and r['cohort']=='supported'}
        strength=config['primary_prior_strength']
        if rows[str(strength)]['weighted_absolute_composition_error'] is not None:
            delta=rows[str(strength)]['weighted_absolute_composition_error']-rows['raw_train']['weighted_absolute_composition_error']
            lines.append(f"Composição r{resolution}, k={strength}: diferença de erro absoluto ponderado versus proporção bruta = {delta:+.6f}; "
                         'valor positivo indica piora. A suavização controla extremos de baixa amostra, mas não garante menor erro futuro; o valor de k requer nova avaliação.')
    return '\n\n'.join(lines)
