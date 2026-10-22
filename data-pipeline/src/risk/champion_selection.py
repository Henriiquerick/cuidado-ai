"""Predeclared consistency guardrails; recommendations only, no model promotion."""

from collections import defaultdict
from statistics import mean, median, pstdev

METRICS=('spearman','top_10_capture_percentage','top_20_capture_percentage','top_30_capture_percentage',
         'future_coverage_percentage','supported_cells','unsupported_future_events')


def stats(values):
    values=[v for v in values if v is not None]
    return {'valid_windows':len(values),'mean':mean(values) if values else None,'median':median(values) if values else None,
            'minimum':min(values) if values else None,'maximum':max(values) if values else None,
            'stddev':pstdev(values) if values else None}


def summarize_candidates(metrics, config):
    baseline={(r['view'],r['target'],r['window']):r for r in metrics if r['scenario']=='volume_rank'}
    groups=defaultdict(list)
    for row in metrics:
        groups[(row['view'],row['target'],row['scenario'])].append(row)
    summaries=[]
    tolerance=config['selection']['numeric_tolerance']
    for (view,target,candidate),rows in sorted(groups.items()):
        if len({r['window'] for r in rows})!=len(rows):
            raise ValueError('Duplicate candidate/window metric.')
        summary={'view':view,'target':target,'candidate':candidate,'windows':len(rows),'metrics':{},'joint_wins':0,'joint_losses':0,'mixed_or_tied':0}
        for name in METRICS:
            deltas=[]
            for row in rows:
                base=baseline[(view,target,row['window'])]
                if row['supported_cells']!=base['supported_cells'] or row['future_events_in_cohort']!=base['future_events_in_cohort']:
                    raise ValueError('Candidate/baseline cohorts must match.')
                deltas.append(row[name]-base[name] if row[name] is not None and base[name] is not None else None)
            summary['metrics'][name]={'absolute':stats([r[name] for r in rows]),'delta':stats(deltas),
                'wins':sum(d is not None and d>tolerance for d in deltas),
                'losses':sum(d is not None and d<-tolerance for d in deltas),
                'ties':sum(d is not None and abs(d)<=tolerance for d in deltas)}
        for row in rows:
            base=baseline[(view,target,row['window'])]
            if any(row[k] is None or base[k] is None for k in ('spearman','top_20_capture_percentage')):
                continue
            rho=row['spearman']-base['spearman']
            capture=row['top_20_capture_percentage']-base['top_20_capture_percentage']
            if rho>tolerance and capture>tolerance:
                summary['joint_wins']+=1
            elif rho<-tolerance and capture<-tolerance:
                summary['joint_losses']+=1
            else:
                summary['mixed_or_tied']+=1
        summary['eligible'],summary['rejection_reasons']=qualifies(summary,config['selection'])
        summaries.append(summary)
    return summaries


def qualifies(summary, policy):
    if summary['candidate']=='volume_rank':
        return False,['OFFICIAL_REFERENCE']
    reasons=[]
    metrics=summary['metrics']
    rho,top=metrics['spearman'],metrics['top_20_capture_percentage']
    if summary['windows']!=policy['required_windows'] or any(m['delta']['valid_windows']!=policy['required_windows'] for m in metrics.values()):
        reasons.append('INCOMPLETE_WINDOWS')
    for metric in (rho,top):
        if metric['wins']<policy['minimum_wins_each_primary_metric']:
            reasons.append('INCONSISTENT_PRIMARY_GAINS')
    if rho['delta']['median'] is None or rho['delta']['median']<policy['minimum_median_spearman_gain']:
        reasons.append('SMALL_MEDIAN_RANK_GAIN')
    if top['delta']['median'] is None or top['delta']['median']<policy['minimum_median_top20_gain_pp']:
        reasons.append('SMALL_MEDIAN_CAPTURE_GAIN')
    if rho['delta']['minimum'] is None or rho['delta']['minimum']<-policy['maximum_spearman_loss']:
        reasons.append('SEVERE_RANK_LOSS')
    if any(metrics[k]['delta']['minimum'] is None or metrics[k]['delta']['minimum']<-policy['maximum_capture_loss_pp']
           for k in ('top_10_capture_percentage','top_20_capture_percentage','top_30_capture_percentage')):
        reasons.append('SEVERE_CAPTURE_LOSS')
    return not reasons,sorted(set(reasons))


def recommendations(summaries, config):
    order={name:i for i,name in enumerate(config['selection']['candidate_order'])}
    def preference(s):
        rho,top=s['metrics']['spearman']['delta'],s['metrics']['top_20_capture_percentage']['delta']
        return (-s['joint_wins'], -(rho['minimum'] if rho['minimum'] is not None else -float('inf')),
                -(rho['median'] if rho['median'] is not None else -float('inf')),
                -(top['median'] if top['median'] is not None else -float('inf')),order[s['candidate']])
    results=[]
    for target,label in [('total','overall'),('phone_theft','theft'),('phone_robbery','robbery')]:
        candidates=[s for s in summaries if s['target']==target and s['view']=='r8_parent' and s['candidate']!='volume_rank']
        eligible=sorted([s for s in candidates if s['eligible']],key=preference)
        selected=eligible[0] if eligible else sorted(candidates,key=preference)[0] if candidates else None
        detail=sorted([s for s in summaries if s['target']==target and s['view']=='r9_native' and s['eligible']],key=preference)
        results.append({'target':label,'champion':'r8_parent/volume_rank','challenger':f"r8_parent/{selected['candidate']}" if selected else None,
            'recommendation':'RECOMMEND_CHALLENGER_FOR_REVIEW' if eligible else 'KEEP_CHAMPION',
            'challenger_eligible':bool(eligible),'reasons':selected['rejection_reasons'] if selected else ['NO_CANDIDATES'],
            'r9_detail_challenger':f"r9_native/{detail[0]['candidate']}" if detail else None,
            'r9_detail_recommendation':'RESEARCH_SUPPORTED_DETAIL_ONLY' if detail else 'NO_CONSISTENT_DETAIL_GAIN'})
    return results
