"""Local administrative verification; no raw data, model computation or writes to DB.

Owner connection is used only to sample cells and inspect the plan. All service
measurements use the dedicated reader. Output contains aggregates, no user trace.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import statistics
import sys
from time import perf_counter

import h3
import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from location_query.postgres import open_reader
from location_query.service import assess_location


def timings(values):
    ordered = sorted(values)
    return {'queries': len(values), 'min_ms': min(values), 'median_ms': statistics.median(values),
            'p95_ms': ordered[math.ceil(len(ordered) * .95) - 1], 'max_ms': max(values)}


def run():
    with psycopg.connect(os.environ['RISK_DATABASE_URL'], autocommit=True, row_factory=dict_row) as admin:
        if admin.info.dbname != 'cuidado_ai_dev' or admin.info.host not in ('localhost', '127.0.0.1', '::1'):
            raise ValueError('Benchmark is restricted to local cuidado_ai_dev.')
        admin.execute('SET default_transaction_read_only = on')
        rows = admin.execute('''SELECT * FROM risk_private.active_risk_cell_assessments
                                 ORDER BY h3_cell''').fetchall()
        if not rows:
            raise ValueError('No active populated snapshot; benchmark does not activate one.')
        cells = [r['h3_cell'] for r in rows]
        sample_count = min(100, len(cells))
        sample = [cells[i * len(cells) // sample_count] for i in range(sample_count)]
        # Explain the exact SELECT body: SECURITY DEFINER hides its inner plan
        # behind Function Scan when EXPLAIN is applied only to the function call.
        body = admin.execute("SELECT prosrc FROM pg_proc WHERE oid = 'risk_query.lookup_active_cell(text)'::regprocedure").fetchone()['prosrc']
        plan_sql = 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + body.replace('target_cell', '%s')
        plan = admin.execute(plan_sql, (sample[0],) * body.count('target_cell')).fetchone()['QUERY PLAN'][0]
    started = perf_counter()
    with open_reader(os.environ['RISK_READER_DATABASE_URL']) as reader:
        connection_ms = (perf_counter() - started) * 1000
        status_counts = Counter()
        all_null = 0
        for row in rows:
            result = assess_location(*h3.cell_to_latlng(row['h3_cell']), reader)
            if result['snapshot_id'] != row['snapshot_id']:
                raise ValueError('Snapshot changed during benchmark; rerun against a stable active snapshot.')
            for scope in ('overall', 'theft', 'robbery'):
                if result[scope] != {'index': row[f'{scope}_index'], 'confidence': row[f'{scope}_confidence'],
                                     'reasons': row['reasons'][scope]}:
                    raise ValueError('Service projection differs from the persisted serving contract.')
            status_counts[result['status']] += 1
            all_null += all(result[s]['index'] is None for s in ('overall', 'theft', 'robbery'))
        # Connection and warmup are excluded; every request still hits PostgreSQL.
        for cell in sample:
            reader.lookup(cell)
        lookup_ms, service_ms = [], []
        for _ in range(10):
            for cell in sample:
                start = perf_counter()
                reader.lookup(cell)
                lookup_ms.append((perf_counter() - start) * 1000)
                lat, lon = h3.cell_to_latlng(cell)  # Synthetic centers, not incident coordinates.
                start = perf_counter()
                assess_location(lat, lon, reader)
                service_ms.append((perf_counter() - start) * 1000)
        missing_ms = []
        for _ in range(100):
            start = perf_counter()
            missing = assess_location(0.0, 0.0, reader)
            missing_ms.append((perf_counter() - start) * 1000)
        if missing['status'] != 'CELL_NOT_OBSERVED':
            raise ValueError('Expected artificial out-of-universe location to be unobserved.')
        example = assess_location(-23.5505, -46.6333, reader)
    return {'measured_at': datetime.now(timezone.utc).isoformat(), 'database': 'cuidado_ai_dev',
            'postgresql_host': 'localhost:5432', 'snapshot_id': rows[0]['snapshot_id'],
            'verified_cells': len(rows), 'status_counts': dict(status_counts), 'all_null_cells': all_null,
            'sample_cells': sample_count, 'repetitions': 10, 'connection_and_identity_check_ms': connection_ms,
            'lookup': timings(lookup_ms), 'service': timings(service_ms), 'unobserved_service': timings(missing_ms),
            'example_location': {'latitude': -23.5505, 'longitude': -46.6333}, 'example': example,
            'query_plan': plan}


def main():
    parser = argparse.ArgumentParser(description='Administrative local query benchmark; never activates snapshots.')
    parser.add_argument('--output', type=Path, default=ROOT / 'data-pipeline/data/processed/query/validation.json')
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'query_plan'}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(f'Benchmark failed: {type(error).__name__}, SQLSTATE={error.sqlstate}') from None
