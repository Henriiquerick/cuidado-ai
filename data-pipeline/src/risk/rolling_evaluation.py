"""Evaluate frozen origins, with category and time-precision cohorts kept separate."""

from collections import Counter, defaultdict
from datetime import date
import math

import h3

from risk.evaluation import future_counts, metric_row
from risk.rolling_model import TARGETS, bucket_space, time_bucket


def validate_future(events, origin):
    first,last=(date.fromisoformat(origin[k]) for k in ('validation_start','validation_end'))
    seen=set()
    for event in events:
        if event['event_id'] in seen or event['occurrence_date'] is None or not first<=event['occurrence_date']<=last:
            raise ValueError('Validation rows must be unique and inside the origin horizon.')
        seen.add(event['event_id'])
        if event['criminal_risk_excluded'] is not False or event['crime_category'] not in ('phone_theft','phone_robbery'):
            raise ValueError('Ineligible validation event.')


def evaluate_spatial(model, events, origin, config):
    validate_future(events,origin)
    metrics=[]
    for target,category in TARGETS.items():
        for view,trained in model['targets'][target]['views'].items():
            future=future_counts(events,8 if view=='r8_parent' else 9,category)
            grid=set(trained['grid'])
            covered=set(trained['scores']['volume_rank'])
            outside=sum(n for c,n in future.items() if c not in grid)
            unsupported=sum(n for c,n in future.items() if c not in covered)
            for candidate,scores in trained['scores'].items():
                row=metric_row(view,'category_native_support',candidate,target,scores,future,config,origin['validation_start'][:7])
                row.update({'train_end':origin['train_end'],'supported_cells':len(scores),'universe_cells':len(grid),
                            'unsupported_future_events':unsupported,'outside_universe_future_events':outside,
                            'within_universe_unsupported_future_events':unsupported-outside})
                if row['future_events_in_cohort']+unsupported!=sum(future.values()):
                    raise RuntimeError('Future event reconciliation failed.')
                metrics.append(row)
    return metrics


def distribution(counts, buckets, pseudocount):
    denominator=sum(counts.values())+pseudocount*len(buckets)
    return {b:(counts.get(b,0)+pseudocount)/denominator for b in buckets}


def shrink_distribution(counts, reference, strength):
    denominator=sum(counts.values())+strength
    return {b:(counts.get(b,0)+strength*share)/denominator for b,share in reference.items()}


def distribution_losses(predicted, observed):
    n=sum(observed.values())
    if not n:
        return None,None
    if set(observed)-set(predicted) or abs(sum(predicted.values())-1)>1e-10 or any(p<=0 for p in predicted.values()):
        raise ValueError('A complete positive categorical distribution is required.')
    log_loss=-sum(count*math.log(predicted[b]) for b,count in observed.items())/n
    tv=.5*sum(abs(predicted[b]-observed.get(b,0)/n) for b in predicted)
    return log_loss,tv


def fit_time_profile(target_model, precision, config):
    global_profile=target_model['global']['temporal'][precision]
    if not global_profile['support']['sample_support']:
        return None
    return distribution(global_profile['counts'],bucket_space(precision,config),config['temporal']['global_pseudocount_per_bucket'])


def evaluate_time_view(target_model, view, future, precision, config):
    trained=target_model['views'][view]
    grid=set(trained['grid'])
    reference=fit_time_profile(target_model,precision,config)
    supported={c for c,f in trained['features'].items() if f['temporal'][precision]['support']['sample_support']}
    rows=[]
    for cell,counts in sorted(future.items()):
        if cell not in grid or reference is None:
            continue
        local=cell in supported
        predicted=(shrink_distribution(trained['features'][cell]['temporal'][precision]['counts'],reference,config['temporal']['local_prior_strength'])
                   if local else reference)
        local_ll,local_tv=distribution_losses(predicted,counts)
        global_ll,global_tv=distribution_losses(reference,counts)
        rows.append({'n':sum(counts.values()),'local':local,'local_ll':local_ll,'global_ll':global_ll,
                     'local_tv':local_tv,'global_tv':global_tv})
    n=sum(r['n'] for r in rows)
    locally_supported=[r for r in rows if r['local']]
    local_n=sum(r['n'] for r in locally_supported)
    def weighted(key, selected):
        denominator=sum(r['n'] for r in selected)
        return sum(r['n']*r[key] for r in selected)/denominator if denominator else None
    result={'supported_local_cells':len(supported),'evaluated_cells':len(rows),'future_events':sum(sum(c.values()) for c in future.values()),
            'evaluated_events':n,'local_future_events':local_n,'global_fallback_events':n-local_n,
            'global_training_support':reference is not None,
            'unknown_future_bucket_events':sum(c.get(config['temporal']['unknown_period_bucket'],0) for c in future.values())}
    for key in ('local_ll','global_ll','local_tv','global_tv'):
        result[key]=weighted(key,rows)
        result['paired_'+key]=weighted(key,locally_supported)
    result['log_loss_delta']=result['local_ll']-result['global_ll'] if n else None
    result['paired_log_loss_delta']=result['paired_local_ll']-result['paired_global_ll'] if local_n else None
    result['future_coverage_percentage']=100*n/result['future_events'] if result['future_events'] else None
    result['unscored_future_events']=result['future_events']-n
    return result


def evaluate_temporal(model, events, origin, config):
    """Conditional time composition only; never changes a spatial index."""
    validate_future(events,origin)
    metrics=[]
    for target,category in TARGETS.items():
        for view in ('r8_parent','r9_native'):
            for precision in ('EXACT','PERIOD_ONLY'):
                future=defaultdict(Counter)
                for event in events:
                    if (category is None or event['crime_category']==category) and event['time_precision']==precision:
                        cell=h3.cell_to_parent(event['h3_cell'],8) if view=='r8_parent' else event['h3_cell']
                        future[cell][time_bucket(event,precision,config)]+=1
                row=evaluate_time_view(model['targets'][target],view,future,precision,config)
                metrics.append({'window':origin['validation_start'][:7],'train_end':origin['train_end'],
                                'target':target,'view':view,'precision':precision,**row})
    return metrics
