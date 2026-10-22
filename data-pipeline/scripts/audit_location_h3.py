"""Read-only audit of direct r8 versus the canonical operational r9-parent mapping.

Only aggregate diagnostics and synthetic points are written. Existing event
Parquets and serving snapshots are neither overwritten nor reclassified.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import h3
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from discovery.analyze_cellphones import fingerprint
from location_query.geography import location_to_serving_cell
from persistence.bundle import read_bundle
from spatial.analyze_h3 import select_events
from spatial.h3_foundation import CAPITAL_ENVELOPE

SYNTHETIC_POINTS = ((-23.5505, -46.6333), (-23.559, -46.615),
                    (-23.558, -46.634), (-23.558, -46.624))


def assessment_status(row):
    if row is None:
        return 'CELL_NOT_OBSERVED'
    return ('ASSESSMENT_PARTIAL' if any(row[s + '_index'] is None for s in ('overall', 'theft', 'robbery'))
            else 'ASSESSMENT_AVAILABLE')


def summarize(pairs, serving):
    """Event-weighted diagnostics; pairs contain no raw coordinates or BOs."""
    changed = [(direct, parent) for direct, parent in pairs if direct != parent]
    impacts = Counter()
    for direct, parent in changed:
        old, new = serving.get(direct), serving.get(parent)
        impacts['status_changed'] += assessment_status(old) != assessment_status(new)
        impacts['direct_cell_unobserved'] += old is None
        impacts['parent_cell_unobserved'] += new is None
        for scope in ('overall', 'theft', 'robbery'):
            before = old.get(scope + '_index') if old else None
            after = new.get(scope + '_index') if new else None
            impacts[scope + '_index_changed'] += before != after
            impacts[scope + '_availability_changed'] += (before is None) != (after is None)
    return {'events': len(pairs), 'divergent_events': len(changed),
            'divergence_percentage': 100 * len(changed) / len(pairs) if pairs else 0,
            'occupied_direct_cells': len({d for d, _ in pairs}),
            'occupied_parent_cells': len({p for _, p in pairs}),
            'distinct_divergent_cell_pairs': len(set(changed)),
            'affected_direct_cells': len({d for d, _ in changed}),
            'affected_parent_cells': len({p for _, p in changed}),
            'potential_snapshot_impact_events': dict(sorted(impacts.items()))}


def run(processed_dir, serving_dir):
    paths = {'canonical': processed_dir / 'cellphone_events_sp_capital.parquet',
             'spatial_r8': processed_dir / 'spatial/cellphone_spatial_events_r8.parquet',
             'spatial_r9': processed_dir / 'spatial/cellphone_spatial_events_r9.parquet',
             'serving_manifest': serving_dir / 'manifest.json',
             'serving_parquet': serving_dir / 'risk_serving_snapshot.parquet'}
    hashes = {key: fingerprint(path) for key, path in paths.items()}
    events, excluded, input_count = select_events(paths['canonical'], CAPITAL_ENVELOPE)
    by_resolution = {}
    for resolution in (8, 9):
        rows = pq.read_table(paths[f'spatial_r{resolution}'], columns=['event_id', 'h3_cell', 'h3_resolution']).to_pylist()
        indexed = {r['event_id']: r for r in rows}
        if len(indexed) != len(rows) or set(indexed) != {e['event_id'] for e in events}:
            raise ValueError('Existing spatial population differs from the eligible canonical events.')
        if any(r['h3_resolution'] != resolution for r in rows):
            raise ValueError('Existing spatial resolution mismatch.')
        by_resolution[resolution] = indexed
    bundle = read_bundle(serving_dir)
    serving = {r['h3_cell']: r for r in bundle.rows}
    cohorts = {'all_spatially_eligible': [], 'occurrence_2026': [], 'phone_theft': [], 'phone_robbery': []}
    for event in events:
        lat, lon = event['latitude'], event['longitude']
        detail = h3.latlng_to_cell(lat, lon, 9)
        direct = h3.latlng_to_cell(lat, lon, 8)  # Diagnostic comparison only, never operational routing.
        parent = location_to_serving_cell(lat, lon)
        if parent != h3.cell_to_parent(detail, 8):
            raise ValueError('Operational mapping disagrees with the logical hierarchy.')
        if (direct != by_resolution[8][event['event_id']]['h3_cell'] or
                detail != by_resolution[9][event['event_id']]['h3_cell']):
            raise ValueError('Recomputed coordinate mapping differs from historical spatial artifacts.')
        pair = (direct, parent)
        cohorts['all_spatially_eligible'].append(pair)
        cohorts[event['crime_category']].append(pair)
        if event['occurrence_date'] is not None and event['occurrence_date'].year == 2026:
            cohorts['occurrence_2026'].append(pair)
    examples = []
    for lat, lon in SYNTHETIC_POINTS:
        detail = h3.latlng_to_cell(lat, lon, 9)
        direct = h3.latlng_to_cell(lat, lon, 8)
        parent = location_to_serving_cell(lat, lon)
        examples.append({'latitude': lat, 'longitude': lon, 'r9': detail, 'direct_r8': direct,
                         'parent_r8': parent, 'diverges': direct != parent})
    if hashes != {key: fingerprint(path) for key, path in paths.items()}:
        raise ValueError('Input changed during the read-only audit.')
    return {'audit_version': 'location-h3-2.2.1', 'h3_version': h3.__version__,
            'input_events': input_count, 'exclusions': dict(sorted(excluded.items())),
            'population_unit': 'unique eligible event, one distinct valid location per event',
            'capital_envelope': list(CAPITAL_ENVELOPE), 'input_sha256': hashes,
            'snapshot_id': bundle.snapshot_id,
            'cohorts': {name: summarize(pairs, serving) for name, pairs in cohorts.items()},
            'synthetic_examples': examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--serving-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/processed/query/h3_semantics_audit.json')
    args = parser.parse_args()
    inputs = (args.processed_dir.resolve(), args.serving_dir.resolve())
    # Require a diagnostic JSON output: never overwrite an input Parquet/manifest.
    output = args.output.resolve()
    if output.suffix != '.json' or output.name == 'manifest.json' or inputs[1] in output.parents:
        raise ValueError('Audit output must be a diagnostic JSON outside the serving snapshot directory.')
    result = run(*inputs)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
