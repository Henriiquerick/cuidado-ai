"""Aggregate reporting for rolling-origin stability and conservative selection."""

from collections import defaultdict

from discovery.analyze_cellphones import table
from risk.champion_selection import stats
from risk.report import rows_table


def findings(results):
    lines=[]
    for decision in results['recommendations']:
        candidate=decision['challenger']
        if candidate is None:
            continue
        view,name=candidate.split('/')
        target={'overall':'total','theft':'phone_theft','robbery':'phone_robbery'}[decision['target']]
        summary=next(s for s in results['candidate_summaries'] if (s['view'],s['target'],s['candidate'])==(view,target,name))
        rho,cap=summary['metrics']['spearman'],summary['metrics']['top_20_capture_percentage']
        if rho['delta']['median'] is None or cap['delta']['median'] is None:
            lines.append(f"{decision['target']}: dados insuficientes para recomendar substituição do Champion.")
            continue
        lines.append(f"{decision['target']}, {name}: Spearman vence/perde {rho['wins']}/{rho['losses']} janelas; "
                     f"captura top 20 vence/perde {cap['wins']}/{cap['losses']}. Delta mediano: "
                     f"{rho['delta']['median']:+.4f} em Spearman e {cap['delta']['median']:+.4f} p.p. de captura. "
                     f"Piores deltas: {rho['delta']['minimum']:+.4f} e {cap['delta']['minimum']:+.4f} p.p., respectivamente. "
                     + ('Passa para revisão; o Champion oficial não é alterado automaticamente.' if decision['challenger_eligible']
                        else 'Não atende a todos os critérios: manter o Champion.'))
    return '\n\n'.join(lines)


