"""Artificial bundles and real PostgreSQL integration tests; no copied SSP rows.

Set RISK_TEST_ADMIN_DSN to an administrator on a development server. Integration
tests create and destroy their own randomly named database, never the DSN's DB.
Without that variable integration tests are explicitly skipped, not simulated.
"""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import uuid

import h3
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from persistence.bundle import (CELL_COLUMNS, SNAPSHOT_COLUMNS, ServingBundle, canonical_json,
                                database_metadata, digest, read_bundle)
from persistence.postgres import activate_snapshot, load_snapshot, migrate
from risk.serving_contract import SCHEMA_PATH, to_table


def artifact(directory, sequence=1):
    metadata = {'generated_at': f'2026-03-{sequence:02d}T12:00:00Z',
                'reference_start': '2026-01-01', 'reference_end': '2026-02-28',
                'model_version': 'risk-serving-model-1.0.0+' + 'a' * 64, 'data_version': 'sha256:' + 'b' * 64}
    environment = {'python': 'artificial', 'h3': 'artificial', 'pyarrow': 'artificial', 'openpyxl': 'artificial'}
    identifier = digest({'metadata': metadata, 'environment': environment})
    rows = []
    for i in range(3):
        rows.append(metadata | {'contract_version': '1.0.0', 'reasons_version': '1.0.0',
            'h3_cell': h3.latlng_to_cell(-23.5 - .1 * i, -46.6, 8), 'h3_resolution': 8,
            'overall_index': None if i == 0 else 50.0, 'overall_confidence': 'LOW' if i == 0 else 'MEDIUM',
            'theft_index': None, 'theft_confidence': 'LOW', 'robbery_index': None, 'robbery_confidence': 'LOW',
            'sample_size': 3 if i == 0 else 24, 'active_days': 2 if i == 0 else 12, 'active_months': 2,
            'reasons': {'overall': ['LIMITED_SAMPLE'] if i == 0 else [],
                        'theft': ['INSUFFICIENT_CATEGORY_SUPPORT'], 'robbery': ['INSUFFICIENT_CATEGORY_SUPPORT']}})
    rows.sort(key=lambda r: r['h3_cell'])
    parquet = Path(directory) / 'risk_serving_snapshot.parquet'
    pq.write_table(to_table(rows).replace_schema_metadata({b'snapshot_id': identifier.encode(), b'contract_version': b'1.0.0'}), parquet)
    manifest = {'snapshot_id': identifier, 'metadata': metadata, 'environment': environment,
                'contract_version': '1.0.0', 'reasons_version': '1.0.0',
                'schema_sha256': hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest(),
                'parquet_sha256': hashlib.sha256(parquet.read_bytes()).hexdigest(),
                'summary': {'cells': len(rows), 'sample_events': sum(r['sample_size'] for r in rows)}}
    (Path(directory) / 'manifest.json').write_text(canonical_json(manifest), encoding='utf-8')
    return read_bundle(directory)


