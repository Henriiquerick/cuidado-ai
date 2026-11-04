"""Offline Alpha bootstrap/load/reconciliation. Never activates a snapshot.

Uses only the approved serving bundle and RISK_ALPHA_ADMIN_DSN from the process
environment. No administrative connection is passed to the runtime or argv.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from persistence.bundle import read_bundle, validate_bundle
from persistence.postgres import load_snapshot, reconcile
from validate_supabase_connection import main as validate_admin, sanitized_error

MIGRATIONS = (
    '20261021000100_risk_persistence.sql',
    '20261021000200_risk_snapshot_lifecycle.sql',
    '20261022000100_location_risk_query.sql',
    '20261023000100_product_feedback.sql',
    '20261031000100_feedback_comment.sql',
    '20261103000100_feedback_reason_taxonomy.sql',
)


def approved_bundle(directory=None):
    approved = json.loads(Path(__file__).with_name('approved-snapshot.json').read_text())
    bundle = read_bundle(directory or ROOT / 'data-pipeline/data/processed/risk/serving' / approved['snapshot_id'])
    validate_bundle(bundle)
    if any(bundle.metadata()[key] != value for key, value in approved.items()):
        raise ValueError('APPROVED_SNAPSHOT_MISMATCH')
    return bundle


def apply_migrations(conn):
    """Atomic bootstrap, with private checksum ledger and idempotent retries.

