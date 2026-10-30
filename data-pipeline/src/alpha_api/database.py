"""Remote session-pooler adapters with separate narrow identities."""
import os
import psycopg
from psycopg.types.json import Jsonb
from location_query.postgres import PostgresAssessmentReader, READER_ROLE


def connection_options(variable, role):
    try:
        options = psycopg.conninfo.conninfo_to_dict(os.environ[variable])
        # Supavisor routes logins as role.project-ref; current_user remains role.
        login = options.get('user', '')
        if login.split('.')[0] != role or options.get('sslmode') != 'verify-full':
            raise ValueError()
        if options.get('port', '5432') != '5432' or not options.get('host'):
            raise ValueError()
        return options
    except Exception:
        raise ValueError(f'{variable} requires a dedicated SSL-verified session connection.') from None


class RemoteReader:
    def __init__(self):
        self.options = connection_options('RISK_READER_DATABASE_URL', READER_ROLE)

    def lookup(self, cell):
        with psycopg.connect(**self.options, autocommit=True, connect_timeout=5, prepare_threshold=None) as conn:
            conn.read_only = True
            # Match the serving values exactly even when the server defaults to
            # extra_float_digits=0 (rounded float8 text output on Supabase).
            conn.execute('SET extra_float_digits = 3')
            conn.execute("SET statement_timeout = '5s'")
            return PostgresAssessmentReader(conn).lookup(cell)


class FeedbackWriter:
    def __init__(self):
        self.options = connection_options('FEEDBACK_DATABASE_URL', 'cuidado_ai_feedback_writer')

    def submit(self, value):
        with psycopg.connect(**self.options, connect_timeout=5, prepare_threshold=None) as conn:
            conn.execute("SET LOCAL statement_timeout = '5s'")
            role = conn.execute('SELECT current_user, session_user').fetchone()
            if role != ('cuidado_ai_feedback_writer', 'cuidado_ai_feedback_writer'):
                raise ValueError('Invalid feedback identity')
            conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value),))
