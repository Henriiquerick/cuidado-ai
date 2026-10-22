"""Manage an isolated loopback-only development cluster using installed binaries.

Credentials, database files and logs stay in ignored data-pipeline/local/. This
helper never alters the machine's PostgreSQL service or existing clusters.
"""

import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryFile

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / 'local/risk-postgres'
CONFIG = LOCAL / 'connection.json'


def execute(arguments):
    # A daemon may inherit handles. Files avoid waiting for inherited pipe EOF.
    with TemporaryFile(mode='w+b') as output:
        result = subprocess.run([str(a) for a in arguments], stdout=output, stderr=output,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        output.seek(0)
        print(output.read().decode(errors='replace'), end='')
        result.check_returncode()


def read_config():
    value = json.loads(CONFIG.read_text(encoding='utf-8'))
    if Path(value['data_dir']).resolve() != (LOCAL / 'cluster').resolve():
        raise ValueError('Unexpected data directory; refusing to manage another cluster.')
    return value


def connect_string(config, database='postgres'):
    # Generated identifiers/password use only libpq-safe characters.
    return (f"host=127.0.0.1 port={int(config['port'])} dbname={database} "
            f"user=risk_developer password={config['password']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    initialize = sub.add_parser('init')
    initialize.add_argument('--pg-bin', type=Path, required=True)
    initialize.add_argument('--port', type=int, default=55432)
    sub.add_parser('start')
    sub.add_parser('stop')
    run = sub.add_parser('run')
    run.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.operation == 'init':
        if CONFIG.exists() or (LOCAL / 'cluster').exists():
            raise ValueError('Isolated cluster already exists; use start or run.')
        if not 1024 <= args.port <= 65535:
            raise ValueError('Choose an unprivileged local port.')
        pg_bin = args.pg_bin.resolve()
        binary = pg_bin / ('initdb.exe' if os.name == 'nt' else 'initdb')
        if not binary.is_file():
            raise ValueError('initdb not found in --pg-bin.')
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', args.port)) == 0:
                raise ValueError('Selected port is already in use.')
        LOCAL.mkdir(parents=True, exist_ok=True)
        config = {'pg_bin': str(pg_bin), 'data_dir': str((LOCAL / 'cluster').resolve()),
                  'port': args.port, 'password': secrets.token_hex(32)}
        password_file = LOCAL / 'init-password'
        try:
            password_file.write_text(config['password'] + '\n', encoding='utf-8')
            execute([binary, '-D', config['data_dir'], '-U', 'risk_developer',
                     '--auth-host=scram-sha-256', '--auth-local=scram-sha-256',
                     '--encoding=UTF8', '--locale=C', '--pwfile', password_file])
            CONFIG.write_text(json.dumps(config, indent=2), encoding='utf-8')
        finally:
            password_file.unlink(missing_ok=True)
        print('Initialized isolated cluster; credentials remain in ignored local storage.')
        return
    config = read_config()
    pg_ctl = Path(config['pg_bin']) / ('pg_ctl.exe' if os.name == 'nt' else 'pg_ctl')
    if args.operation == 'start':
        execute([pg_ctl, '-D', config['data_dir'], '-l', LOCAL / 'postgres.log',
                 '-o', f"-h 127.0.0.1 -p {int(config['port'])}", '-w', 'start'])
        import psycopg
        with psycopg.connect(connect_string(config), autocommit=True) as connection:
            if not connection.execute("SELECT 1 FROM pg_database WHERE datname = 'risk_serving_development'").fetchone():
                connection.execute('CREATE DATABASE risk_serving_development')
        return
    if args.operation == 'stop':
        execute([pg_ctl, '-D', config['data_dir'], '-w', 'stop', '-m', 'fast'])
        return
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        raise ValueError('Supply a command after run --.')
    env = os.environ | {'RISK_DATABASE_URL': connect_string(config, 'risk_serving_development'),
                       'RISK_TEST_ADMIN_DSN': connect_string(config)}
    result = subprocess.run(command, env=env, capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    sys.exit(result.returncode)


if __name__ == '__main__':
    main()
