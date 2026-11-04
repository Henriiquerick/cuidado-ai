"""Activate only the explicitly approved Alpha snapshot, with atomic guards."""
import argparse
from datetime import datetime, timezone
import json
import os

import psycopg
from psycopg.rows import dict_row

from cloud_common import LOCAL, record
from prepare_supabase import approved_bundle
from persistence.postgres import reconcile
from validate_supabase_connection import main as validate_admin

AUTHORIZED_ID = '767a635d165701ecf2f2feb6f66dbcdf437074aa320fa55c5730c7ad505667a2'


def inspect(cursor, bundle, *, active):
    snapshot = reconcile(cursor, bundle)  # Checks every version, value and hash.
    if not snapshot['is_complete'] or snapshot['is_active'] != active:
        raise ValueError('UNEXPECTED_SNAPSHOT_STATE')
    cursor.execute('SELECT snapshot_id FROM risk_private.risk_snapshots WHERE is_active ORDER BY snapshot_id')
    ids = [row['snapshot_id'] for row in cursor.fetchall()]
    if ids != ([bundle.snapshot_id] if active else []):
        raise ValueError('ACTIVE_SNAPSHOT_SET_MISMATCH')
    cursor.execute('SELECT count(*) AS cells, count(DISTINCT h3_cell) AS unique_cells, sum(sample_size)::bigint AS sample_events FROM risk_private.risk_cell_assessments WHERE snapshot_id=%s', (bundle.snapshot_id,))
    counts = cursor.fetchone()
    if (counts['cells'], counts['unique_cells'], counts['sample_events']) != (len(bundle.rows), len(bundle.rows), bundle.metadata()['expected_sample_size']):
        raise ValueError('COUNTS_OR_DUPLICATION_MISMATCH')
    cursor.execute('SELECT to_jsonb(s) AS metadata FROM risk_private.risk_snapshots s WHERE snapshot_id=%s', (bundle.snapshot_id,))
    metadata = cursor.fetchone()['metadata']
    return {'snapshot_id': bundle.snapshot_id, 'is_complete': True, 'is_active': active,
            'active_snapshots': len(ids), **counts, 'all_contract_values_match': True}, metadata


def activate_guarded(conn, bundle):
    """Checks and existing SQL lifecycle share one transaction and activation lock."""
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(214021, 2)')
        cursor.execute('LOCK TABLE risk_private.risk_snapshots IN SHARE ROW EXCLUSIVE MODE')
        before, original = inspect(cursor, bundle, active=False)
        cursor.execute('SELECT risk_private.activate_snapshot(%s)', (bundle.snapshot_id,))
        cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
        after, changed = inspect(cursor, bundle, active=True)
        if {k: v for k, v in original.items() if k != 'is_active'} != {k: v for k, v in changed.items() if k != 'is_active'}:
            raise ValueError('UNEXPECTED_METADATA_CHANGE')
    # Independent read after COMMIT: a successful savepoint is not enough.
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        committed, _ = inspect(cursor, bundle, active=True)
    return {'before': before, 'after': after, 'post_commit': committed,
            'only_changed_field': 'is_active', 'lifecycle': 'risk_private.activate_snapshot'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('preflight', 'activate', 'verify'))
    args = parser.parse_args()
    bundle = approved_bundle(LOCAL / 'approved-serving')
    if bundle.snapshot_id != AUTHORIZED_ID or len(bundle.rows) != 1475 or bundle.metadata()['expected_sample_size'] != 87493:
        raise ValueError('NOT_THE_AUTHORIZED_SNAPSHOT')
    if validate_admin():
        return 1
    with psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'], autocommit=True, connect_timeout=10, prepare_threshold=None) as conn:
        conn.execute('SET extra_float_digits = 3')
        conn.execute("SET statement_timeout = '120s'")
        conn.execute("SET lock_timeout = '10s'")
        if args.operation == 'activate':
            result = activate_guarded(conn, bundle)
        else:
            with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                result, _ = inspect(cursor, bundle, active=args.operation == 'verify')
    evidence = {'verified_at': datetime.now(timezone.utc).isoformat(), **bundle.metadata(), **result}
    record('snapshot-activation-' + args.operation + '.json', evidence)
    print(json.dumps(evidence))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'status': 'ACTIVATION_CHECK_FAILED', 'class': type(error).__name__,
                          'sqlstate': getattr(error, 'sqlstate', None)}))
        raise SystemExit(1)
