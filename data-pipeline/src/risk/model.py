"""Fit historical indices using training events only; no validation outcomes accepted."""

from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

import h3

from risk.math_utils import decayed_weight, log_positions, percentile_positions, smoothed_share

CONFIG_PATH = Path(__file__).with_name('config_v0.json')
CATEGORIES = ('phone_theft', 'phone_robbery')
PRECISIONS = ('EXACT', 'PERIOD_ONLY', 'UNKNOWN')


def load_config(path=CONFIG_PATH):
    config = json.loads(Path(path).read_text(encoding='utf-8'))
    dates = [date.fromisoformat(config[key]) for key in ('train_start', 'train_end', 'validation_start', 'validation_end')]
    if not dates[0] <= dates[1] < dates[2] <= dates[3]:
        raise ValueError('Training and validation must be ordered and disjoint.')
    if (config['baseline_resolution'], config['detail_resolution']) != (8, 9):
        raise ValueError('This version supports logical r9 to r8 hierarchy only.')
    support = config['support']
    if any(support[k] < 1 for k in ('minimum_sample_size', 'min_active_days', 'min_active_months')):
        raise ValueError('Support counts must be positive.')
    if any(not 0 < support[k] <= 1 for k in ('max_day_share', 'max_top3_day_share')):
        raise ValueError('Support concentration limits must be in (0,1].')
    if config['primary_scenario'] != 'volume_rank' or config['temporal_context'] != 'ALL_TIMES':
        raise ValueError('v0 primary is predeclared volume_rank in ALL_TIMES context.')
    if config['confidence_supported'] != 'MEDIUM' or config['confidence_unsupported'] != 'LOW':
        raise ValueError('This experimental version supports only MEDIUM/LOW evidence labels.')
    if config['primary_prior_strength'] not in config['composition_prior_strengths']:
        raise ValueError('Primary smoothing strength must be in the sensitivity grid.')
    if 90 not in config['recency_half_lives_days']:
        raise ValueError('The recency blend requires the declared 90-day scenario.')
    for key in ('composition_prior_strengths', 'recency_half_lives_days'):
        if not config[key] or any(type(v) is not int or v <= 0 for v in config[key]):
            raise ValueError('Smoothing and half-lives must be positive integers.')
    for key in ('recency_blend_weights', 'composition_blend_weights', 'top_fractions'):
        if any(not 0 < v < 1 for v in config[key]):
            raise ValueError('Weights and fractions must be in (0,1).')
    if not 0 < config['log_cap_quantile'] <= 1 or config['quantile_bins'] < 2:
        raise ValueError('Invalid quantile configuration.')
    return config


def summarize(events, config):
    days = Counter(e['occurrence_date'] for e in events)
    n = len(events)
    summary = {
        'sample_size': n,
        'active_days': len(days),
        'active_months': len({d.strftime('%Y-%m') for d in days}),
        'max_day_share': max(days.values(), default=0)/n if n else 0,
        'top3_day_share': sum(sorted(days.values(), reverse=True)[:3])/n if n else 0,
    }
    s = config['support']
    summary['sample_support'] = (n >= s['minimum_sample_size'] and len(days) >= s['min_active_days']
                                 and summary['active_months'] >= s['min_active_months']
                                 and summary['max_day_share'] <= s['max_day_share']
                                 and summary['top3_day_share'] <= s['max_top3_day_share'])
    return summary


def cell_features(events, config):
    end = date.fromisoformat(config['train_end'])
    features = summarize(events, config)
    features['category_support'] = {category: summarize([e for e in events if e['crime_category']==category], config) for category in CATEGORIES}
    features['precision_support'] = {precision: summarize([e for e in events if e['time_precision']==precision], config) for precision in PRECISIONS}
    features['recency'] = {str(half): sum(decayed_weight((end-e['occurrence_date']).days, half) for e in events)
                           for half in config['recency_half_lives_days']}
    features['time_precision_coverage'] = {precision: features['precision_support'][precision]['sample_size']/len(events) for precision in PRECISIONS}
    features['time_counts'] = {
        'EXACT': dict(sorted(Counter(str(e['occurrence_time'].hour) for e in events if e['time_precision']=='EXACT').items())),
        'PERIOD_ONLY': dict(sorted(Counter(e['occurrence_period'] for e in events if e['time_precision']=='PERIOD_ONLY').items())),
    }
    return features


def select_source(cell, features, allow_parent, support_key=None):
    candidates = [cell] + ([h3.cell_to_parent(cell, 8)] if allow_parent else [])
    for candidate in candidates:
        feature = features.get(candidate)
        if feature is None:
            continue
        support = feature if support_key is None else feature['category_support'][support_key]
        if support['sample_support']:
            return candidate
    return None


