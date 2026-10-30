"""Artificial credentials only; no remote connection or environment persistence."""
import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from tempfile import TemporaryDirectory

import psycopg

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('supabase_setup', ROOT / 'scripts/alpha/validate_supabase_connection.py')
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)
REF = 'mfhwvdpowqmhypugaplr'
DSN = f'postgresql://postgres.{REF}:artificial@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=C%3A%2Fsynthetic%20certs%2Fprod-ca-2021.crt'


class StrictConnection:
    def __init__(self, ssl=True, roles=('postgres', 'postgres')):
        # Real psycopg API surface: unsupported info.ssl_in_use MUST raise.
        self.info = psycopg.ConnectionInfo(None)
        self.pgconn = SimpleNamespace(ssl_in_use=ssl)
        self.roles = roles

    def __enter__(self): return self
    def __exit__(self, *args): pass
    def execute(self, query):
        if query != 'select current_user, session_user':
            raise AssertionError('Unexpected query')
        return SimpleNamespace(fetchone=lambda: self.roles)


class SupabaseSetupTests(unittest.TestCase):
    def test_exact_pooler_username_is_passed_to_psycopg(self):
        connection = StrictConnection()
        with self.assertRaises(AttributeError):
            _ = connection.info.ssl_in_use
        self.assertTrue(hasattr(psycopg.pq.PGconn, 'ssl_in_use'))
        connect = Mock(return_value=connection)
        setup.validate_connection(DSN, REF, connect)
        self.assertEqual(connect.call_args.kwargs['user'], f'postgres.{REF}')
        self.assertEqual(connect.call_args.kwargs['sslmode'], 'verify-full')
        self.assertEqual(connect.call_args.kwargs['sslrootcert'], 'C:/synthetic certs/prod-ca-2021.crt')

    def test_plain_postgres_wrong_project_and_ssl_downgrade_are_rejected(self):
        for value in (DSN.replace(f'postgres.{REF}:', 'postgres:'),
                      DSN.replace(REF, 'a' * 20), DSN.replace('verify-full', 'require')):
            connect = Mock()
            with self.assertRaises(ValueError):
                setup.validate_connection(value, REF, connect)
            connect.assert_not_called()

    def test_ssl_and_role_are_checked(self):
        for ssl, roles in ((False, ('postgres', 'postgres')), (True, ('other', 'postgres'))):
            context = StrictConnection(ssl, roles)
            with self.assertRaises(ValueError):
                setup.validate_connection(DSN, REF, Mock(return_value=context))

    def test_error_diagnostics_do_not_disclose_provider_message(self):
        for message, code in [('SSL certificate verify failed PRIVATE_VALUE', 'TLS_CERTIFICATE_VALIDATION_FAILED'),
                              ('password authentication failed PRIVATE_VALUE', 'AUTHENTICATION_FAILED'),
                              ('Tenant or user not found PRIVATE_VALUE', 'POOLER_TENANT_OR_USER_NOT_FOUND'),
                              ('connection timeout PRIVATE_VALUE', 'CONNECTION_TIMEOUT')]:
            with self.assertRaisesRegex(ValueError, '^' + code + '$'):
                setup.validate_connection(DSN, REF, Mock(side_effect=psycopg.OperationalError(message)))

    @unittest.skipUnless(sys.platform == 'win32', 'PowerShell builder test on Windows')
    def test_real_powershell_builder_preserves_full_user_and_password_encoding(self):
        helper = str(ROOT / 'scripts/alpha/supabase-connection.ps1').replace("'", "''")
        script = f""". '{helper}'
$password = ConvertTo-SecureString 'artificial:@/?&%+ space' -AsPlainText -Force
$dsn = New-AlphaAdminDsn -ProjectRef '{REF}' -PoolHost 'aws-0-us-east-1.pooler.supabase.com' -Password $password -SslRootCert 'C:/original/ca.crt'
Set-AlphaAdminDsnCertificate -Dsn $dsn -SslRootCert 'C:/synthetic certs/prod-ca-2021.crt'
"""
        result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script],
                                check=True, capture_output=True, text=True)
        options = setup.validate_options(result.stdout.strip(), REF)
        self.assertEqual(options['user'], f'postgres.{REF}')
        self.assertEqual(options['password'], 'artificial:@/?&%+ space')
        self.assertEqual(options['sslrootcert'], 'C:/synthetic certs/prod-ca-2021.crt')

    def test_implicit_ca_store_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'CERTIFICATE_VERIFICATION_REQUIRED'):
            setup.validate_options(DSN.replace('C%3A%2Fsynthetic%20certs%2Fprod-ca-2021.crt', 'system'), REF)

    def test_main_success_and_failure_exit_codes_without_secret_output(self):
        with TemporaryDirectory() as directory:
            ca = Path(directory) / 'ca with spaces.crt'
            ca.write_text('artificial certificate; parser mocked')
            dsn = psycopg.conninfo.make_conninfo(DSN, sslrootcert=str(ca.resolve()))
            with patch.dict(os.environ, {'RISK_ALPHA_ADMIN_DSN': dsn}), patch.object(setup.ssl, 'create_default_context'):
                output = io.StringIO()
                connect = Mock(return_value=StrictConnection())
                with contextlib.redirect_stdout(output):
                    self.assertEqual(setup.main(connect=connect), 0)
                self.assertEqual(connect.call_args.kwargs['sslrootcert'], str(ca.resolve()))
                self.assertNotIn('artificial', output.getvalue())
                for error, code in (
                    (AttributeError('PRIVATE_DSN', name='ssl_in_use'), 'PSYCOPG_API_MISMATCH'),
                    (RuntimeError('PRIVATE_DSN'), 'VALIDATOR_PROGRAMMING_ERROR'),
                    (psycopg.OperationalError('certificate PRIVATE_DSN'), 'TLS_CERTIFICATE_VALIDATION_FAILED'),
                ):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(setup.main(connect=Mock(side_effect=error)), 1)
                    diagnostic = json.loads(output.getvalue())
                    self.assertEqual(diagnostic['exception_class'], type(error).__name__)
                    self.assertEqual(diagnostic['code'], code)
                    self.assertTrue(diagnostic['message'])
                    self.assertEqual(diagnostic['stage'], 'connection_and_identity')
                    self.assertNotIn('PRIVATE_DSN', output.getvalue())
                    self.assertNotIn('artificial', output.getvalue())

    def test_real_validator_process_nonzero_exit_without_configuration(self):
        env = os.environ.copy()
        env.pop('RISK_ALPHA_ADMIN_DSN', None)
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/alpha/validate_supabase_connection.py')],
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['code'], 'CONNECTION_NOT_CONFIGURED')
        self.assertEqual(result.stderr, '')
