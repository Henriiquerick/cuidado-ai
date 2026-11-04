import os
from pathlib import Path
import unittest
import psycopg
from psycopg.types.json import Jsonb


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires local PostgreSQL test admin')
class FeedbackDatabaseTests(unittest.TestCase):
    def test_reason_taxonomy_upgrade_preserves_legacy_rows_and_checks_new_writes(self):
        from alpha_api.feedback import POSITIVE_REASONS, NEGATIVE_REASONS, LEGACY_REASONS
        root = Path(__file__).resolve().parents[2]
        options = psycopg.conninfo.conninfo_to_dict(os.environ['RISK_TEST_ADMIN_DSN'])
        self.assertIn(options.get('host'), ('localhost', '127.0.0.1', '::1'))
        with psycopg.connect(os.environ['RISK_TEST_ADMIN_DSN']) as conn:
            try:
                for name in ['20261023000100_product_feedback.sql', '20261031000100_feedback_comment.sql']:
                    conn.execute((root / 'supabase/migrations' / name).read_text(encoding='utf-8'))
                legacy = {'helpful': True, 'reason_code': 'MAP_UNHELPFUL', 'platform': 'android',
                          'app_version': '0.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}
                conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(legacy),))
                before = conn.execute('SELECT * FROM feedback_private.product_feedback').fetchall()
                conn.execute((root / 'supabase/migrations/20261103000100_feedback_reason_taxonomy.sql').read_text(encoding='utf-8'))
                after = conn.execute('SELECT * FROM feedback_private.product_feedback').fetchall()
                self.assertEqual(before, [row[:-1] for row in after])
                self.assertTrue(all(row[-1] is None for row in after))
                conn.execute('SET LOCAL ROLE cuidado_ai_feedback_writer')
                for helpful in [True, False]:
                    allowed = (POSITIVE_REASONS if helpful else NEGATIVE_REASONS) | LEGACY_REASONS
                    for reason in POSITIVE_REASONS | NEGATIVE_REASONS | {None, 'USEFUL', 'MAP_UNHELPFUL'}:
                        value = legacy | {'helpful': helpful, 'reason_code': reason}
                        if reason is None or reason in allowed:
                            with conn.transaction():
                                conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value),))
                        else:
                            with self.assertRaises(psycopg.errors.InvalidParameterValue), conn.transaction():
                                conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value),))
                for sql in ['SELECT * FROM feedback_private.product_feedback', 'DELETE FROM feedback_private.product_feedback']:
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                        conn.execute(sql)
                conn.execute('RESET ROLE')
                with self.assertRaises(psycopg.errors.CheckViolation), conn.transaction():
                    conn.execute("INSERT INTO feedback_private.product_feedback(helpful,reason_code,app_version,platform,assessment_status) VALUES (true,'GUIDANCE_NOT_USEFUL','1.0.0','android','ASSESSMENT_PARTIAL')")
            finally:
                conn.rollback()

    def test_narrow_writer_and_rollback(self):
        root = Path(__file__).resolve().parents[2]
        with psycopg.connect(os.environ['RISK_TEST_ADMIN_DSN']) as conn:
            try:
                conn.execute((root / 'supabase/migrations/20261023000100_product_feedback.sql').read_text())
                conn.execute((root / 'supabase/migrations/20261031000100_feedback_comment.sql').read_text(encoding='utf-8'))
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
                self.assertIsNone(conn.execute('SELECT comment FROM feedback_private.product_feedback').fetchone()[0])
                conn.execute('SET LOCAL ROLE cuidado_ai_feedback_writer')
                for comment in ['  Mais detalhes no mapa.  ', ' \n ', 'á' * 500]:
                    conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value | {'comment': comment}),))
                for comment in ['x' * 501, '<b>texto</b>', '&lt;script&gt;', 'pessoa@example.invalid',
                                '+55 (11) 99999-9999', '-23.559, -46.615', '88a8100c01fffff',
                                '12345678-1234-1234-1234-123456789abc', 'Nome: Pessoa Teste',
                                'João da Silva', 'texto\u200boculto', [], True, 123]:
                    with self.subTest(comment_type=type(comment).__name__), self.assertRaises(psycopg.Error):
                        with conn.transaction():
                            conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value | {'comment': comment}),))
                conn.execute('RESET ROLE')
                comments = [r[0] for r in conn.execute('SELECT comment FROM feedback_private.product_feedback').fetchall()]
                self.assertCountEqual(comments, [None, None, 'Mais detalhes no mapa.', 'á' * 500])
            finally:
                conn.rollback()
