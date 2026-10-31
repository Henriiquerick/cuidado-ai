"""Create/verify narrow Alpha logins; publish secrets directly from memory."""
import base64
import json
import os
import secrets
import time

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from cloud_common import Cloud, record, secret_url, ROOT
from validate_supabase_connection import main as validate_admin

REF = 'mfhwvdpowqmhypugaplr'
CA = ROOT / 'data-pipeline/local/certs/prod-ca-2021.crt'
CONTAINER_CA = '/var/run/secrets/supabase/prod-ca-2021.crt'
ROLES = {'cuidado_ai_risk_reader': 'cuidado-ai-alpha-reader-dsn',
         'cuidado_ai_feedback_writer': 'cuidado-ai-alpha-feedback-dsn'}


def existing_secret(cloud, name):
    versions = cloud.request('GET', secret_url(name) + '/versions?pageSize=100').get('versions', [])
    enabled = [v for v in versions if v['state'] == 'ENABLED']
    if not enabled:
        return None, None
    if len(enabled) != 1:
        raise ValueError('AMBIGUOUS_SECRET_VERSION')
    version = enabled[0]['name'].split('/')[-1]
    value = cloud.request('GET', secret_url(name) + '/versions/' + version + ':access')
    return version, base64.b64decode(value['payload']['data'])


def add_secret(cloud, name, data):
    value = cloud.request('POST', secret_url(name) + ':addVersion', {
        'payload': {'data': base64.b64encode(data).decode()},
    })
    return value['name'].split('/')[-1]


def validate_login(options, role):
    options = options | {'sslrootcert': str(CA.resolve())}
    with psycopg.connect(**options, autocommit=True, connect_timeout=10, prepare_threshold=None) as c:
        if not c.pgconn.ssl_in_use:
            raise ValueError('TLS_REQUIRED')
        if c.execute('SELECT current_user, session_user').fetchone() != (role, role):
            raise ValueError('ROLE_IDENTITY_MISMATCH')
        flags = c.execute("""SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,
            EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
            FROM pg_roles r WHERE rolname=current_user""").fetchone()
        if any(flags):
            raise ValueError('EXCESS_ROLE_PRIVILEGES')
        forbidden = c.execute("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname IN ('risk_private','feedback_private') AND c.relkind IN ('r','v')
            AND has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')""").fetchall()
        if forbidden:
            raise ValueError('DIRECT_TABLE_ACCESS')
        if role == 'cuidado_ai_risk_reader':
            c.read_only = True
            if c.execute("SELECT * FROM risk_query.lookup_active_cell('88a8100c01fffff')").fetchall():
                raise ValueError('EXPECTED_NO_ACTIVE_SNAPSHOT')
        else:
            # Verify the actual function and role, then roll back synthetic feedback.
            try:
                c.execute('BEGIN')
                c.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb({
                    'helpful': True, 'reason_code': None, 'app_version': '0.0.0',
                    'platform': 'android', 'assessment_status': 'NO_ACTIVE_SNAPSHOT',
                }),))
            finally:
                c.execute('ROLLBACK')


def main():
    if validate_admin():
        return 1
    admin_options = psycopg.conninfo.conninfo_to_dict(os.environ['RISK_ALPHA_ADMIN_DSN'])
    cloud = Cloud()
    evidence = {'logins': {}, 'secret_versions': {}, 'snapshot_activated': False}
    for role, secret in ROLES.items():
        version, saved = existing_secret(cloud, secret)
        if saved:
            options = psycopg.conninfo.conninfo_to_dict(saved.decode())
            if options['user'] != role + '.' + REF or options['sslmode'] != 'verify-full':
                raise ValueError('SAVED_ROLE_MISMATCH')
        else:
            password = secrets.token_urlsafe(48)
            with psycopg.connect(**admin_options, autocommit=True, connect_timeout=10) as admin:
                if admin.execute('SELECT count(*) FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0]:
                    raise ValueError('EXPECTED_NO_ACTIVE_SNAPSHOT')
                # Build a SCRAM verifier client-side; never send/log plaintext as SQL.
                verifier = admin.pgconn.encrypt_password(password.encode(), role.encode(), b'scram-sha-256').decode()
                admin.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(role), sql.Literal(verifier)))
            options = {k: admin_options[k] for k in ('host', 'port', 'dbname')}
            options.update(user=role + '.' + REF, password=password, sslmode='verify-full', sslrootcert=CONTAINER_CA)
        # Supavisor may briefly cache role metadata; only bounded login retries.
        for attempt in range(3):
            try:
                validate_login(options, role)
                break
            except psycopg.OperationalError:
                if attempt == 2:
                    raise
                time.sleep(2)
        if version is None:
            version = add_secret(cloud, secret, psycopg.conninfo.make_conninfo(**options).encode())
        evidence['logins'][role] = 'TLS_IDENTITY_PRIVILEGES_AND_FUNCTION_OK'
        evidence['secret_versions'][secret] = version
        options.clear()
        saved = password = verifier = None
    ca_name = 'cuidado-ai-alpha-supabase-ca'
    version, saved = existing_secret(cloud, ca_name)
    ca_bytes = CA.read_bytes()
    if saved is not None and saved != ca_bytes:
        raise ValueError('SAVED_CA_MISMATCH')
    evidence['secret_versions'][ca_name] = version or add_secret(cloud, ca_name, ca_bytes)
    record('runtime-credentials-validation.json', evidence)
    print(json.dumps(evidence))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'status': 'RUNTIME_CREDENTIAL_VALIDATION_FAILED', 'class': type(error).__name__,
                          'sqlstate': getattr(error, 'sqlstate', None)}))
        raise SystemExit(1)
