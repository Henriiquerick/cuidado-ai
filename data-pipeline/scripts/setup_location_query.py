"""Explicit Windows/local development provisioning; no runtime owner credential.

Run with RISK_DATABASE_URL set locally. Secrets stay in the Windows user
environment. This does not activate snapshots or alter an existing login.
"""

import os
from pathlib import Path
import secrets
import sys

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from location_query.postgres import READER_ROLE, open_reader

MIGRATION = ROOT / 'supabase/migrations/20261022000100_location_risk_query.sql'


def main():
    if sys.platform != 'win32':
        raise ValueError('This helper stores secrets in the Windows user environment; provision separately elsewhere.')
    import winreg
    dsn = os.environ.get('RISK_DATABASE_URL')
    if not dsn:
        raise ValueError('RISK_DATABASE_URL is required; no credentials are inferred.')
    options = conninfo_to_dict(dsn)
    if options.get('host') not in ('localhost', '127.0.0.1', '::1') or options.get('dbname') != 'cuidado_ai_dev':
        raise ValueError('This helper only provisions local cuidado_ai_dev.')
    with psycopg.connect(dsn, autocommit=True) as admin:
        exists = admin.execute("SELECT to_regnamespace('risk_query') IS NOT NULL").fetchone()[0]
        if not exists:
            with admin.transaction():
                admin.execute(MIGRATION.read_text(encoding='utf-8'))
        else:
            print('Query schema already exists; migration was not reapplied.')
        login = admin.execute('SELECT rolcanlogin FROM pg_roles WHERE rolname = %s', (READER_ROLE,)).fetchone()
        if login is None:
            raise ValueError('Reader role is missing; inspect migration state.')
        if login[0]:
            print('Reader login already exists; credentials were not changed.')
            return
        password = secrets.token_urlsafe(48)
        with admin.transaction():
            admin.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier(READER_ROLE), sql.Literal(password)))
            admin.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(
                sql.Identifier('cuidado_ai_dev'), sql.Identifier(READER_ROLE)))
    reader_dsn = make_conninfo(host=options['host'], port=options.get('port', '5432'),
                               dbname='cuidado_ai_dev', user=READER_ROLE, password=password)
    # Save without printing a DSN or password. Retained even if the subsequent
    # connection check fails, so the newly created login remains recoverable.
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
        winreg.SetValueEx(key, 'RISK_READER_DATABASE_URL', 0, winreg.REG_SZ, reader_dsn)
    with open_reader(reader_dsn) as reader:
        reader.lookup('88a8100c01fffff')
    print('Reader configured and validated. RISK_READER_DATABASE_URL saved locally; no snapshot was activated.')


if __name__ == '__main__':
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(f'Provisioning failed: {type(error).__name__}, SQLSTATE={error.sqlstate}') from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