This ledger is not Supabase CLI migration history. Do not mix migration runners
without explicitly reconciling history. Existing unmanaged schemas fail closed.
"""
    files = [(name, (ROOT / 'supabase/migrations' / name).read_bytes()) for name in MIGRATIONS]
    expected = {name: hashlib.sha256(raw).hexdigest() for name, raw in files}
    with conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(214026, 1)')
        exists = conn.execute("SELECT to_regclass('alpha_operations.migration_history')").fetchone()[0]
        if exists:
            history = dict(conn.execute('SELECT name, sha256 FROM alpha_operations.migration_history').fetchall())
            prefix = dict(list(expected.items())[:len(history)])
            if history != prefix:
                raise ValueError('MIGRATION_HISTORY_MISMATCH')
            if history == expected:
                return {'status': 'already_applied', 'sha256': expected}
        else:
            history = {}
            schemas = conn.execute("SELECT nspname FROM pg_namespace WHERE nspname IN ('risk_private', 'risk_query', 'feedback_private', 'alpha_operations')").fetchall()
            if schemas:
                raise ValueError('UNMANAGED_ALPHA_SCHEMA')
            conn.execute('CREATE SCHEMA alpha_operations; REVOKE ALL ON SCHEMA alpha_operations FROM PUBLIC')
            conn.execute('CREATE TABLE alpha_operations.migration_history (name text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())')
            conn.execute('REVOKE ALL ON alpha_operations.migration_history FROM PUBLIC; ALTER TABLE alpha_operations.migration_history ENABLE ROW LEVEL SECURITY')
        for name, raw in files:
            if name in history:
                continue
            conn.execute(raw.decode('utf-8'))
            conn.execute('INSERT INTO alpha_operations.migration_history(name, sha256) VALUES (%s,%s)', (name, expected[name]))
    return {'status': 'applied', 'sha256': expected}


def reconcile_inactive(conn, bundle):
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        snapshot = reconcile(cursor, bundle)
        if snapshot['is_active'] or not snapshot['is_complete']:
            raise ValueError('EXPECTED_COMPLETE_INACTIVE_SNAPSHOT')
        cursor.execute('SELECT count(*) AS cells, sum(sample_size) AS sample_events FROM risk_private.risk_cell_assessments WHERE snapshot_id=%s', (bundle.snapshot_id,))
        counts = cursor.fetchone()
        counts['sample_events'] = int(counts['sample_events'])
        cursor.execute('SELECT count(*) AS count FROM risk_private.risk_snapshots WHERE is_active')
        if cursor.fetchone()['count'] != 0:
            raise ValueError('UNEXPECTED_ACTIVE_SNAPSHOT')
        cursor.execute("SELECT count(*) AS count FROM risk_query.lookup_active_cell('88a8100c01fffff')")
        if cursor.fetchone()['count'] != 0:
            raise ValueError('INACTIVE_SNAPSHOT_EXPOSED')
        # Verify actual privileges, including inherited/default grants on Supabase.
        cursor.execute("""SELECT r.rolname, n.nspname FROM pg_roles r CROSS JOIN pg_namespace n
            WHERE r.rolname IN ('anon','authenticated','service_role')
              AND n.nspname IN ('risk_private','risk_query','feedback_private','alpha_operations')
              AND has_schema_privilege(r.oid,n.oid,'USAGE')""")
        if cursor.fetchall():
            raise ValueError('UNEXPECTED_PUBLIC_SCHEMA_ACCESS')
        cursor.execute("""SELECT r.rolname, c.relname FROM pg_roles r CROSS JOIN pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE r.rolname IN ('cuidado_ai_risk_reader','cuidado_ai_feedback_writer','anon','authenticated','service_role')
              AND n.nspname IN ('risk_private','feedback_private','alpha_operations') AND c.relkind IN ('r','v')
              AND has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')""")
        if cursor.fetchall():
            raise ValueError('UNEXPECTED_DIRECT_TABLE_ACCESS')
        cursor.execute("""SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit, rolbypassrls
            FROM pg_roles WHERE rolname IN ('cuidado_ai_risk_reader','cuidado_ai_feedback_writer') ORDER BY rolname""")
        roles = cursor.fetchall()
        if len(roles) != 2 or any(any(row[key] for key in ('rolsuper','rolcreatedb','rolcreaterole','rolinherit','rolbypassrls')) for row in roles):
            raise ValueError('UNEXPECTED_RUNTIME_ROLE_PRIVILEGES')
    return {
        'verified_at': datetime.now(timezone.utc).isoformat(),
        **bundle.metadata(), **counts,
        'is_complete': True, 'is_active': False, 'active_snapshots': 0,
        'all_contract_values_match': True, 'private_access_checks': 'passed', 'roles': roles,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare', 'verify'))
    parser.add_argument('--bundle-directory', type=Path, help='Optional byte-identical staging copy; approved hashes are still mandatory.')
    args = parser.parse_args()
    stage = 'validate_approved_bundle'
    try:
        bundle = approved_bundle(args.bundle_directory)
        if validate_admin():
            return 1
        with psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'], autocommit=True,
                             connect_timeout=10, prepare_threshold=None) as conn:
            # Supabase defaults to 0, which rounds float8 text on readback.
            # Preserve exact stored float values; never round/recompute indices.
            conn.execute('SET extra_float_digits = 3')
            conn.execute("SET statement_timeout = '120s'")
            conn.execute("SET lock_timeout = '10s'")
            if args.operation == 'prepare':
                stage = 'apply_migrations'
                migrations = apply_migrations(conn)
                print(json.dumps({'migrations': migrations}))
                stage = 'load_inactive_snapshot'
                if conn.execute('SELECT count(*) FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0]:
                    raise ValueError('UNEXPECTED_ACTIVE_SNAPSHOT')
                print(json.dumps(load_snapshot(conn, bundle)))
            stage = 'reconcile_inactive_snapshot'
            result = reconcile_inactive(conn, bundle)
        output = ROOT / 'data-pipeline/local/alpha/remote-reconciliation.json'
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(result, indent=2))
        return 0
    except Exception as error:
        # Never print PostgreSQL details, raw exception messages or DSNs.
        diagnostic = sanitized_error(error, stage)
        if isinstance(error, ValueError) and str(error) == 'Persisted cell count or contract content differs from the serving snapshot.':
            diagnostic['code'] = 'PERSISTED_CONTENT_MISMATCH'
            diagnostic['message'] = 'Persisted contract values failed exact reconciliation; load transaction rolled back.'
        if isinstance(error, ValueError) and str(error) in {
            'APPROVED_SNAPSHOT_MISMATCH', 'MIGRATION_HISTORY_MISMATCH', 'UNMANAGED_ALPHA_SCHEMA',
            'EXPECTED_COMPLETE_INACTIVE_SNAPSHOT', 'UNEXPECTED_ACTIVE_SNAPSHOT', 'INACTIVE_SNAPSHOT_EXPOSED',
            'UNEXPECTED_PUBLIC_SCHEMA_ACCESS', 'UNEXPECTED_DIRECT_TABLE_ACCESS', 'UNEXPECTED_RUNTIME_ROLE_PRIVILEGES',
        }:
            diagnostic['code'] = str(error)
            diagnostic['message'] = 'Alpha preparation stopped at an integrity or privilege check.'
        print(json.dumps(diagnostic))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
