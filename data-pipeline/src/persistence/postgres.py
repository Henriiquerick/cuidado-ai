"""Atomic PostgreSQL load/reconciliation and explicit activation operations."""

from datetime import timezone
from pathlib import Path

from persistence.bundle import (CELL_COLUMNS, SNAPSHOT_COLUMNS, ROW_METADATA,
                                database_metadata, digest, validate_bundle)

MIGRATIONS = Path(__file__).resolve().parents[3] / 'supabase/migrations'


def _idle_connection(connection):
    from psycopg.pq import TransactionStatus
    if connection.info.transaction_status != TransactionStatus.IDLE:
        raise ValueError('Use an idle connection; the loader owns its whole transaction.')


def migrate(connection):
    """Explicit bootstrap for an empty development database, one transaction.

    Supabase deployments may use their native versioned migration runner instead.
    This operation intentionally fails if the private schema already exists.
    """
    _idle_connection(connection)
    names = ('20261021000100_risk_persistence.sql', '20261021000200_risk_snapshot_lifecycle.sql')
    with connection.transaction():
        for name in names:
            connection.execute((MIGRATIONS / name).read_text(encoding='utf-8'))
    return {'migrations': list(names)}


def reconcile(cursor, bundle):
    """Compare every persisted contract value, not only counts or stored hashes."""
    cursor.execute('SELECT ' + ', '.join(SNAPSHOT_COLUMNS) +
                   ', is_complete, is_active FROM risk_private.risk_snapshots WHERE snapshot_id = %s', (bundle.snapshot_id,))
    snapshot = cursor.fetchone()
    expected = database_metadata(bundle)
    if snapshot is None or any(snapshot[key] != expected[key] for key in SNAPSHOT_COLUMNS):
        raise ValueError('Existing snapshot metadata/version/content identity differs.')
    cursor.execute('SELECT ' + ', '.join(CELL_COLUMNS) +
                   ' FROM risk_private.risk_cell_assessments WHERE snapshot_id = %s ORDER BY h3_cell', (bundle.snapshot_id,))
    stored = cursor.fetchall()
    header = {key: snapshot[key] for key in ROW_METADATA}
    header['generated_at'] = header['generated_at'].astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for key in ('reference_start', 'reference_end'):
        header[key] = header[key].isoformat()
    rows = [header | row for row in stored]
    if (len(rows) != len(bundle.rows) or digest(rows) != bundle.content_sha256
            or sum(row['sample_size'] for row in rows) != expected['expected_sample_size']):
        raise ValueError('Persisted cell count or contract content differs from the serving snapshot.')
    return snapshot


def load_snapshot(connection, bundle):
    from psycopg.rows import dict_row
    from psycopg.types.json import Jsonb
    validate_bundle(bundle)
    _idle_connection(connection)
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        # A transaction-scoped ingestion lock makes concurrent retries idempotent.
        cursor.execute('SELECT pg_advisory_xact_lock(214021, 1)')
        cursor.execute('SELECT is_complete FROM risk_private.risk_snapshots WHERE snapshot_id = %s FOR UPDATE', (bundle.snapshot_id,))
        existing = cursor.fetchone()
        if existing is not None:
            if not existing['is_complete']:
                raise ValueError('Existing snapshot is incomplete; refusing to repair it implicitly.')
            snapshot = reconcile(cursor, bundle)
            status = 'already_loaded'
        else:
            metadata = database_metadata(bundle)
            cursor.execute('INSERT INTO risk_private.risk_snapshots (' + ', '.join(SNAPSHOT_COLUMNS) +
                           ') VALUES (' + ', '.join(['%s'] * len(SNAPSHOT_COLUMNS)) + ')',
                           tuple(metadata[key] for key in SNAPSHOT_COLUMNS))
            columns = ('snapshot_id', *CELL_COLUMNS)
            statement = ('INSERT INTO risk_private.risk_cell_assessments (' + ', '.join(columns) +
                         ') VALUES (' + ', '.join(['%s'] * len(columns)) + ')')
            cursor.executemany(statement, [
                (bundle.snapshot_id, *(Jsonb(row[key]) if key == 'reasons' else row[key] for key in CELL_COLUMNS))
                for row in bundle.rows])
            snapshot = reconcile(cursor, bundle)
            cursor.execute('SELECT risk_private.finish_snapshot(%s)', (bundle.snapshot_id,))
            status = 'loaded'
        # Deferred integrity checks execute before this transaction commits.
        cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    return {'snapshot_id': bundle.snapshot_id, 'status': status,
            'persisted_cells': len(bundle.rows), 'is_active': snapshot['is_active']}


def activate_snapshot(connection, snapshot_id):
    import re
    if not re.fullmatch('[0-9a-f]{64}', snapshot_id):
        raise ValueError('Invalid snapshot ID.')
    _idle_connection(connection)
    with connection.transaction():
        connection.execute('SELECT risk_private.activate_snapshot(%s)', (snapshot_id,))
        connection.execute('SET CONSTRAINTS ALL IMMEDIATE')
    return {'snapshot_id': snapshot_id, 'status': 'active'}
