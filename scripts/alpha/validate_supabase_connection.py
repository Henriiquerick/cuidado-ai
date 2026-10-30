"""Validate the intended Pooler identity and connection without exposing secrets."""
import json
import os
import ssl
import re
from pathlib import Path

import psycopg


MESSAGES = {
    'CONNECTION_NOT_CONFIGURED': 'Enter the connection locally before validation.',
    'INVALID_CONNECTION_CONFIG': 'Connection parameters could not be parsed.',
    'INVALID_POOLER_USERNAME': 'Expected postgres.<project-ref> as the Pooler login.',
    'INVALID_POOLER_HOST': 'Expected the configured Session Pooler hostname.',
    'INVALID_POOLER_TARGET': 'Expected port 5432 and database postgres.',
    'CERTIFICATE_VERIFICATION_REQUIRED': 'An explicit CA file and verify-full are required.',
    'CA_CERTIFICATE_FILE_NOT_FOUND': 'The configured absolute CA file does not exist.',
    'INVALID_CA_CERTIFICATE_FILE': 'The configured CA file could not be loaded.',
    'SSL_REQUIRED': 'The established connection does not report TLS encryption.',
    'UNEXPECTED_DATABASE_ROLE': 'SQL current_user/session_user must both be postgres.',
    'AUTHENTICATION_FAILED': 'The server rejected authentication; credentials were not printed.',
    'POOLER_TENANT_OR_USER_NOT_FOUND': 'The Pooler did not recognize the tenant/login.',
    'TLS_CERTIFICATE_VALIDATION_FAILED': 'TLS certificate or hostname verification failed.',
    'CONNECTION_TIMEOUT': 'The connection exceeded its timeout.',
    'HOST_RESOLUTION_FAILED': 'DNS resolution failed.',
    'DATABASE_CONNECTION_FAILED': 'The database operation failed; provider details were suppressed.',
    'PSYCOPG_API_MISMATCH': 'ConnectionInfo has no ssl_in_use; TLS state belongs to conn.pgconn.ssl_in_use.',
    'VALIDATOR_PROGRAMMING_ERROR': 'The validator failed internally; no connection was saved.',
}


class ValidationError(ValueError):
    def __init__(self, code, original_class, sqlstate=None):
        super().__init__(code)
        self.original_class = original_class
        self.sqlstate = sqlstate


def sanitized_error(error, stage):
    code = str(error) if isinstance(error, ValueError) and str(error) in MESSAGES else 'VALIDATOR_PROGRAMMING_ERROR'
    if isinstance(error, AttributeError) and getattr(error, 'name', None) == 'ssl_in_use':
        code = 'PSYCOPG_API_MISMATCH'
    state = getattr(error, 'sqlstate', None)
    return {
        'status': 'VALIDATION_FAILED', 'stage': stage,
        'exception_class': getattr(error, 'original_class', type(error).__name__),
        'code': code, 'message': MESSAGES[code],
        'sqlstate': state if isinstance(state, str) and re.fullmatch('[A-Z0-9]{5}', state) else None,
    }


def validate_options(dsn, project_ref):
    try:
        options = psycopg.conninfo.conninfo_to_dict(dsn)
    except psycopg.Error:
        raise ValueError('INVALID_CONNECTION_CONFIG') from None
    if options.get('user') != f'postgres.{project_ref}':
        raise ValueError('INVALID_POOLER_USERNAME')
    host = options.get('host', '')
    if not host.endswith('.pooler.supabase.com') or ',' in host or options.get('hostaddr'):
        raise ValueError('INVALID_POOLER_HOST')
    if options.get('port') != '5432' or options.get('dbname') != 'postgres':
        raise ValueError('INVALID_POOLER_TARGET')
    if options.get('sslmode') != 'verify-full' or not options.get('sslrootcert') or options['sslrootcert'] == 'system':
        raise ValueError('CERTIFICATE_VERIFICATION_REQUIRED')
    return options


def error_code(error):
    # Inspect in memory only; never print provider messages (may include DSNs).
    message = str(error).lower()
    if getattr(error, 'sqlstate', None) in {'28P01', '28000'} or 'password authentication failed' in message:
        return 'AUTHENTICATION_FAILED'
    if 'tenant or user not found' in message:
        return 'POOLER_TENANT_OR_USER_NOT_FOUND'
    if any(word in message for word in ('certificate', 'root.crt', 'sslrootcert', 'root certificate')):
        return 'TLS_CERTIFICATE_VALIDATION_FAILED'
    if 'timeout' in message or 'timed out' in message:
        return 'CONNECTION_TIMEOUT'
    if any(word in message for word in ('translate host', 'resolve host', 'getaddrinfo', 'name or service')):
        return 'HOST_RESOLUTION_FAILED'
    return 'DATABASE_CONNECTION_FAILED'


def validate_connection(dsn, project_ref, connect=psycopg.connect):
    options = validate_options(dsn, project_ref)
    try:
        with connect(**options, connect_timeout=10) as conn:
            if not conn.pgconn.ssl_in_use:
                raise ValueError('SSL_REQUIRED')
            # Supavisor login routes by postgres.project-ref. Inside PostgreSQL,
            # the actual SQL role remains postgres, without the routing suffix.
            roles = conn.execute('select current_user, session_user').fetchone()
            if roles != ('postgres', 'postgres'):
                raise ValueError('UNEXPECTED_DATABASE_ROLE')
    except psycopg.Error as error:
        raise ValidationError(error_code(error), type(error).__name__, error.sqlstate) from None


def main(connect=psycopg.connect):
    stage = 'configuration'
    try:
        config = json.loads(Path(__file__).with_name('config.json').read_text(encoding='utf-8-sig'))
        dsn = os.environ.get('RISK_ALPHA_ADMIN_DSN')
        if not dsn:
            raise ValueError('CONNECTION_NOT_CONFIGURED')
        options = validate_options(dsn, config['supabase']['project_ref'])
        stage = 'ca_file'
        certificate = Path(options['sslrootcert'])
        if not certificate.is_absolute() or not certificate.is_file():
            raise ValueError('CA_CERTIFICATE_FILE_NOT_FOUND')
        try:
            ssl.create_default_context(cafile=str(certificate))
        except (OSError, ssl.SSLError):
            raise ValueError('INVALID_CA_CERTIFICATE_FILE') from None
        stage = 'connection_and_identity'
        validate_connection(dsn, config['supabase']['project_ref'], connect=connect)
    except Exception as error:
        print(json.dumps(sanitized_error(error, stage)))
        return 1
    print('Alpha admin connection validated with SSL verification and full Pooler username.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