class BundleTests(unittest.TestCase):
    def test_self_contained_and_deterministic(self):
        with TemporaryDirectory() as directory:
            a = artifact(directory)
            b = read_bundle(directory)
            self.assertEqual(a, b)
            self.assertEqual(a.content_sha256, digest(list(a.rows)))
            self.assertEqual(len(list(Path(directory).iterdir())), 2)

    def test_manifest_tampering_and_reconciliation(self):
        for key, value in [('snapshot_id', 'c' * 64), ('parquet_sha256', 'd' * 64),
                           ('schema_sha256', 'e' * 64), ('contract_version', '2.0.0'),
                           ('reasons_version', '2.0.0'), ('summary', {'cells': 4, 'sample_events': 51})]:
            with self.subTest(key=key), TemporaryDirectory() as directory:
                artifact(directory)
                path = Path(directory) / 'manifest.json'
                manifest = json.loads(path.read_text(encoding='utf-8'))
                manifest[key] = value
                path.write_text(canonical_json(manifest), encoding='utf-8')
                with self.assertRaises(ValueError):
                    read_bundle(directory)

    def test_manifest_and_parquet_metadata_must_match(self):
        with TemporaryDirectory() as directory:
            artifact(directory)
            path = Path(directory) / 'manifest.json'
            manifest = json.loads(path.read_text(encoding='utf-8'))
            manifest['metadata']['generated_at'] = '2026-03-02T12:00:00Z'
            manifest['snapshot_id'] = digest({'metadata': manifest['metadata'], 'environment': manifest['environment']})
            path.write_text(canonical_json(manifest), encoding='utf-8')
            with self.assertRaises(ValueError):
                read_bundle(directory)

    def test_invalid_contract_cannot_pass_even_with_updated_file_hash(self):
        import pyarrow as pa
        for field, value in [('h3_resolution', 9), ('overall_confidence', 'HIGH'), ('overall_index', -1.0),
                             ('reasons', {'overall': ['A phrase'], 'theft': [], 'robbery': []})]:
            with self.subTest(field=field), TemporaryDirectory() as directory:
                artifact(directory)
                path = Path(directory) / 'risk_serving_snapshot.parquet'
                table = pq.read_table(path)
                rows = table.to_pylist()
                rows[0][field] = value
                pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), path)
                manifest_path = Path(directory) / 'manifest.json'
                manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
                manifest['parquet_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
                manifest_path.write_text(canonical_json(manifest), encoding='utf-8')
                with self.assertRaises(ValueError):
                    read_bundle(directory)

    def test_duplicate_json_keys_rejected(self):
        with TemporaryDirectory() as directory:
            artifact(directory)
            path = Path(directory) / 'manifest.json'
            path.write_text('{"snapshot_id":"a","snapshot_id":"b"}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Duplicate JSON'):
                read_bundle(directory)


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Real PostgreSQL requires RISK_TEST_ADMIN_DSN; no database test was simulated.')
class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        from psycopg import sql
        cls.psycopg = psycopg
        cls.sql = sql
        cls.admin_dsn = os.environ['RISK_TEST_ADMIN_DSN']
        cls.dbname = 'risk_persistence_test_' + uuid.uuid4().hex
        with psycopg.connect(cls.admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(cls.dbname)))
        cls.dsn = psycopg.conninfo.make_conninfo(cls.admin_dsn, dbname=cls.dbname)

    @classmethod
    def tearDownClass(cls):
        with cls.psycopg.connect(cls.admin_dsn, autocommit=True) as admin:
            # Exact randomly generated test database only; never the input DSN DB.
            if not cls.dbname.startswith('risk_persistence_test_'):
                raise RuntimeError('Refusing to remove a non-test database.')
            admin.execute(cls.sql.SQL('DROP DATABASE {}').format(cls.sql.Identifier(cls.dbname)))

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.bundle = artifact(self.directory.name)
        self.connection = self.psycopg.connect(self.dsn, autocommit=True)
        self.addCleanup(self.connection.close)
        self.assertEqual(self.connection.info.dbname, self.dbname)
        self.connection.execute('DROP SCHEMA IF EXISTS risk_private CASCADE')
        migrate(self.connection)

    def second_bundle(self):
        return artifact(self.directory.name, sequence=2)

    def test_alpha_guarded_activation_changes_only_active_state(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
        from activate_approved_snapshot import activate_guarded
        load_snapshot(self.connection, self.bundle)
        result = activate_guarded(self.connection, self.bundle)
        self.assertEqual(result['before']['active_snapshots'], 0)
        self.assertEqual(result['post_commit']['active_snapshots'], 1)
        self.assertEqual(result['post_commit']['cells'], 3)
        self.assertEqual(result['only_changed_field'], 'is_active')
        with self.assertRaisesRegex(ValueError, 'UNEXPECTED_SNAPSHOT_STATE'):
            activate_guarded(self.connection, self.bundle)

    def test_alpha_activation_refuses_content_mismatch(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
        from activate_approved_snapshot import activate_guarded
        load_snapshot(self.connection, self.bundle)
        different = replace(self.bundle, content_sha256='f' * 64)
        with self.assertRaises(ValueError):
            activate_guarded(self.connection, different)
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0], 0)

    def test_alpha_activation_rolls_back_if_post_check_fails(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
        import activate_approved_snapshot as activation
        load_snapshot(self.connection, self.bundle)
        original = activation.inspect
        def fail_after(cursor, bundle, *, active):
            if active:
                raise ValueError('Artificial post-check failure')
            return original(cursor, bundle, active=active)
        with patch.object(activation, 'inspect', side_effect=fail_after):
            with self.assertRaisesRegex(ValueError, 'Artificial'):
                activation.activate_guarded(self.connection, self.bundle)
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0], 0)
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.risk_cell_assessments').fetchone()[0], 3)

    def test_float_transport_precision_preserves_indices(self):
        rows = deepcopy(list(self.bundle.rows))
        row = next(row for row in rows if row['overall_index'] is not None)
        row['overall_index'] = 57.123456789012344
        bundle = replace(self.bundle, rows=tuple(rows), content_sha256=digest(rows))
        self.connection.execute('SET extra_float_digits = 0')
        with self.assertRaisesRegex(ValueError, 'contract content differs'):
            load_snapshot(self.connection, bundle)
        self.assert_empty()
        self.connection.execute('SET extra_float_digits = 3')
        self.assertEqual(load_snapshot(self.connection, bundle)['status'], 'loaded')
        actual = self.connection.execute('SELECT overall_index FROM risk_private.risk_cell_assessments WHERE h3_cell=%s',
                                         (row['h3_cell'],)).fetchone()[0]
        self.assertEqual(actual, row['overall_index'])

    def insert_metadata(self, bundle=None, **changes):
        metadata = database_metadata(bundle or self.bundle) | changes
        self.connection.execute('INSERT INTO risk_private.risk_snapshots (' + ', '.join(SNAPSHOT_COLUMNS) +
            ') VALUES (' + ', '.join(['%s'] * len(SNAPSHOT_COLUMNS)) + ')', tuple(metadata[k] for k in SNAPSHOT_COLUMNS))

    def insert_row(self, row, snapshot_id=None):
        from psycopg.types.json import Jsonb
        columns = ('snapshot_id', *CELL_COLUMNS)
        self.connection.execute('INSERT INTO risk_private.risk_cell_assessments (' + ', '.join(columns) +
            ') VALUES (' + ', '.join(['%s'] * len(columns)) + ')',
            (snapshot_id or self.bundle.snapshot_id, *(Jsonb(row[k]) if k == 'reasons' else row[k] for k in CELL_COLUMNS)))

    def assert_empty(self):
        for table in ('risk_snapshots', 'risk_cell_assessments'):
            self.assertEqual(self.connection.execute(f'SELECT count(*) FROM risk_private.{table}').fetchone()[0], 0)

    def test_creation_load_reconciliation_nulls_and_reasons(self):
        result = load_snapshot(self.connection, self.bundle)
        self.assertEqual(result['persisted_cells'], 3)
        self.assertFalse(result['is_active'])
        count = self.connection.execute('SELECT count(*), count(overall_index), count(theft_index) FROM risk_private.risk_cell_assessments').fetchone()
        self.assertEqual(count, (3, 2, 0))
        stored = self.connection.execute('SELECT reasons FROM risk_private.risk_cell_assessments ORDER BY h3_cell').fetchall()
        self.assertEqual([r[0] for r in stored], [r['reasons'] for r in self.bundle.rows])
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.active_risk_cell_assessments').fetchone()[0], 0)

    def test_database_constraints(self):
        high = next(r for r in self.bundle.rows if r['overall_index'] is not None)
        low = next(r for r in self.bundle.rows if r['overall_index'] is None)
        variants = [high | {key: value} for key, value in [('h3_resolution', 9), ('overall_index', -1),
            ('overall_index', 101), ('overall_index', float('nan')), ('overall_index', float('inf')),
            ('overall_index', None), ('overall_confidence', 'HIGH'), ('overall_confidence', 'LOW'),
            ('active_days', 90), ('active_months', 3), ('sample_size', 0), ('h3_cell', 'bad')]]
        variants += [low | {'overall_index': 0}]
        for row in variants:
            with self.subTest(row=row), self.assertRaises(self.psycopg.errors.CheckViolation):
                with self.connection.transaction():
                    self.insert_metadata()
                    self.insert_row(row)
            self.assert_empty()

    def test_reasons_json_and_scope_availability(self):
        original = self.bundle.rows[0]
        for reasons in (None, [], {}, {'overall': [], 'theft': [], 'robbery': []},
                        original['reasons'] | {'extra': []}, original['reasons'] | {'theft': ['unknown']},
                        original['reasons'] | {'theft': ['INSUFFICIENT_CATEGORY_SUPPORT'] * 2}):
            with self.subTest(reasons=reasons), self.assertRaises(self.psycopg.IntegrityError):
                with self.connection.transaction():
                    self.insert_metadata()
                    self.insert_row(original | {'reasons': reasons})
            self.assert_empty()

    def test_each_category_preserves_null_and_confidence_pair(self):
        for scope in ('theft', 'robbery'):
            for index, confidence in [(0, 'LOW'), (None, 'MEDIUM'), (1, 'HIGH'), (-1, 'MEDIUM'), (101, 'MEDIUM')]:
                with self.subTest(scope=scope, index=index, confidence=confidence), self.assertRaises(self.psycopg.errors.CheckViolation):
                    with self.connection.transaction():
                        self.insert_metadata()
                        row = deepcopy(self.bundle.rows[0])
                        row[f'{scope}_index'] = index
                        row[f'{scope}_confidence'] = confidence
                        row['reasons'][scope] = [] if index is not None else ['INSUFFICIENT_CATEGORY_SUPPORT']
                        self.insert_row(row)
                self.assert_empty()

    def test_reference_boundary_and_metadata_versions(self):
        from datetime import datetime, timezone
        for changes in ({'contract_version': '2.0.0'}, {'reasons_version': '2.0.0'},
                        {'generated_at': datetime(2026, 3, 1, 2, 59, 59, tzinfo=timezone.utc)}):
            with self.subTest(changes=changes), self.assertRaises(self.psycopg.errors.CheckViolation):
                with self.connection.transaction():
                    self.insert_metadata(**changes)
            self.assert_empty()

    def test_existing_content_is_read_and_compared_even_if_header_unchanged(self):
        load_snapshot(self.connection, self.bundle)
        # Simulate corruption by a database owner outside the supported lifecycle.
        # The normal runtime cannot disable triggers or modify completed rows.
        self.connection.execute('ALTER TABLE risk_private.risk_cell_assessments DISABLE TRIGGER risk_assessment_guard')
        try:
            self.connection.execute('UPDATE risk_private.risk_cell_assessments SET overall_index = 51 WHERE overall_index IS NOT NULL')
        finally:
            self.connection.execute('ALTER TABLE risk_private.risk_cell_assessments ENABLE TRIGGER risk_assessment_guard')
        with self.assertRaisesRegex(ValueError, 'contract content differs'):
            load_snapshot(self.connection, self.bundle)

    def test_duplicate_cell_and_fk(self):
        with self.assertRaises(self.psycopg.errors.ForeignKeyViolation):
            self.insert_row(self.bundle.rows[0])
        with self.assertRaises(self.psycopg.errors.UniqueViolation):
            with self.connection.transaction():
                self.insert_metadata()
                self.insert_row(self.bundle.rows[0])
                self.insert_row(self.bundle.rows[0])
        self.assert_empty()

    def test_incomplete_commit_and_activation_rejected(self):
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self.connection.transaction():
                self.insert_metadata()
                self.insert_row(self.bundle.rows[0])
        self.assert_empty()
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self.connection.transaction():
                self.insert_metadata()
                self.insert_row(self.bundle.rows[0])
                self.connection.execute('SELECT risk_private.activate_snapshot(%s)', (self.bundle.snapshot_id,))
        self.assert_empty()

    def test_finish_rejects_wrong_counts(self):
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self.connection.transaction():
                self.insert_metadata(expected_cell_count=4)
                for row in self.bundle.rows:
                    self.insert_row(row)
                self.connection.execute('SELECT risk_private.finish_snapshot(%s)', (self.bundle.snapshot_id,))
        self.assert_empty()

    def test_mid_load_error_rolls_back_metadata_and_all_rows(self):
        self.connection.execute("""CREATE FUNCTION risk_private.fail_test_row() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              IF (SELECT count(*) FROM risk_private.risk_cell_assessments) = 1 THEN
                RAISE EXCEPTION 'Injected mid-load failure';
              END IF; RETURN NEW; END $$;
            CREATE TRIGGER injected_failure BEFORE INSERT ON risk_private.risk_cell_assessments
              FOR EACH ROW EXECUTE FUNCTION risk_private.fail_test_row();""")
        with self.assertRaises(self.psycopg.Error):
            load_snapshot(self.connection, self.bundle)
        self.assert_empty()

    def test_python_reconciliation_error_rolls_back(self):
        with patch('persistence.postgres.reconcile', side_effect=ValueError('Injected reconciliation failure')):
            with self.assertRaises(ValueError):
                load_snapshot(self.connection, self.bundle)
        self.assert_empty()

    def test_idempotence_checks_content_not_only_id(self):
        load_snapshot(self.connection, self.bundle)
        self.assertEqual(load_snapshot(self.connection, self.bundle)['status'], 'already_loaded')
        rows = deepcopy(list(self.bundle.rows))
        row = next(r for r in rows if r['overall_index'] is not None)
        row['overall_index'] += 1
        altered = replace(self.bundle, rows=tuple(rows), content_sha256=digest(rows))
        with self.assertRaisesRegex(ValueError, 'differs'):
            load_snapshot(self.connection, altered)
        self.assertEqual(load_snapshot(self.connection, self.bundle)['persisted_cells'], 3)

    def test_activation_separate_and_old_snapshots_retained(self):
        load_snapshot(self.connection, self.bundle)
        activate_snapshot(self.connection, self.bundle.snapshot_id)
        second = self.second_bundle()
        load_snapshot(self.connection, second)
        self.assertEqual(self.connection.execute('SELECT snapshot_id FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0], self.bundle.snapshot_id)
        activate_snapshot(self.connection, second.snapshot_id)
        activate_snapshot(self.connection, second.snapshot_id)
        self.assertEqual(self.connection.execute('SELECT DISTINCT snapshot_id FROM risk_private.active_risk_cell_assessments').fetchall(), [(second.snapshot_id,)])
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.risk_snapshots').fetchone()[0], 2)
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            activate_snapshot(self.connection, 'f' * 64)
        self.assertEqual(self.connection.execute('SELECT snapshot_id FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0], second.snapshot_id)

    def test_only_one_active_and_immutable_data(self):
        load_snapshot(self.connection, self.bundle)
        load_snapshot(self.connection, self.second_bundle())
        with self.assertRaises(self.psycopg.errors.UniqueViolation):
            self.connection.execute('UPDATE risk_private.risk_snapshots SET is_active = true')
        for statement in ("UPDATE risk_private.risk_snapshots SET snapshot_id = repeat('f',64)",
                          "UPDATE risk_private.risk_snapshots SET model_version = 'changed'",
                          'UPDATE risk_private.risk_snapshots SET is_complete = false',
                          'DELETE FROM risk_private.risk_snapshots',
                          'UPDATE risk_private.risk_cell_assessments SET overall_index = 0',
                          'DELETE FROM risk_private.risk_cell_assessments',
                          'TRUNCATE risk_private.risk_cell_assessments'):
            with self.subTest(statement=statement), self.assertRaises(self.psycopg.errors.CheckViolation):
                self.connection.execute(statement)
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            self.insert_row(self.bundle.rows[0])

    def test_concurrent_loads_and_activations(self):
        def load():
            with self.psycopg.connect(self.dsn, autocommit=True) as connection:
                return load_snapshot(connection, self.bundle)['status']
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(lambda _: load(), range(2))), ['already_loaded', 'loaded'])
        second = self.second_bundle()
        load_snapshot(self.connection, second)
        def activate(identifier):
            with self.psycopg.connect(self.dsn, autocommit=True) as connection:
                return activate_snapshot(connection, identifier)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(activate, [self.bundle.snapshot_id, second.snapshot_id]))
        self.assertEqual(self.connection.execute('SELECT count(*) FROM risk_private.risk_snapshots WHERE is_active').fetchone()[0], 1)

    def test_untrusted_role_has_no_read_write_or_activation(self):
        role = 'risk_untrusted_test_' + uuid.uuid4().hex
        identifier = self.sql.Identifier(role)
        try:
            self.connection.execute(self.sql.SQL('CREATE ROLE {} NOLOGIN').format(identifier))
            for table in ('risk_snapshots', 'risk_cell_assessments', 'active_risk_cell_assessments'):
                for privilege in ('SELECT', 'INSERT', 'UPDATE', 'DELETE'):
                    self.assertFalse(self.connection.execute('SELECT has_table_privilege(%s, %s, %s)', (role, 'risk_private.' + table, privilege)).fetchone()[0])
            self.assertFalse(self.connection.execute("SELECT has_function_privilege(%s, 'risk_private.activate_snapshot(text)', 'EXECUTE')", (role,)).fetchone()[0])
            self.connection.execute(self.sql.SQL('SET ROLE {}').format(identifier))
            with self.assertRaises(self.psycopg.errors.InsufficientPrivilege):
                self.connection.execute('SELECT risk_private.activate_snapshot(%s)', (self.bundle.snapshot_id,))
        finally:
            self.connection.execute('RESET ROLE')
            self.connection.execute(self.sql.SQL('DROP ROLE {}').format(identifier))


if __name__ == '__main__':
    unittest.main()