def scenario_scores(rows, config):
    eligible = [r for r in rows if r['sample_support']]
    ids = [r['h3_cell'] for r in eligible]
    if not ids:
        return {}
    volume = [r['spatial_volume_signal'] for r in eligible]
    rank = percentile_positions(volume)
    values = {'volume_rank': rank, 'volume_log': log_positions(volume, config['log_cap_quantile'])}
    for half in config['recency_half_lives_days']:
        values[f'recency_{half}'] = percentile_positions([r['recency_signal'][str(half)] for r in eligible])
    for weight in config['recency_blend_weights']:
        values[f'volume_recency_w{weight:g}'] = [(1-weight)*v + weight*r for v,r in zip(rank,values['recency_90'])]
    for strength in config['composition_prior_strengths']:
        composition = percentile_positions([r['composition_sensitivity'][str(strength)] for r in eligible])
        for weight in config['composition_blend_weights']:
            values[f'volume_composition_k{strength}_w{weight:g}'] = [(1-weight)*v+weight*c for v,c in zip(rank,composition)]
    values['diffuse_volume'] = percentile_positions([r['spatial_volume_signal']*r['temporal_signal'] for r in eligible])
    return {name: dict(zip(ids, scores)) for name,scores in values.items()}


def build_view(view, cells, features, global_share, config):
    rows = []
    for cell in cells:
        native = features.get(cell)
        source = select_source(cell, features, view=='r9_hierarchy')
        f = features.get(source)
        fallback = source is not None and source != cell
        divisor = h3.cell_to_children_size(source, 9) if fallback else 1
        evidence = f or native
        row = {'view':view, 'h3_cell':cell, 'source_cell':source,
               'spatial_level_used':h3.get_resolution(source) if source else None,
               'spatial_resolution_used':h3.get_resolution(source) if source else None,
               'fallback_used':fallback, 'sample_support':source is not None,
               'confidence':config['confidence_supported'] if source else config['confidence_unsupported'],
               'train_event_count':native['sample_size'] if native else 0,
               'historical_risk_index':None, 'theft_index':None, 'robbery_index':None,
               'temporal_modifier':1.0, 'temporal_context':'ALL_TIMES',
               'temporal_fallback':'ALL_TIMES_NO_HOUR_CONTEXT',
               'sample_size':evidence['sample_size'] if evidence else 0,
               'active_days':evidence['active_days'] if evidence else 0,
               'active_months':evidence['active_months'] if evidence else 0,
               'max_day_share':evidence['max_day_share'] if evidence else None,
               'top3_day_share':evidence['top3_day_share'] if evidence else None,
               'time_precision_coverage':evidence['time_precision_coverage'] if evidence else dict.fromkeys(PRECISIONS,0.0),
               'spatial_volume_signal':f['sample_size']/divisor if f else None,
               'recency_signal':{key:value/divisor for key,value in f['recency'].items()} if f else {},
               'temporal_signal':1-f['max_day_share'] if f else None,
               'crime_composition_signal':None, 'composition_sensitivity':{},
               'reasons':['ALL_TIMES_CONTEXT'], 'category_evidence':{}}
        if not source:
            row['reasons'] += ['LIMITED_LOCAL_SAMPLE','NO_SUPPORTED_SPATIAL_LEVEL']
        elif fallback:
            row['reasons'] += ['LIMITED_LOCAL_SAMPLE','USED_PARENT_CELL','UNIFORM_PARENT_ALLOCATION']
        if f:
            robberies = f['category_support']['phone_robbery']['sample_size']
            row['composition_sensitivity'] = {str(k):smoothed_share(robberies,f['sample_size'],global_share,k) for k in config['composition_prior_strengths']}
            row['crime_composition_signal'] = row['composition_sensitivity'][str(config['primary_prior_strength'])]
        for category, label in zip(CATEGORIES, ('theft','robbery')):
            category_source = select_source(cell,features,view=='r9_hierarchy',category)
            category_fallback = category_source is not None and category_source != cell
            support = features[category_source]['category_support'][category] if category_source else None
            category_divisor = h3.cell_to_children_size(category_source,9) if category_fallback else 1
            row[label+'_signal'] = support['sample_size']/category_divisor if support else None
            row['category_evidence'][label] = {'source_cell':category_source,
                'sample_size':support['sample_size'] if support else 0,
                'fallback_used':category_fallback, 'supported':support is not None}
        rows.append(row)
    scenarios = scenario_scores(rows,config)
    for label in ('theft','robbery'):
        supported = [r for r in rows if r[label+'_signal'] is not None]
        for row, index in zip(supported,percentile_positions([r[label+'_signal'] for r in supported])):
            row[label+'_index'] = index
    for row in rows:
        row['historical_risk_index'] = scenarios.get(config['primary_scenario'],{}).get(row['h3_cell'])
        if row['historical_risk_index'] is not None and row['historical_risk_index'] >= config['high_concentration_percentile']:
            row['reasons'].append('HIGH_HISTORICAL_CONCENTRATION')
    return rows,scenarios


