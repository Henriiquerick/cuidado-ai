"""Real commits in disposable LOCAL databases; no remote connection or real feedback."""
import os
from pathlib import Path
import unittest
import uuid
from unittest.mock import Mock

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient
from alpha_api.app import create_app
from alpha_api.feedback import LEGACY_REASONS, POSITIVE_REASONS, NEGATIVE_REASONS

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = '20261103000100_feedback_reason_taxonomy.sql'
BASE = {'helpful': True, 'reason_code': None, 'platform': 'android',
        'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires local PostgreSQL test admin')
class FeedbackCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.dsn = os.environ['RISK_TEST_ADMIN_DSN']
        options = psycopg.conninfo.conninfo_to_dict(self.dsn)
        if options.get('host') not in ('localhost', '127.0.0.1', '::1'):
            raise RuntimeError('Local test server required')
        suffix = uuid.uuid4().hex
        self.db = 'feedback_compat_test_' + suffix
        self.role = 'feedback_test_writer_' + suffix
        self.addCleanup(self.cleanup)
        with psycopg.connect(self.dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.db)))
        self.test_dsn = psycopg.conninfo.make_conninfo(self.dsn, dbname=self.db)
        self.conn = psycopg.connect(self.test_dsn, autocommit=True)
        with self.conn.transaction():
            for filename in ['20261023000100_product_feedback.sql', '20261031000100_feedback_comment.sql']:
                source = (ROOT / 'supabase/migrations' / filename).read_text(encoding='utf-8')
                # Cluster roles must not collide with any real local runtime role.
                self.conn.execute(source.replace('cuidado_ai_feedback_writer', self.role))
        self.original_definition = self.definition()
        self.original_acl = self.acl()
        for helpful in [True, False]:
            for reason in LEGACY_REASONS | {None}:
                self.submit(BASE | {'helpful': helpful, 'reason_code': reason})
        self.historical = self.rows()

    def cleanup(self):
        if hasattr(self, 'conn'):
            self.conn.close()
        with psycopg.connect(self.dsn, autocommit=True) as admin:
            # Names are generated above, quoted as identifiers, never taken from the DSN.
            admin.execute(sql.SQL('DROP DATABASE IF EXISTS {}').format(sql.Identifier(self.db)))
            admin.execute(sql.SQL('DROP ROLE IF EXISTS {}').format(sql.Identifier(self.role)))

    def definition(self):
        return self.conn.execute("SELECT pg_get_functiondef('feedback_private.submit_feedback(jsonb)'::regprocedure)").fetchone()[0]

    def acl(self):
        return self.conn.execute("SELECT proacl::text FROM pg_proc WHERE oid='feedback_private.submit_feedback(jsonb)'::regprocedure").fetchone()[0]

    def rows(self):
        return dict(self.conn.execute('SELECT feedback_id::text, to_jsonb(f) FROM feedback_private.product_feedback f').fetchall())

    def submit(self, value):
        with self.conn.transaction():
            self.conn.execute(sql.SQL('SET LOCAL ROLE {}').format(sql.Identifier(self.role)))
            self.conn.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(value),))

    def migrate(self):
        with self.conn.transaction():
            self.conn.execute((ROOT / 'supabase/migrations' / MIGRATION).read_text(encoding='utf-8'))
        self.assertEqual(self.acl(), self.original_acl)
        for key, old in self.historical.items():
            new = self.rows()[key].copy()
            self.assertIsNone(new.pop('taxonomy_version'))
            self.assertEqual(new, old)
        checks = self.conn.execute("SELECT convalidated FROM pg_constraint WHERE conrelid='feedback_private.product_feedback'::regclass").fetchall()
        self.assertTrue(checks and all(value for (value,) in checks))

    def test_database_matrix_accepts_legacy_and_strict_v2_without_reclassification(self):
        self.migrate()
        for helpful in [True, False]:
            for version in [None, 1, 2]:
                allowed = POSITIVE_REASONS if helpful else NEGATIVE_REASONS
                allowed = LEGACY_REASONS if version == 1 else allowed if version == 2 else allowed | LEGACY_REASONS
                for reason in LEGACY_REASONS | POSITIVE_REASONS | NEGATIVE_REASONS | {None, 'UNKNOWN'}:
                    payload = BASE | {'helpful': helpful, 'reason_code': reason}
                    if version is not None:
                        payload['taxonomy_version'] = version
                    before = self.rows()
                    with self.subTest(helpful=helpful, version=version, reason=reason):
                        if reason is None or reason in allowed:
                            self.submit(payload)
                            inserted = list((self.rows().keys() - before.keys()))
                            self.assertEqual(len(inserted), 1)
                            row = self.rows()[inserted[0]]
                            self.assertEqual(row['reason_code'], reason)
                            self.assertEqual(row['taxonomy_version'], version or (1 if reason is None or reason in LEGACY_REASONS else 2))
                        else:
                            with self.assertRaises(psycopg.errors.InvalidParameterValue):
                                self.submit(payload)
                            self.assertEqual(self.rows(), before)
        for value in [None, True, '2', 2.0, 3, [], {}]:
            with self.assertRaises(psycopg.errors.InvalidParameterValue):
                self.submit(BASE | {'taxonomy_version': value})
        # Old rows satisfy the new CHECK even on an UPDATE (no grandfathering loophole).
        with self.conn.transaction():
            self.conn.execute('UPDATE feedback_private.product_feedback SET app_version=app_version')
        with self.assertRaises(psycopg.errors.CheckViolation), self.conn.transaction():
            self.conn.execute("INSERT INTO feedback_private.product_feedback(helpful,reason_code,app_version,platform,assessment_status) VALUES(true,'GUIDANCE_NOT_USEFUL','1.0.0','android','ASSESSMENT_PARTIAL')")

    def test_old_apk_and_new_preview_through_new_http_backend_and_real_database(self):
        self.migrate()
        writer = Mock()
        writer.submit.side_effect = self.submit
        client = TestClient(create_app(Mock(), writer))
        old_count = 0
        for helpful in [True, False]:
            for reason in LEGACY_REASONS | {None}:
                response = client.post('/v1/feedback', json=BASE | {'helpful': helpful, 'reason_code': reason})
                self.assertEqual(response.status_code, 201)
                old_count += 1
        new_count = 0
        for helpful in [True, False]:
            reasons = POSITIVE_REASONS if helpful else NEGATIVE_REASONS
            for reason in reasons | {None}:
                response = client.post('/v1/feedback', json=BASE | {'helpful': helpful, 'reason_code': reason,
                    'taxonomy_version': 2, 'comment': '  dicas claras  '})
                self.assertEqual(response.status_code, 201)
                new_count += 1
        rows = list(self.rows().values())
        self.assertEqual(len(rows), len(self.historical) + old_count + new_count)
        self.assertEqual(sum(r['taxonomy_version'] == 1 for r in rows), old_count)
        self.assertEqual(sum(r['taxonomy_version'] == 2 for r in rows), new_count)
        self.assertTrue(all(r['comment'] == 'dicas claras' for r in rows if r['taxonomy_version'] == 2))
        for payload in [BASE | {'reason_code': 'GUIDANCE_NOT_USEFUL'}, BASE | {'reason_code': 'UNKNOWN'},
                        BASE | {'reason_code': 'USEFUL', 'taxonomy_version': 2}]:
            before = self.rows()
            self.assertEqual(client.post('/v1/feedback', json=payload).status_code, 400)
            self.assertEqual(self.rows(), before)

    def test_post_commit_rollback_keeps_every_v1_v2_row_and_restores_exact_function(self):
        self.migrate()
        for helpful, reason in [(True, 'GUIDANCE_USEFUL'), (False, 'GUIDANCE_NOT_USEFUL'), (True, 'OTHER'), (False, None)]:
            self.submit(BASE | {'helpful': helpful, 'reason_code': reason, 'taxonomy_version': 2, 'comment': 'dicas claras'})
        before = self.rows()
        # Independent connection proves both DDL and v2 writes are committed.
        with psycopg.connect(self.test_dsn) as observer:
            count = observer.execute('SELECT count(*) FROM feedback_private.product_feedback').fetchone()[0]
            self.assertEqual(count, len(self.historical) + 4)
            self.assertEqual(observer.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE taxonomy_version=2').fetchone()[0], 4)
        self.conn.execute((ROOT / 'supabase/rollbacks' / MIGRATION).read_text(encoding='utf-8'))
        self.assertEqual(self.conn.info.transaction_status, psycopg.pq.TransactionStatus.IDLE)
        self.assertEqual(self.definition(), self.original_definition)
        self.assertEqual(self.acl(), self.original_acl)
        self.assertEqual(self.rows(), before)
        with psycopg.connect(self.test_dsn) as observer:
            self.assertEqual(dict(observer.execute('SELECT feedback_id::text,to_jsonb(f) FROM feedback_private.product_feedback f').fetchall()), before)
        for name in ['product_feedback_reason_code_check', 'feedback_reason_matches_helpful_v2', 'feedback_taxonomy_version_check']:
            self.conn.execute(sql.SQL('ALTER TABLE feedback_private.product_feedback VALIDATE CONSTRAINT {}').format(sql.Identifier(name)))
        # Restored v1 behavior accepts old APK payloads, even old mismatched choices.
        self.submit(BASE | {'helpful': True, 'reason_code': 'MAP_UNHELPFUL'})
        for payload in [BASE | {'reason_code': 'GUIDANCE_USEFUL'}, BASE | {'taxonomy_version': 2}]:
            with self.assertRaises(psycopg.errors.InvalidParameterValue):
                self.submit(payload)
        self.assertEqual(len(self.rows()), len(before) + 1)
        self.assertTrue(all(self.rows()[key] == value for key, value in before.items()))
