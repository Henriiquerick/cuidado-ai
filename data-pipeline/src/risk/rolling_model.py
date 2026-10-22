"""Training-only native r8/r9 models, independently refit for each origin and target."""

from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

import h3

from normalization.cellphones import KNOWN_PERIODS, normalize_text
from risk.math_utils import decayed_weight, percentile_positions, quantile
from risk.model import summarize
from risk.run_v0 import assign_split, digest_json

CONFIG_PATH = Path(__file__).with_name('config_backtest.json')
TARGETS = {'total':None, 'phone_theft':'phone_theft', 'phone_robbery':'phone_robbery'}


def load_config(path=CONFIG_PATH):
    config=json.loads(Path(path).read_text(encoding='utf-8'))
    start=date.fromisoformat(config['train_start'])
    previous=None
    for origin in config['origins']:
        end,first,last=(date.fromisoformat(origin[k]) for k in ('train_end','validation_start','validation_end'))
        if not start<=end<first<=last or first!=end+timedelta(days=1) or (previous and first<=previous):
            raise ValueError('Origins must be ordered, disjoint validation windows following training.')
        previous=last
    if len(config['origins'])!=config['selection']['required_windows']:
        raise ValueError('Selection requires every configured origin.')
    support=config['support']
    if any(type(support[k]) is not int or support[k]<1 for k in ('minimum_sample_size','min_active_days','min_active_months')):
        raise ValueError('Invalid support sample counts.')
    if any(not 0<support[k]<=1 for k in ('max_day_share','max_top3_day_share')):
        raise ValueError('Invalid support concentration thresholds.')
    if config['recency_half_lives_days']!=[30,90] or config['blend_half_life_days'] not in config['recency_half_lives_days']:
        raise ValueError('This experiment compares predeclared 30/90-day recency.')
    if any(not 0<w<1 for w in config['blend_weights']) or any(not 0<q<1 for q in config['train_quantiles']):
        raise ValueError('Weights and quantiles must be in (0,1).')
    if config['top_fractions']!=[.1,.2,.3]:
        raise ValueError('Selection guardrails require top 10/20/30 captures.')
    if any(config['temporal'][k]<=0 for k in ('global_pseudocount_per_bucket','local_prior_strength')):
        raise ValueError('Temporal smoothing strengths must be positive.')
    selection=config['selection']
    if not 1<=selection['minimum_wins_each_primary_metric']<=selection['required_windows']:
        raise ValueError('Invalid consistency threshold.')
    if any(selection[k]<0 for k in ('minimum_median_spearman_gain','minimum_median_top20_gain_pp',
                                   'maximum_spearman_loss','maximum_capture_loss_pp','numeric_tolerance')):
        raise ValueError('Selection guardrails must be nonnegative.')
    if config['confidence_supported']!='MEDIUM' or config['confidence_unsupported']!='LOW':
        raise ValueError('Only experimental evidence labels MEDIUM/LOW are supported.')
    expected={'recency_30','recency_90',*[f'volume_recency_w{w:g}' for w in config['blend_weights']]}
    if len(selection['candidate_order'])!=len(expected) or set(selection['candidate_order'])!=expected:
        raise ValueError('Candidate order must cover the predeclared challengers exactly once.')
    return config


def split_origin(events, origin, config):
    settings={'train_start':config['train_start'],**origin}
    train,validation=[],[]
    audit=Counter()
    for event in sorted(events,key=lambda e:e['event_id']):
        split=assign_split(event,settings)
        audit[split]+=1
        if split=='train':
            train.append(event)
        elif split=='validation':
            validation.append(event)
    return train,validation,dict(sorted(audit.items()))


def time_bucket(event, precision, config):
    if event['time_precision']!=precision:
        raise ValueError('Temporal streams cannot be mixed.')
    if precision=='EXACT':
        if event['occurrence_time'] is None:
            raise ValueError('EXACT requires an observed time.')
        return str(event['occurrence_time'].hour)
    if precision=='PERIOD_ONLY':
        period=normalize_text(event['occurrence_period']).lower() if event['occurrence_period'] else ''
        return period if period in KNOWN_PERIODS else config['temporal']['unknown_period_bucket']
    raise ValueError('UNKNOWN is not a modeled time distribution.')


