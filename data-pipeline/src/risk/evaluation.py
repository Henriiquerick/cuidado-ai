"""Read frozen model outputs and compare against held-out counts; never refit."""

from collections import Counter
from datetime import date

import h3

from risk.math_utils import fractional_band, smoothed_share, spearman


def future_counts(events, resolution, category=None):
    return Counter((h3.cell_to_parent(e['h3_cell'],8) if resolution==8 else e['h3_cell'])
                   for e in events if category is None or e['crime_category']==category)


def metric_row(view, cohort, scenario, target, scores, counts, config, window='validation'):
    cells = sorted(scores)
    x, y = [scores[c] for c in cells], [counts[c] for c in cells]
    total = sum(counts.values())
    result = {'view':view,'cohort':cohort,'scenario':scenario,'target':target,'window':window,
              'cells':len(cells),'future_events_in_cohort':sum(y),'total_future_events':total,
              'future_coverage_percentage':100*sum(y)/total if total else None,
              'spearman':spearman(x,y)}
    for fraction in config['top_fractions']:
        events = fractional_band(x,y,0,fraction)['future_events']
        result[f'top_{round(100*fraction)}_capture_percentage'] = 100*events/total if total else None
    return result


def evaluate(model, validation_events, config):
    start,end=(date.fromisoformat(config[k]) for k in ('validation_start','validation_end'))
    seen=set()
    for event in validation_events:
        if event['event_id'] in seen or not start<=event['occurrence_date']<=end:
            raise ValueError('Validation requires unique events inside the held-out window.')
        seen.add(event['event_id'])
        if event['criminal_risk_excluded'] is not False or event['crime_category'] not in ('phone_theft','phone_robbery'):
            raise ValueError('Ineligible validation event.')
    metrics, bins, coverage, monthly = [],[],[],[]
    for view,rows in model['views'].items():
        resolution = 8 if view=='r8_parent' else 9
        population = {r['h3_cell']:r for r in rows}
        supported = {cell:row for cell,row in population.items() if row['sample_support']}
        counts = future_counts(validation_events,resolution)
        coverage.append({'view':view, 'universe_cells':len(rows), 'train_occupied_cells':sum(r['train_event_count']>0 for r in rows),
            'supported_cells':len(supported), 'fallback_cells':sum(r['fallback_used'] for r in rows),
            'unsupported_cells':len(rows)-len(supported),
            'future_events_outside_training_grid':sum(n for c,n in counts.items() if c not in population),
            'future_events_unsupported':sum(n for c,n in counts.items() if c in population and c not in supported),
            'future_events_supported':sum(counts[c] for c in supported),
            'future_events_using_parent':sum(counts[r['h3_cell']] for r in rows if r['fallback_used']),
            'supported_cells_with_zero_future_events':sum(counts[c]==0 for c in supported),
            'count_sufficient_but_temporal_failure':sum(r['train_event_count']>=config['support']['minimum_sample_size'] and not model['features'][r['h3_cell']]['sample_support'] for r in rows if r['h3_cell'] in model['features'])})
        for target,category in [('total',None),('theft','phone_theft'),('robbery','phone_robbery')]:
            future = future_counts(validation_events,resolution,category)
            native = {cell:(row['train_event_count'] if category is None else model['features'].get(cell,{}).get('category_support',{}).get(category,{}).get('sample_size',0)) for cell,row in population.items()}
            metrics.append(metric_row(view,'full_training_grid','train_event_count' if category is None else 'train_category_count',target,native,future,config))
            metrics.append(metric_row(view,'supported','train_event_count',target,{c:r['train_event_count'] for c,r in supported.items()},future,config))
            if category:
                metrics.append(metric_row(view,'supported','train_category_count',target,{c:native[c] for c in supported},future,config))
            for scenario,scores in model['scenarios'][view].items():
                metrics.append(metric_row(view,'supported',scenario,target,scores,future,config))
            if category:
                category_scores = {c:r[target+'_index'] for c,r in population.items() if r[target+'_index'] is not None}
                metrics.append(metric_row(view,'category_supported',target+'_index',target,category_scores,future,config))
                metrics.append(metric_row(view,'category_supported','train_category_count',target,{c:native[c] for c in category_scores},future,config))
        for scenario in ('volume_rank','train_event_count'):
            scores = (model['scenarios'][view].get(scenario,{}) if scenario!='train_event_count'
                      else {c:r['train_event_count'] for c,r in supported.items()})
            cells = sorted(scores)
            for i in range(config['quantile_bins']):
                band = fractional_band([scores[c] for c in cells],[counts[c] for c in cells],i/config['quantile_bins'],(i+1)/config['quantile_bins'])
                bins.append({'view':view,'scenario':scenario,'decile_from_highest':i+1,**band,
                             'future_events_per_cell':band['future_events']/band['weighted_cells'] if band['weighted_cells'] else None})
            for month in sorted({e['occurrence_date'].strftime('%Y-%m') for e in validation_events}):
                subset = [e for e in validation_events if e['occurrence_date'].strftime('%Y-%m')==month]
                for target,category in [('total',None),('theft','phone_theft'),('robbery','phone_robbery')]:
                    monthly.append(metric_row(view,'supported',scenario,target,scores,future_counts(subset,resolution,category),config,month))
    return {'metrics':metrics,'deciles':bins,'coverage':coverage,'monthly_metrics':monthly,
            'composition_validation':evaluate_composition(model,validation_events,config)}


def evaluate_composition(model, events, config):
    results = []
    for resolution in (8,9):
        counts, robberies = future_counts(events,resolution), future_counts(events,resolution,'phone_robbery')
        for cohort in ('supported','below_minimum'):
            cells = [c for c,f in model['features'].items() if h3.get_resolution(c)==resolution and counts[c]>0
                     and (f['sample_support'] if cohort=='supported' else f['sample_size']<config['support']['minimum_sample_size'])]
            for variant in ['global_train','raw_train',*config['composition_prior_strengths']]:
                error, weight = 0, sum(counts[c] for c in cells)
                for cell in cells:
                    f=model['features'][cell]
                    r,n=f['category_support']['phone_robbery']['sample_size'],f['sample_size']
                    estimate = (model['global_robbery_share'] if variant=='global_train' else r/n if variant=='raw_train'
                                else smoothed_share(r,n,model['global_robbery_share'],variant))
                    error += counts[cell]*abs(estimate-robberies[cell]/counts[cell])
                results.append({'resolution':resolution,'cohort':cohort,'variant':str(variant),'cells':len(cells),
                                'future_events':weight,'weighted_absolute_composition_error':error/weight if weight else None})
    return results
