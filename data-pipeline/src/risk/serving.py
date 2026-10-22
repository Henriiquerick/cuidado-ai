"""Private engine-to-serving adapter; analytical fields never cross the boundary."""

from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

from risk.rolling_model import fit_origin, split_origin
from risk.serving_contract import SCOPES, validate_snapshot

CONFIG_PATH = Path(__file__).with_name('config_serving_v1.json')
TARGETS = {'overall': 'total', 'theft': 'phone_theft', 'robbery': 'phone_robbery'}
CONCENTRATION_CODES = {'overall': 'HIGH_HISTORICAL_CONCENTRATION',
                       'theft': 'RECENT_THEFT_CONCENTRATION',
                       'robbery': 'RECENT_ROBBERY_CONCENTRATION'}


def load_config():
    config = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    approved = {'overall': 'volume_rank', 'theft': 'recency_90', 'robbery': 'volume_recency_w0.5'}
    if (config['models'] != approved or config['spatial_view'] != 'r8_parent'
            or config['h3_resolution'] != 8 or config['temporal_modifier_enabled'] is not False):
        raise ValueError('Serving v1 must use the approved r8 models without temporal modifiers.')
    support = config['support']
    if any(type(support[k]) is not int or support[k] < 1 for k in ('minimum_sample_size', 'min_active_days', 'min_active_months')):
        raise ValueError('Invalid sample support configuration.')
    if any(not 0 < support[k] <= 1 for k in ('max_day_share', 'max_top3_day_share')):
        raise ValueError('Invalid temporal support configuration.')
    if (config['recency_half_lives_days'] != [90] or config['blend_weights'] != [0.5]
            or config['blend_half_life_days'] != 90 or not 0 <= config['concentration_reason_minimum_index'] <= 100):
        raise ValueError('Unexpected approved model parameters.')
    return config


def training_settings(reference_start, reference_end):
    start, end = date.fromisoformat(reference_start), date.fromisoformat(reference_end)
    if start > end:
        raise ValueError('reference_start must not follow reference_end.')
    # The shared availability selector requires a disjoint future interval.
    # These labels are never used for model fitting or serving output.
    following = (end + timedelta(days=1)).isoformat()
    return {'train_start': start.isoformat(), 'train_end': end.isoformat(),
            'validation_start': following, 'validation_end': following}


def build_snapshot(events, metadata, config):
    settings = training_settings(metadata['reference_start'], metadata['reference_end'])
    engine_config = config | {'train_start': settings['train_start']}
    training, _, audit = split_origin(events, settings, engine_config)
    if not training:
        raise ValueError('No eligible events available within the reference period.')
    model = fit_origin(training, settings, engine_config)
    rows = project_model(model, metadata, config)
    audit = dict(audit)
    audit['outside_reference_period'] = audit.pop('outside_windows', 0) + audit.pop('validation', 0)
    return rows, model, audit


def project_model(model, metadata, config):
    """Explicit allowlist projection, with independent category availability."""
    if (model['train_start'], model['train_end']) != (metadata['reference_start'], metadata['reference_end']):
        raise ValueError('Model and snapshot reference periods differ.')
    views = {scope: model['targets'][target]['views'][config['spatial_view']]
             for scope, target in TARGETS.items()}
    rows = []
    for cell in views['overall']['grid']:
        total = views['overall']['features'][cell]
        row = {key: metadata[key] for key in ('generated_at', 'reference_start', 'reference_end', 'model_version', 'data_version')}
        row.update({'contract_version': config['contract_version'], 'reasons_version': config['reasons_version'],
                    'h3_cell': cell, 'h3_resolution': config['h3_resolution'],
                    **{key: total[key] for key in ('sample_size', 'active_days', 'active_months')}, 'reasons': {}})
        for scope in SCOPES:
            view = views[scope]
            evidence = view['features'].get(cell)
            supported = bool(evidence and evidence['sample_support'])
            score = view['scores'][config['models'][scope]].get(cell)
            if supported != (score is not None):
                raise ValueError('Engine index availability disagrees with category evidence.')
            row[f'{scope}_index'] = score
            row[f'{scope}_confidence'] = 'MEDIUM' if supported else 'LOW'
            reasons = []
            if not supported:
                reasons.append('LIMITED_SAMPLE' if scope == 'overall' else 'INSUFFICIENT_CATEGORY_SUPPORT')
            elif view['scores']['volume_rank' if scope == 'overall' else 'recency_90'][cell] >= config['concentration_reason_minimum_index']:
                # Robbery explanation describes its recent component, not the blend
                # as pure recency. No claim of increase over a previous period.
                reasons.append(CONCENTRATION_CODES[scope])
            row['reasons'][scope] = sorted(reasons)
        rows.append(row)
    rows.sort(key=lambda r: r['h3_cell'])
    validate_snapshot(rows)
    return rows


def summarize_snapshot(rows):
    return {'cells': len(rows), 'sample_events': sum(r['sample_size'] for r in rows),
            'confidence': {s: dict(sorted(Counter(r[f'{s}_confidence'] for r in rows).items())) for s in SCOPES},
            'null_counts': {k: sum(r[k] is None for r in rows) for k in rows[0]},
            'reasons': {s: dict(sorted(Counter(code for r in rows for code in r['reasons'][s]).items())) for s in SCOPES}}
