"""Bootstrap regression checks on an isolated local database, no real SSP rows."""
import os
from pathlib import Path
import sys
import unittest
import uuid
from unittest.mock import patch

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
from prepare_supabase import apply_migrations
import prepare_supabase


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires local PostgreSQL test admin')
class AlphaBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.admin_dsn = os.environ['RISK_TEST_ADMIN_DSN']
        options = psycopg.conninfo.conninfo_to_dict(self.admin_dsn)
        if options.get('host') not in ('localhost', '127.0.0.1', '::1'):
            raise RuntimeError('Local test server required')
        self.db = 'alpha_bootstrap_test_' + uuid.uuid4().hex
        with psycopg.connect(self.admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.db)))
        self.conn = psycopg.connect(psycopg.conninfo.make_conninfo(self.admin_dsn, dbname=self.db))

    def tearDown(self):
        self.conn.rollback()
        self.conn.close()
        with psycopg.connect(self.admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(self.db)))

    def test_idempotency_and_checksum_drift(self):
        # Outer transaction guarantees rollback of test roles as well as schemas.
        self.conn.execute('SELECT 1')
        self.assertEqual(apply_migrations(self.conn)['status'], 'applied')
        self.assertEqual(apply_migrations(self.conn)['status'], 'already_applied')
        self.conn.execute("UPDATE alpha_operations.migration_history SET sha256='modified'")
        with self.assertRaisesRegex(ValueError, 'MIGRATION_HISTORY_MISMATCH'):
            apply_migrations(self.conn)
        self.conn.rollback()
        self.assertIsNone(self.conn.execute("SELECT to_regclass('alpha_operations.migration_history')").fetchone()[0])

    def test_existing_unmanaged_schema_is_not_overwritten(self):
        self.conn.execute('CREATE SCHEMA risk_private')
        with self.assertRaisesRegex(ValueError, 'UNMANAGED_ALPHA_SCHEMA'):
            apply_migrations(self.conn)
        self.assertIsNone(self.conn.execute("SELECT to_regclass('alpha_operations.migration_history')").fetchone()[0])

    def test_additive_comment_migration_preserves_existing_feedback(self):
        self.conn.execute('SELECT 1')
        comment_index = prepare_supabase.MIGRATIONS.index('20261031000100_feedback_comment.sql')
        with patch.object(prepare_supabase, 'MIGRATIONS', prepare_supabase.MIGRATIONS[:comment_index]):
            apply_migrations(self.conn)
        self.conn.execute("INSERT INTO feedback_private.product_feedback(helpful, app_version, platform, assessment_status) VALUES (true, '0.0.0', 'android', 'ASSESSMENT_PARTIAL')")
        before = self.conn.execute('SELECT feedback_id, created_at, helpful FROM feedback_private.product_feedback').fetchall()
        self.assertEqual(apply_migrations(self.conn)['status'], 'applied')
        self.assertEqual(self.conn.execute('SELECT feedback_id, created_at, helpful FROM feedback_private.product_feedback').fetchall(), before)
        self.assertIsNone(self.conn.execute('SELECT comment FROM feedback_private.product_feedback').fetchone()[0])
        self.assertEqual(apply_migrations(self.conn)['status'], 'already_applied')