def render_report(results,manifest):
    config=manifest['config']
    policy=config['selection']
    decisions=results['recommendations']
    parts=['# Rolling-Origin Backtesting — Champion/Challenger de celulares SSP-SP',
        f"Sprint 1.7, versão `{config['version']}`. Cinco origens expansivas, sem novas features de produto, modificadores horários, API, mobile ou serviços externos. Os índices representam posição relativa de concentração histórica; não probabilidade de vitimização.",
        '## Resultado para revisão humana',
        rows_table(decisions,[('target','Escopo'),('champion','Champion atual'),('challenger','Challenger em revisão'),('recommendation','Recomendação'),('challenger_eligible','Passa critérios')]),
        'KEEP_CHAMPION mantém a contagem histórica r8. RECOMMEND_CHALLENGER_FOR_REVIEW indica que o challenger passou os critérios declarados, sem promoção automática. Quando nenhum passa, o campo challenger identifica somente a hipótese exploratória melhor posicionada pelos critérios de desempate; não significa recomendação de adoção.',
        rows_table([{'target':r['target'],'reasons':', '.join(r['reasons']) or 'CONSISTENCY_GUARDRAILS_PASSED'} for r in decisions],[('target','Escopo'),('reasons','Critérios não atendidos / resultado')]),
        findings(results),
        '### Detalhe r9, separado do Champion r8',
        rows_table(decisions,[('target','Escopo'),('r9_detail_challenger','Challenger de detalhe'),('r9_detail_recommendation','Recomendação de detalhe')]),
        'A comparação r9 é contra volume_rank nativo r9 nas mesmas células. Correlações e captura de r8/r9 têm unidades espaciais e coberturas diferentes; não servem como competição direta para substituir o Champion r8. RESEARCH_SUPPORTED_DETAIL_ONLY é uma hipótese de detalhe com suporte próprio. r9_hierarchy uniforme não é ajustado, avaliado ou selecionado nesta sprint.',
        '## Protocolo fixado antes dos resultados',
        f"Champion oficial: r8_parent/volume_rank, ordinalmente equivalente à contagem histórica. Challengers r8: recency_30, recency_90 e misturas de volume com recência de {config['blend_half_life_days']} dias, pesos {config['blend_weights']}. Challengers r9 nativo: recency_30 e recency_90; contagem nativa é referência local. Não são ajustados pesos na validação.",
        f"Treino começa em {config['train_start']}. Cada origem refaz suporte, universo, ranks, quantis, massas de recência, prior de composição global, perfis temporais e confidence. Não se carregam estimadores, universo ou vocabulário aprendidos numa origem posterior.",
        rows_table([{'window':o['window'],'train_end':o['train_end'],'validation_start':o['validation_start'],'validation_end':o['validation_end'],
            'training_events':o['training_events'],'validation_events':o['validation_events'],'late':o['split_counts'].get('train_late_registration',0),
            'missing':o['split_counts'].get('train_missing_registration',0),'inconsistent':o['split_counts'].get('train_inconsistent_registration',0),
            'prior':o['global_robbery_prior'],'late_labels':o['validation_registered_after_horizon']} for o in results['origins']],
            [('window','Mês futuro'),('train_end','Fim treino'),('training_events','Treino disponível'),('validation_events','Validação'),
             ('late','Excluídos: registro tardio'),('missing','Registro ausente'),('inconsistent','Registro inconsistente'),('prior','Prior de roubo'),('late_labels','Rótulos registrados após mês futuro')]),
        'Treino exige data de ocorrência dentro da janela e todas as datas de registro preenchidas, com maior report_datetime até 23:59:59… do corte (comparação inclusiva por data local da fonte). Se a maior data de registro antecede a ocorrência, o evento também é excluído. Um registro tardio pode entrar em uma origem posterior quando se torna disponível, mas nunca retroage. A função de ajuste rejeita ocorrências ou registros posteriores ao corte e IDs repetidos.',
        'Os rótulos do mês seguinte usam ocorrências desse mês observadas no snapshot atual, inclusive registros posteriores ao fim do mês; isso afeta a maturidade dos rótulos, não os sinais de treino. A tabela identifica esses casos. Agosto pode ter menor maturidade, pois a fonte termina nesse mês. Não são usados rótulos futuros para decidir suporte ou construir o universo.',
        '## Geografia, categoria e confidence',
        'A elegibilidade e a geografia são revalidadas contra os canônicos, mantendo o envelope e as exclusões da Sprint 1.4. Toda célula r8 é parent lógico de r9; não há r8_direct. Em cada origem e alvo, o universo r8 são os parents ocupados no treino daquele alvo; o r9 contém todos os filhos desses parents. Células futuras fora desse universo permanecem na contagem de eventos sem cobertura.',
        rows_table([config['support']],[('minimum_sample_size','n mínimo'),('min_active_days','Dias ativos mínimos'),('min_active_months','Meses ativos mínimos'),('max_day_share','Máximo em 1 dia'),('max_top3_day_share','Máximo em 3 dias')]),
        'Para total, phone_theft e phone_robbery, o ajuste usa somente os eventos do próprio alvo. Suporte, recência, ranks, perfis e confidence da categoria são recalculados; não se herda confidence do total. MEDIUM indica que a célula atende ao predicado de suporte; LOW indica que não atende. Não se emite HIGH. Os Parquets preservam n, dias/meses ativos, concentração diária e cobertura EXACT/PERIOD_ONLY/UNKNOWN. Confidence não depende do valor do índice.',
        'Fórmulas mantidas: rank = 100×(midrank−0,5)/M; R_h = soma de 2^(−idade/h), com idade desde a ocorrência até o corte; blend = (1−w)×rank(n)+w×rank(R_90). Quantis interpolados são recalculados e guardados para auditoria; não entram no índice principal. O prior global de composição também é refeito e auditado, sem ponderar o score. Nenhuma alocação uniforme de parent é usada.',
        '## Critérios de consistência e seleção',
        f"Exigem-se as {policy['required_windows']} janelas válidas, ganho positivo de Spearman em pelo menos {policy['minimum_wins_each_primary_metric']} janelas e ganho de captura top 20 em pelo menos {policy['minimum_wins_each_primary_metric']} janelas. Ganhos medianos mínimos: {policy['minimum_median_spearman_gain']} em Spearman e {policy['minimum_median_top20_gain_pp']} ponto percentual na captura top 20. Veto se alguma janela perder mais de {policy['maximum_spearman_loss']} em Spearman ou mais de {policy['maximum_capture_loss_pp']} p.p. em qualquer captura top 10/20/30.",
        'Esses limites são regras conservadoras de revisão, fixadas na configuração antes da execução; não são níveis de significância estatística. Candidatos aprovados são ordenados por vitórias simultâneas nas duas métricas primárias, melhor pior delta de Spearman, mediana do delta de Spearman e mediana do delta top 20; persistindo empate, usa-se a ordem declarada na configuração. A média nunca escolhe sozinha o vencedor. Sem aprovação, o Champion permanece.',
        'Spearman usa ranks médios e retorna indefinido para vetores constantes ou poucas células. Todas as células suportadas são avaliadas, inclusive as sem eventos futuros. Captura top 10/20/30 usa fração das células suportadas e alocação fracionária de empates, sem desempate por resultado futuro ou ID H3. O denominador é todo o volume futuro do alvo, incluindo células sem suporte e fora do universo. unsupported_future_events inclui ambos; sua parcela fora do universo está separada no JSON.',
        'Cada candidato compartilha exatamente o suporte e a cobertura de sua referência nativa naquela origem/alvo. A comparação de melhorias é pareada. Desvio-padrão entre janelas é populacional e apenas descritivo; treinos sobrepostos tornam as cinco avaliações dependentes.',
        '## Resultados por janela e candidato']
    for target in ('total','phone_theft','phone_robbery'):
        parts += [f'### {target}',rows_table([r for r in results['spatial_metrics'] if r['target']==target],
            [('window','Mês futuro'),('view','Nível'),('scenario','Candidato'),('spearman','Spearman'),('top_10_capture_percentage','% top 10'),
             ('top_20_capture_percentage','% top 20'),('top_30_capture_percentage','% top 30'),('future_coverage_percentage','% cobertura'),
             ('supported_cells','Células suportadas'),('unsupported_future_events','Eventos sem suporte')])]
    parts += ['## Estabilidade entre as cinco janelas',
        'Vitórias/perdas são contadas por métrica com tolerância numérica de 1e−12; misturas de sinais positivos/negativos não são ocultadas. Estatísticas absolutas e deltas pareados são mostrados separadamente. O JSON contém a mesma análise completa para top 10, top 30, cobertura, células e eventos sem suporte.']
    for metric,label in [('spearman','Spearman'),('top_20_capture_percentage','Captura top 20 (%)')]:
        absolute,changes=[],[]
        for s in results['candidate_summaries']:
            m=s['metrics'][metric]
            common={'target':s['target'],'view':s['view'],'candidate':s['candidate']}
            absolute.append(common|m['absolute'])
            changes.append(common|m['delta']|{'wins':m['wins'],'losses':m['losses'],'ties':m['ties'],'joint_wins':s['joint_wins'],'eligible':s['eligible']})
        parts += [f'### {label}: valores absolutos',rows_table(absolute,[('target','Alvo'),('view','Nível'),('candidate','Candidato'),
                    ('minimum','Pior'),('mean','Média'),('median','Mediana'),('maximum','Melhor'),('stddev','Desvio-padrão')]),
                  f'### {label}: diferenças contra contagem nativa',rows_table(changes,[('target','Alvo'),('view','Nível'),('candidate','Candidato'),
                    ('wins','Vitórias'),('losses','Perdas'),('ties','Empates'),('minimum','Pior delta'),('mean','Delta médio'),('median','Delta mediano'),
                    ('stddev','Desvio dos deltas'),('joint_wins','Vitórias nas 2 métricas'),('eligible','Passa critérios')])]
    parts += ['## Perfis temporais, sem aplicação ao índice',
        'Cada perfil é ajustado por origem, categoria, resolução e precisão. EXACT usa somente 24 horas observadas; PERIOD_ONLY usa as quatro categorias normalizadas já definidas na canonicalização, mais __OTHER__ para categoria inesperada. O vocabulário é fixo antes do treino, não extraído da validação. UNKNOWN é contado e excluído desta avaliação, sem imputação. Não se misturam precisões.',
        f"Referência global da mesma categoria/precisão: q_b=(n_b+α)/(N+αB), com α={config['temporal']['global_pseudocount_per_bucket']} por bucket. Perfil local, quando sua amostra por precisão atende ao mesmo predicado de suporte: p_b=(n_local,b+k×q_b)/(n_local+k), k={config['temporal']['local_prior_strength']}. Caso contrário, usa-se q_b explicitamente. Sem suporte global, o perfil fica indisponível. Não há fallback espacial uniforme nem conversão de período em hora.",
        'Log loss = −média de log natural da participação prevista do bucket observado no mês futuro; menor é melhor. Distância TV = metade da soma das diferenças absolutas entre distribuições prevista e observada. As métricas por célula são ponderadas pelo volume futuro. São medidas da distribuição condicional de horário/período entre ocorrências, não probabilidades de crime. TV também sofre com ruído de poucas observações futuras.',
        'Global e local suavizado são comparados nos mesmos eventos futuros dentro do universo de treino. A avaliação inclui fallback global explícito, e também mede separadamente o subconjunto com suporte local para não esconder a cobertura pequena. A distribuição temporal e seus erros nunca alteram o ranking espacial.']
    for precision in ('EXACT','PERIOD_ONLY'):
        parts += [f'### {precision}',rows_table([r for r in results['temporal_metrics'] if r['precision']==precision],
            [('window','Mês'),('target','Alvo'),('view','Nível'),('supported_local_cells','Células locais'),('local_future_events','Eventos locais'),
             ('global_fallback_events','Eventos via global'),('unscored_future_events','Sem perfil'),('global_ll','Log loss global'),('local_ll','Log loss local/global'),
             ('paired_log_loss_delta','Delta LL só locais'),('global_tv','TV global'),('local_tv','TV local/global')])]
    temporal_groups=defaultdict(list)
    for row in results['temporal_metrics']:
        temporal_groups[(row['target'],row['view'],row['precision'])].append(row)
    temporal_summary=[]
    for (target,view,precision),rows in sorted(temporal_groups.items()):
        deltas=[r['paired_log_loss_delta'] for r in rows]
        temporal_summary.append({'target':target,'view':view,'precision':precision,**stats(deltas),
            'wins':sum(d is not None and d < -policy['numeric_tolerance'] for d in deltas),
            'losses':sum(d is not None and d > policy['numeric_tolerance'] for d in deltas)})
    parts += ['### Consistência temporal no subconjunto local',
        'Delta negativo de log loss favorece o perfil local; positivo favorece a referência global. O maior delta é o pior resultado temporal.',
        rows_table(temporal_summary,[('target','Alvo'),('view','Nível'),('precision','Precisão'),('wins','Vitórias locais'),('losses','Perdas locais'),
            ('valid_windows','Janelas válidas'),('mean','Delta médio'),('median','Delta mediano'),('maximum','Pior delta'),('stddev','Desvio')]),
        'Nenhum ganho temporal autoriza aplicar modificadores ao índice principal nesta sprint. Perdas recorrentes favorecem manter a referência global da mesma precisão. Os resultados são condicionais à cobertura local reportada; um bom resultado em poucas células não demonstra utilidade em toda a capital.',
        '## Leakage, limitações e reprodução',
        'Auditoria por origem concilia os splits e as contagens futuras entre SQL em memória e Python. O modelo é congelado por hash antes de avaliar o mês futuro e conferido depois. Testes artificiais alteram e adicionam dados posteriores, mudam a ordem das origens, verificam datas de registro no corte e comparam hashes por origem. Resultados internos são determinísticos, sem relógio de execução no modelo.',
        'O backtest continua retrospectivo: o mesmo snapshot pode conter revisões posteriores de BO e geocodificação que a data original de registro não revela. Os critérios de suporte foram explorados na Sprint 1.5; julho/agosto e hipóteses de recência já foram vistos na Sprint 1.6. Rolling origin testa estabilidade de forma mais ampla, mas não transforma meses já explorados em teste intocado. A seleção e a avaliação nestas cinco janelas não constituem confirmação externa de um vencedor.',
        'As janelas compartilham treino, as células têm dependência espacial e a cobertura muda conforme a amostra cresce. Não se atribui significância formal aos ganhos. Persistem subnotificação, maturidade desigual dos rótulos e ausência de denominador de exposição. O índice permanece relativo, sem rótulos públicos de segurança.',
        'Recomendações aprovadas exigem revisão humana e confirmação em novas janelas ou snapshots realmente disponíveis em cada corte. Resultados negativos e razões de rejeição ficam preservados. r9, quando promissor, permanece pesquisa de detalhe com cobertura e suporte próprios; r9_hierarchy uniforme permanece fora dos candidatos.',
        'Execução: `python data-pipeline/src/risk/run_backtest.py`. Testes: `python -m unittest discover -s data-pipeline/tests -v`. Configuração: `data-pipeline/src/risk/config_backtest.json`. Bibliotecas existentes h3/pyarrow e biblioteca padrão; nenhuma nova dependência.',
        'Saídas internas ignoradas pelo Git em `data/processed/risk/backtest/`: cell_evidence.parquet, candidate_scores.parquet, temporal_profiles.parquet, backtest_results.json e manifest.json. Evidências incluem células sem suporte; scores incluem somente células suportadas. Perfis guardam participações previstas e contagens de treino, sem linhas individuais SSP. O relatório não publica IDs de células nem ranking de locais.',
        table(['Entrada','SHA-256'],sorted(manifest['input_sha256'].items())),
        table(['Mês futuro','Modelo congelado SHA-256'],sorted(manifest['origin_model_sha256'].items())),
        table(['Saída','SHA-256'],sorted(manifest['output_sha256'].items())),
        f"Configuração SHA-256: `{manifest['config_sha256']}`. O manifest inclui parâmetros integrais, versões e hashes de código, SQL, entradas e saídas. Os dados brutos e os artefatos das sprints anteriores são preservados. Sem commit automático."]
    return '\n\n'.join(parts)+'\n'
