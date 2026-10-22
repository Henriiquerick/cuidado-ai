"""Validate, load or explicitly activate a Risk Serving v1 snapshot offline."""

import argparse
import json
import os
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from persistence.bundle import read_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--connection-env', default='RISK_DATABASE_URL', help='Name of an environment variable; never pass a credential as an argument.')
    commands = parser.add_subparsers(dest='operation', required=True)
    for operation in ('validate', 'load'):
        command = commands.add_parser(operation)
        command.add_argument('snapshot_directory', type=Path)
    commands.add_parser('activate').add_argument('snapshot_id')
    commands.add_parser('migrate', help='Explicitly bootstrap an empty development database.')
    args = parser.parse_args()
    try:
        bundle = read_bundle(args.snapshot_directory) if args.operation in ('validate', 'load') else None
        if args.operation == 'validate':
            print(json.dumps({'snapshot_id': bundle.snapshot_id, 'status': 'validated', 'cells': len(bundle.rows),
                              'content_sha256': bundle.content_sha256}, indent=2))
            return
        try:
            import psycopg
        except ImportError:
            parser.exit(2, 'PostgreSQL driver missing. Install requirements-persistence.txt in the pipeline environment.\n')
        from persistence.postgres import activate_snapshot, load_snapshot, migrate
        dsn = os.environ.get(args.connection_env)
        if not dsn:
            parser.exit(2, f'Configure {args.connection_env} with a development PostgreSQL connection.\n')
        try:
            with psycopg.connect(dsn, autocommit=True, connect_timeout=10) as connection:
                if args.operation == 'migrate':
                    result = migrate(connection)
                elif args.operation == 'load':
                    result = load_snapshot(connection, bundle)
                else:
                    result = activate_snapshot(connection, args.snapshot_id)
        except psycopg.Error as exc:
            # PostgreSQL detail/connection errors may contain credentials or rows.
            parser.exit(2, f'PostgreSQL operation failed ({type(exc).__name__}, SQLSTATE {exc.sqlstate or "unavailable"}); no partial transaction committed. Check connection, migrations and constraints.\n')
        print(json.dumps(result, indent=2))
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(2, f'Persistence error: {exc}\n')


if __name__ == '__main__':
    main()
