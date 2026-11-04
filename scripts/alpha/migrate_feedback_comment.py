"""Apply the additive feedback migration with the active risk snapshot reconciled."""
from datetime import datetime, timezone
import json
import os

import psycopg
from psycopg.rows import dict_row

from activate_approved_snapshot import inspect, AUTHORIZED_ID
from cloud_common import LOCAL, record
from prepare_supabase import approved_bundle, apply_migrations
from validate_supabase_connection import main as validate_admin


def main():
    bundle = approved_bundle(LOCAL / 'approved-serving')
    if bundle.snapshot_id != AUTHORIZED_ID or validate_admin():
        raise ValueError('ADMIN_OR_SNAPSHOT_NOT_APPROVED')
    with psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'], autocommit=True,
                         connect_timeout=10, prepare_threshold=None) as conn:
        conn.execute('SET extra_float_digits = 3')
        conn.execute("SET statement_timeout = '120s'")
        conn.execute("SET lock_timeout = '10s'")
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
            before, original = inspect(cursor, bundle, active=True)
            migration = apply_migrations(conn)
            after, changed = inspect(cursor, bundle, active=True)
            if before != after or original != changed:
                raise ValueError('SNAPSHOT_CHANGED')
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            committed, _ = inspect(cursor, bundle, active=True)
        if committed != after:
            raise ValueError('POST_COMMIT_SNAPSHOT_CHANGED')
    result = {'verified_at': datetime.now(timezone.utc).isoformat(), 'migration': migration,
              'snapshot_id': bundle.snapshot_id, 'snapshot_unchanged': True, 'snapshot': committed}
    record('feedback-comment-migration.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'status': 'FEEDBACK_MIGRATION_FAILED', 'class': type(error).__name__,
                          'sqlstate': getattr(error, 'sqlstate', None)}))
        raise SystemExit(1)
