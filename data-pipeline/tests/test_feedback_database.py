import os
from pathlib import Path
import unittest
import psycopg
from psycopg.types.json import Jsonb


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires local PostgreSQL test admin')
class FeedbackDatabaseTests(unittest.TestCase):
    def test_narrow_writer_and_rollback(self):
        root = Path(__file__).resolve().parents[2]
        with psycopg.connect(os.environ['RISK_TEST_ADMIN_DSN']) as conn:
            try:
                conn.execute((root / 'supabase/migrations/20261023000100_product_feedback.sql').read_text())
                conn.execute('SET LOCAL ROLE cuidado_ai_feedback_writer')
                value = {'helpful': False, 'reason_code': 'MAP_UNHELPFUL', 'platform': 'android',
                         'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}
                conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value),))
                for sql in ['SELECT * FROM feedback_private.product_feedback',
                            'DELETE FROM feedback_private.product_feedback',
                            "UPDATE feedback_private.product_feedback SET helpful = true"]:
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        with conn.transaction():
                            conn.execute(sql)
                with self.assertRaises(psycopg.Error):
                    with conn.transaction():
                        conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value | {'latitude': 0}),))
                conn.execute('RESET ROLE')
                self.assertEqual(conn.execute('SELECT count(*) FROM feedback_private.product_feedback').fetchone()[0], 1)
            finally:
                conn.rollback()