def fit_model(training_events, config):
    """Reject out-of-window or not-yet-reported events before fitting any signal."""
    if not training_events:
        raise ValueError('Training population is empty.')
    training_events=sorted(training_events,key=lambda e:e['event_id'])
    start, end = (date.fromisoformat(config[k]) for k in ('train_start','train_end'))
    seen, groups = set(), defaultdict(list)
    for event in training_events:
        if event['event_id'] in seen:
            raise ValueError('Duplicate training event.')
        seen.add(event['event_id'])
        if not start <= event['occurrence_date'] <= end or event['report_date'] is None or not event['occurrence_date'] <= event['report_date'] <= end:
            raise ValueError('Training leakage: occurrence/registration outside the allowed window.')
        if event['criminal_risk_excluded'] is not False or event['crime_category'] not in CATEGORIES:
            raise ValueError('Ineligible criminal event.')
        if not h3.is_valid_cell(event['h3_cell']) or h3.get_resolution(event['h3_cell']) != 9:
            raise ValueError('Training requires validated r9 cells.')
        if event['time_precision'] not in PRECISIONS:
            raise ValueError('Unknown time precision.')
        if event['time_precision']=='EXACT' and event['occurrence_time'] is None:
            raise ValueError('EXACT requires an observed time.')
        if event['time_precision']=='PERIOD_ONLY' and not event['occurrence_period']:
            raise ValueError('PERIOD_ONLY requires an observed period.')
        groups[event['h3_cell']].append(event)
        groups[h3.cell_to_parent(event['h3_cell'],8)].append(event)
    features = {cell:cell_features(events,config) for cell,events in sorted(groups.items())}
    parents = sorted(cell for cell in features if h3.get_resolution(cell)==8)
    children = sorted(child for parent in parents for child in h3.cell_to_children(parent,9))
    share = sum(e['crime_category']=='phone_robbery' for e in training_events)/len(training_events)
    views,scenarios = {},{}
    for view,cells in [('r8_parent',parents),('r9_native',children),('r9_hierarchy',children)]:
        views[view],scenarios[view] = build_view(view,cells,features,share,config)
    return {'version':config['version'], 'training_events':len(training_events), 'global_robbery_share':share,
            'features':features, 'global_features':cell_features(training_events,config), 'views':views, 'scenarios':scenarios}


def temporal_context(model, cell, precision, bucket, config):
    """Same-precision local -> logical parent -> global -> neutral diagnostic.

    Not applied to the ALL_TIMES primary index or mixed across hour/period streams.
    """
    if precision not in PRECISIONS:
        raise ValueError('Unknown time precision.')
    if precision == 'UNKNOWN':
        return {'source':'NEUTRAL','modifier':1.0,'sample_size':0,'reason':'UNKNOWN_TIME_CONTEXT'}
    global_f = model['global_features']
    global_support = global_f['precision_support'][precision]
    if not global_support['sample_support']:
        return {'source':'NEUTRAL','modifier':1.0,'sample_size':global_support['sample_size'],'reason':'INSUFFICIENT_TEMPORAL_SAMPLE'}
    key = str(bucket)
    global_count = global_f['time_counts'][precision].get(key,0)
    if global_count == 0:
        return {'source':'NEUTRAL','modifier':1.0,'sample_size':0,'reason':'UNOBSERVED_TIME_BUCKET'}
    global_share = global_count/global_support['sample_size']
    candidates = [('LOCAL',cell)]
    if h3.get_resolution(cell)==9:
        candidates.append(('PARENT',h3.cell_to_parent(cell,8)))
    for level, candidate in candidates:
        feature = model['features'].get(candidate)
        if feature and feature['precision_support'][precision]['sample_support']:
            support = feature['precision_support'][precision]
            share = smoothed_share(feature['time_counts'][precision].get(key,0),support['sample_size'],global_share,config['primary_prior_strength'])
            return {'source':level,'modifier':share/global_share,'sample_size':support['sample_size'],'reason':'SAME_PRECISION_CONTEXT'}
    return {'source':'GLOBAL','modifier':1.0,'sample_size':global_support['sample_size'],'reason':'USED_GLOBAL_TEMPORAL_PROFILE'}
