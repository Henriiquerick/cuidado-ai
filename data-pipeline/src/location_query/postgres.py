"""Restricted PostgreSQL adapter. Only the approved function is queried."""

from contextlib import contextmanager

import h3
import psycopg
from psycopg.rows import dict_row

READER_ROLE = 'cuidado_ai_risk_reader'
LOOKUP_SQL = 'SELECT * FROM risk_query.lookup_active_cell(%s)'


class PostgresAssessmentReader:
    def __init__(self, connection):
        if not connection.autocommit or not connection.read_only:
            raise ValueError('Reader requires an autocommit, read-only connection.')
        # A new statement must see newly committed activation, not an old transaction.
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute('''SELECT current_user AS role, session_user AS login,
                rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls,
                EXISTS (SELECT FROM pg_catalog.pg_auth_members WHERE member = r.oid) AS memberships
                FROM pg_catalog.pg_roles r WHERE rolname = current_user''')
            role = cursor.fetchone()
        if role['role'] != READER_ROLE or role['login'] != READER_ROLE or any(
                role[k] for k in ('rolsuper', 'rolcreatedb', 'rolcreaterole',
                                  'rolreplication', 'rolbypassrls', 'memberships')):
            raise ValueError('Runtime requires the dedicated unprivileged reader login.')
        self._connection = connection

    def lookup(self, cell: str) -> dict | None:
        if not h3.is_valid_cell(cell) or h3.get_resolution(cell) != 8:
            raise ValueError('Lookup requires a valid H3 resolution 8 cell.')
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(LOOKUP_SQL, (cell,))
            rows = cursor.fetchmany(2)
        if len(rows) > 1:
            raise ValueError('Active snapshot lookup returned multiple rows.')
        return rows[0] if rows else None


@contextmanager
def open_reader(dsn: str):
    """Never logs connection strings or falls back to owner credentials."""
    with psycopg.connect(dsn, autocommit=True, connect_timeout=5,
                         application_name='cuidado_ai_location_query') as connection:
        connection.read_only = True
        connection.execute('SET default_transaction_read_only = on')
        connection.execute("SET statement_timeout = '5s'")
        yield PostgresAssessmentReader(connection)