def bucket_space(precision, config):
    return [str(i) for i in range(24)] if precision=='EXACT' else sorted(KNOWN_PERIODS)+[config['temporal']['unknown_period_bucket']]


def describe(events, end, config):
    result=summarize(events,config)
    daily=Counter(e['occurrence_date'] for e in events)
    result['recency']={str(h):sum(n*decayed_weight((end-day).days,h) for day,n in sorted(daily.items())) for h in config['recency_half_lives_days']}
    result['precision_counts']=dict(Counter(e['time_precision'] for e in events))
    result['temporal']={}
    for precision in ('EXACT','PERIOD_ONLY'):
        subset=[e for e in events if e['time_precision']==precision]
        result['temporal'][precision]={'support':summarize(subset,config),
            'counts':dict(sorted(Counter(time_bucket(e,precision,config) for e in subset).items()))}
    return result


def native_view(grid, features, resolution, config):
    supported=[cell for cell in grid if cell in features and features[cell]['sample_support']]
    counts=[features[cell]['sample_size'] for cell in supported]
    scores={'volume_rank':dict(zip(supported,percentile_positions(counts)))}
    for half in config['recency_half_lives_days']:
        scores[f'recency_{half}']=dict(zip(supported,percentile_positions([features[c]['recency'][str(half)] for c in supported])))
    if resolution==8:
        for weight in config['blend_weights']:
            scores[f'volume_recency_w{weight:g}']={c:(1-weight)*scores['volume_rank'][c]+weight*scores[f"recency_{config['blend_half_life_days']}"][c] for c in supported}
    return {'grid':grid,'features':features,'scores':scores,
            'train_quantiles':{str(q):quantile(counts,q) if counts else None for q in config['train_quantiles']}}


def fit_origin(training_events, origin, config):
    """Accept only as-of training rows. No held-out events or future vocabulary."""
    start,end=date.fromisoformat(config['train_start']),date.fromisoformat(origin['train_end'])
    training_events=sorted(training_events,key=lambda e:e['event_id'])
    seen=set()
    for event in training_events:
        if (event['event_id'] in seen or event['occurrence_date'] is None or not start<=event['occurrence_date']<=end
                or event['report_date'] is None or not event['occurrence_date']<=event['report_date']<=end):
            raise ValueError('Training leakage or duplicate event at this origin.')
        seen.add(event['event_id'])
        if (event['criminal_risk_excluded'] is not False or event['crime_category'] not in ('phone_theft','phone_robbery')
                or not h3.is_valid_cell(event['h3_cell']) or h3.get_resolution(event['h3_cell'])!=9):
            raise ValueError('Ineligible spatial training event.')
        if event['time_precision'] not in ('EXACT','PERIOD_ONLY','UNKNOWN'):
            raise ValueError('Invalid time precision.')
    result={'train_start':config['train_start'],'train_end':origin['train_end'],
            'training_events':len(training_events),'training_ids_sha256':digest_json(sorted(seen)),
            'latest_training_report':max((e['report_date'] for e in training_events),default=None),
            'global_robbery_prior':sum(e['crime_category']=='phone_robbery' for e in training_events)/len(training_events) if training_events else None,
            'targets':{}}
    result['latest_training_report']=result['latest_training_report'].isoformat() if result['latest_training_report'] else None
    for target,category in TARGETS.items():
        rows=[e for e in training_events if category is None or e['crime_category']==category]
        grouped=defaultdict(list)
        for event in rows:
            grouped[event['h3_cell']].append(event)
            grouped[h3.cell_to_parent(event['h3_cell'],8)].append(event)
        features={cell:describe(values,end,config) for cell,values in sorted(grouped.items())}
        parents=sorted(c for c in features if h3.get_resolution(c)==8)
        children=sorted(c for p in parents for c in h3.cell_to_children(p,9))
        result['targets'][target]={'training_events':len(rows),'global':describe(rows,end,config),'views':{
            'r8_parent':native_view(parents,{c:f for c,f in features.items() if h3.get_resolution(c)==8},8,config),
            'r9_native':native_view(children,{c:f for c,f in features.items() if h3.get_resolution(c)==9},9,config)}}
    return result
