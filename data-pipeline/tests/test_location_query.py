"""Artificial lookup tests and real PostgreSQL tests in a disposable database."""

from copy import deepcopy
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import date
import ast
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch, MagicMock
import uuid

import h3
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from location_query.postgres import open_reader, PostgresAssessmentReader, READER_ROLE
from location_query.service import assess_location
from location_query.geography import location_to_serving_cell
from persistence.bundle import digest
from persistence.postgres import activate_snapshot, load_snapshot, migrate
from test_persistence import artifact

MIGRATION = ROOT / 'supabase/migrations/20261022000100_location_risk_query.sql'
SCHEMA = json.loads((ROOT / 'contracts/location-risk-query.v1.schema.json').read_text(encoding='utf-8'))


def stored_row():
    return {'snapshot_id': 'a' * 64, 'serving_contract_version': '1.0.0', 'reasons_version': '1.0.0',
            'reference_start': date(2026, 1, 1), 'reference_end': date(2026, 2, 28),
            'model_version': 'risk-serving-model-1.0.0+' + 'b' * 64, 'data_version': 'sha256:' + 'c' * 64,
            'h3_cell': location_to_serving_cell(-23.55, -46.63), 'overall_index': 0.0, 'overall_confidence': 'MEDIUM',
            'theft_index': 70.0, 'theft_confidence': 'MEDIUM', 'robbery_index': 80.0, 'robbery_confidence': 'MEDIUM',
            'reasons': {'overall': [], 'theft': [], 'robbery': ['RECENT_ROBBERY_CONCENTRATION']}}


class LocationQueryTests(unittest.TestCase):
    def test_common_point_and_fixed_synthetic_boundary_regressions(self):
        # Fixed points on a decimal grid, never copied from SSP incidents.
        cases = [(-23.5505, -46.6333, '89a8100c02fffff', '88a8100c03fffff', '88a8100c03fffff'),
                 (-23.559, -46.615, '89a8100c297ffff', '88a8100c05fffff', '88a8100c29fffff'),
                 (-23.558, -46.634, '89a8100c0abffff', '88a8100c01fffff', '88a8100c0bfffff'),
                 (-23.558, -46.624, '89a8100c00bffff', '88a8100c05fffff', '88a8100c01fffff')]
        for lat, lon, r9, direct, parent in cases:
            with self.subTest(lat=lat, lon=lon):
                self.assertEqual(h3.latlng_to_cell(lat, lon, 9), r9)
                self.assertEqual(h3.latlng_to_cell(lat, lon, 8), direct)
                self.assertEqual(location_to_serving_cell(lat, lon), parent)
                self.assertEqual(location_to_serving_cell(lat, lon), h3.cell_to_parent(r9, 8))
                reader = Mock(lookup=Mock(return_value=None))
                result = assess_location(lat, lon, reader)
                reader.lookup.assert_called_once_with(parent)
                self.assertEqual(result['h3_cell'], parent)

    def test_operational_service_and_cli_never_request_direct_r8(self):
        from location_query import cli
        actual_conversion = h3.latlng_to_cell
        def guarded_conversion(lat, lon, resolution):
            self.assertEqual(resolution, 9)
            return actual_conversion(lat, lon, resolution)
        reader = Mock(lookup=Mock(return_value=None))
        context = MagicMock()
        context.__enter__.return_value = reader
        with patch('h3.latlng_to_cell', side_effect=guarded_conversion) as convert:
            assess_location(-23.559, -46.615, reader)
            with patch.object(cli, 'open_reader', return_value=context), \
                 patch.dict(os.environ, {'RISK_READER_DATABASE_URL': 'artificial'}), \
                 patch.object(sys, 'argv', ['cli', '-23.559', '-46.615']), redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(), 0)
            self.assertGreater(convert.call_count, 0)
        for call in reader.lookup.call_args_list:
            self.assertEqual(call.args, ('88a8100c29fffff',))
        # Keep coordinate conversion centralized even if new runtime files appear.
        for path in (ROOT / 'data-pipeline/src/location_query').glob('*.py'):
            calls = [n for n in ast.walk(ast.parse(path.read_text(encoding='utf-8')))
                     if isinstance(n, ast.Call) and
                     ((isinstance(n.func, ast.Attribute) and n.func.attr in ('latlng_to_cell', 'cell_to_parent')) or
                      (isinstance(n.func, ast.Name) and n.func.id in ('latlng_to_cell', 'cell_to_parent')))]
            if calls:
                self.assertEqual(path.name, 'geography.py')

    def test_valid_r8_deterministic_and_boundaries(self):
        for lat, lon in [(-23.55, -46.63), (0, 0), (90, 180), (-90, -180),
                         (90, -180), (-90, 180), (0, 180), (0, -180), (-0.0, 0.0)]:
            cell = location_to_serving_cell(lat, lon)
            self.assertEqual(cell, h3.cell_to_parent(h3.latlng_to_cell(lat, lon, 9), 8))
            self.assertEqual(cell, location_to_serving_cell(lat, lon))
            self.assertEqual(h3.get_resolution(cell), 8)

    def test_invalid_latitude_longitude_never_queries(self):
        for lat, lon in [(91, 0), (-91, 0), (0, 181), (0, -181), (float('nan'), 0),
                         (0, float('inf')), (None, 0), (0, None), ('-23.5', -46.6),
                         (True, 0), (0, False), ([], 0), (10 ** 1000, 0)]:
            with self.subTest(lat=lat, lon=lon):
                reader = Mock()
                result = assess_location(lat, lon, reader)
                self.assertEqual(result['status'], 'INVALID_LOCATION')
                self.assertIsNone(result['h3_cell'])
                self.assertIsNone(result['overall'])
                reader.lookup.assert_not_called()

    def test_available_preserves_zero_and_reasons(self):
        row = stored_row()
        reader = Mock(lookup=Mock(return_value=row))
        result = assess_location(-23.55, -46.63, reader)
        self.assertEqual(result['status'], 'ASSESSMENT_AVAILABLE')
        self.assertEqual(result['overall']['index'], 0.0)
        self.assertEqual(result['robbery']['reasons'], row['reasons']['robbery'])
        result['robbery']['reasons'].clear()
        self.assertEqual(row['reasons']['robbery'], ['RECENT_ROBBERY_CONCENTRATION'])
        reader.lookup.assert_called_once_with(row['h3_cell'])
        self.assertEqual(set(result), set(SCHEMA['required']))
        self.assertEqual(set(result['overall']), {'index', 'confidence', 'reasons'})

    def test_partial_and_all_null_are_observed(self):
        row = stored_row()
        for scope in ('overall', 'theft', 'robbery'):
            row[f'{scope}_index'] = None
            row[f'{scope}_confidence'] = 'LOW'
            row['reasons'][scope] = ['LIMITED_SAMPLE' if scope == 'overall' else 'INSUFFICIENT_CATEGORY_SUPPORT']
            result = assess_location(-23.55, -46.63, Mock(lookup=Mock(return_value=row)))
            self.assertEqual(result['status'], 'ASSESSMENT_PARTIAL')
            self.assertIsNone(result[scope]['index'])
            self.assertEqual(result[scope]['confidence'], 'LOW')

    def test_no_snapshot_and_unobserved_keep_distinct_metadata(self):
        result = assess_location(0, 0, Mock(lookup=Mock(return_value=None)))
        self.assertEqual(result['status'], 'NO_ACTIVE_SNAPSHOT')
        self.assertIsNone(result['snapshot_id'])
        self.assertIsNotNone(result['h3_cell'])
        row = stored_row() | {'h3_cell': None}
        result = assess_location(0, 0, Mock(lookup=Mock(return_value=row)))
        self.assertEqual(result['status'], 'CELL_NOT_OBSERVED')
        self.assertEqual(result['snapshot_id'], row['snapshot_id'])
        self.assertIsNone(result['overall'])

    def test_unexpected_failures_not_mapped_to_missing_data(self):
        reader = Mock(lookup=Mock(side_effect=RuntimeError('connection failed')))
        with self.assertRaises(RuntimeError):
            assess_location(0, 0, reader)
        for changes in ({'serving_contract_version': '2.0.0'}, {'reasons_version': '2.0.0'},
                         {'h3_cell': location_to_serving_cell(0, 0)}):
            with self.assertRaises(ValueError):
                assess_location(-23.55, -46.63, Mock(lookup=Mock(return_value=stored_row() | changes)))


@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN') and os.environ.get('RISK_READER_DATABASE_URL'),
                     'Real PostgreSQL requires admin and dedicated reader DSNs; no simulation.')
class LocationPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin_dsn = os.environ['RISK_TEST_ADMIN_DSN']
        cls.dbname = 'risk_query_test_' + uuid.uuid4().hex
        with psycopg.connect(cls.admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(cls.dbname)))
        cls.dsn = make_conninfo(cls.admin_dsn, dbname=cls.dbname)
        cls.reader_dsn = make_conninfo(os.environ['RISK_READER_DATABASE_URL'], dbname=cls.dbname)

    @classmethod
    def tearDownClass(cls):
        if not cls.dbname.startswith('risk_query_test_'):
            raise RuntimeError('Refusing to remove a non-test database.')
        with psycopg.connect(cls.admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(cls.dbname)))

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.admin = psycopg.connect(self.dsn, autocommit=True)
        self.addCleanup(self.admin.close)
        self.assertEqual(self.admin.info.dbname, self.dbname)
        self.admin.execute('DROP SCHEMA IF EXISTS risk_query CASCADE')
        self.admin.execute('DROP SCHEMA IF EXISTS risk_private CASCADE')
        migrate(self.admin)
        with self.admin.transaction():
            self.admin.execute(MIGRATION.read_text(encoding='utf-8'))
        self.bundle = artifact(self.directory.name)

    def test_inactive_hidden_then_activation_then_switch_on_same_connection(self):
        load_snapshot(self.admin, self.bundle)
        cell = self.bundle.rows[0]['h3_cell']
        coordinates = h3.cell_to_latlng(cell)
        with open_reader(self.reader_dsn) as reader:
            self.assertEqual(assess_location(*coordinates, reader)['status'], 'NO_ACTIVE_SNAPSHOT')
            activate_snapshot(self.admin, self.bundle.snapshot_id)
            result = assess_location(*coordinates, reader)
            self.assertEqual(result['snapshot_id'], self.bundle.snapshot_id)
            second = artifact(self.directory.name, sequence=2)
            load_snapshot(self.admin, second)
            self.assertEqual(assess_location(*coordinates, reader)['snapshot_id'], self.bundle.snapshot_id)
            # Reader sees the old committed snapshot during an uncommitted switch.
            with self.admin.transaction():
                self.admin.execute('SELECT risk_private.activate_snapshot(%s)', (second.snapshot_id,))
                self.assertEqual(assess_location(*coordinates, reader)['snapshot_id'], self.bundle.snapshot_id)
            self.assertEqual(assess_location(*coordinates, reader)['snapshot_id'], second.snapshot_id)

    def test_known_partial_null_reasons_and_unobserved(self):
        load_snapshot(self.admin, self.bundle)
        activate_snapshot(self.admin, self.bundle.snapshot_id)
        with open_reader(self.reader_dsn) as reader:
            for row in self.bundle.rows:
                result = assess_location(*h3.cell_to_latlng(row['h3_cell']), reader)
                self.assertEqual(result['status'], 'ASSESSMENT_PARTIAL')
                self.assertEqual(result['h3_resolution'], 8)
                for scope in ('overall', 'theft', 'robbery'):
                    self.assertEqual(result[scope]['index'], row[f'{scope}_index'])
                    self.assertEqual(result[scope]['reasons'], row['reasons'][scope])
            result = assess_location(0, 0, reader)
            self.assertEqual(result['status'], 'CELL_NOT_OBSERVED')
            self.assertEqual(result['snapshot_id'], self.bundle.snapshot_id)
            self.assertIsNone(result['theft'])

    def test_all_categories_available(self):
        rows = deepcopy(list(self.bundle.rows))
        for row in rows:
            for scope in ('overall', 'theft', 'robbery'):
                row[f'{scope}_index'] = 0.0
                row[f'{scope}_confidence'] = 'MEDIUM'
                row['reasons'][scope] = []
        bundle = replace(self.bundle, rows=tuple(rows), content_sha256=digest(rows))
        load_snapshot(self.admin, bundle)
        activate_snapshot(self.admin, bundle.snapshot_id)
        with open_reader(self.reader_dsn) as reader:
            result = assess_location(*h3.cell_to_latlng(rows[0]['h3_cell']), reader)
        self.assertEqual(result['status'], 'ASSESSMENT_AVAILABLE')
        self.assertEqual(result['robbery']['index'], 0.0)

    def test_boundary_queries_parent_and_never_falls_back_to_direct_cell(self):
        direct, parent = '88a8100c05fffff', '88a8100c29fffff'
        rows = deepcopy(list(self.bundle.rows))
        for row, cell, index in zip(rows[:2], (direct, parent), (99.0, 55.0)):
            row['h3_cell'] = cell
            row['overall_index'] = index
            row['overall_confidence'] = 'MEDIUM'
            row['reasons']['overall'] = []
        rows.sort(key=lambda row: row['h3_cell'])
        bundle = replace(self.bundle, rows=tuple(rows), content_sha256=digest(rows))
        load_snapshot(self.admin, bundle)
        activate_snapshot(self.admin, bundle.snapshot_id)
        with open_reader(self.reader_dsn) as reader:
            result = assess_location(-23.559, -46.615, reader)
            self.assertEqual(result['h3_cell'], parent)
            self.assertEqual(result['overall']['index'], 55.0)
            second = artifact(self.directory.name, sequence=2)
            other_rows = deepcopy(list(second.rows))
            other_rows[0]['h3_cell'] = direct
            other_rows.sort(key=lambda row: row['h3_cell'])
            second = replace(second, rows=tuple(other_rows), content_sha256=digest(other_rows))
            load_snapshot(self.admin, second)
            activate_snapshot(self.admin, second.snapshot_id)
            result = assess_location(-23.559, -46.615, reader)
            self.assertEqual(result['h3_cell'], parent)
            self.assertEqual(result['status'], 'CELL_NOT_OBSERVED')
            self.assertIsNone(result['overall'])

    def test_cell_only_in_inactive_snapshot_never_returned(self):
        load_snapshot(self.admin, self.bundle)
        second = artifact(self.directory.name, sequence=2)
        rows = deepcopy(list(second.rows))
        old_cell = rows[0]['h3_cell']
        rows[0]['h3_cell'] = location_to_serving_cell(-23.3, -46.8)
        rows.sort(key=lambda r: r['h3_cell'])
        second = replace(second, rows=tuple(rows), content_sha256=digest(rows))
        load_snapshot(self.admin, second)
        activate_snapshot(self.admin, second.snapshot_id)
        with open_reader(self.reader_dsn) as reader:
            result = assess_location(*h3.cell_to_latlng(old_cell), reader)
        self.assertEqual(result['status'], 'CELL_NOT_OBSERVED')
        self.assertEqual(result['snapshot_id'], second.snapshot_id)

    def test_only_r8_and_owner_runtime_rejected(self):
        with open_reader(self.reader_dsn) as reader:
            for cell in (h3.latlng_to_cell(-23.55, -46.63, 9), 'bad', "' OR true --"):
                with self.assertRaises(ValueError):
                    reader.lookup(cell)
        with self.assertRaises(ValueError):
            with open_reader(self.dsn):
                pass
        with psycopg.connect(self.reader_dsn) as connection:
            with self.assertRaises(ValueError):
                PostgresAssessmentReader(connection)

    def test_reader_has_no_generic_read_dml_ddl_activation_or_raw_access(self):
        self.admin.execute('CREATE SCHEMA synthetic_raw')
        self.addCleanup(lambda: self.admin.execute('DROP SCHEMA synthetic_raw CASCADE'))
        self.admin.execute('CREATE TABLE synthetic_raw.events (secret text)')
        with psycopg.connect(self.reader_dsn, autocommit=True) as reader:
            self.assertEqual(reader.execute('SHOW default_transaction_read_only').fetchone()[0], 'on')
            # Privileges still protect data if a client disables its read-only default.
            reader.execute('SET default_transaction_read_only = off')
            for table in ('risk_private.risk_snapshots', 'risk_private.risk_cell_assessments',
                          'risk_private.active_risk_cell_assessments', 'synthetic_raw.events'):
                for privilege in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE'):
                    self.assertFalse(self.admin.execute('SELECT has_table_privilege(%s, %s, %s)',
                                                   (READER_ROLE, table, privilege)).fetchone()[0])
            for statement in (
                'SELECT * FROM risk_private.risk_snapshots',
                'SELECT * FROM risk_private.risk_cell_assessments',
                'SELECT * FROM synthetic_raw.events',
                'INSERT INTO risk_private.risk_snapshots DEFAULT VALUES',
                'UPDATE risk_private.risk_snapshots SET is_active = false',
                'DELETE FROM risk_private.risk_cell_assessments',
                'CREATE TABLE risk_query.forbidden (id int)',
                "SELECT risk_private.activate_snapshot(repeat('a',64))"):
                with self.subTest(statement=statement), self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    reader.execute(statement)
            self.assertFalse(reader.execute("SELECT has_schema_privilege(current_user,'risk_private','USAGE')").fetchone()[0])
            self.assertFalse(reader.execute("SELECT has_schema_privilege(current_user,'risk_query','CREATE')").fetchone()[0])
        settings = self.admin.execute("SELECT prosecdef, provolatile, proconfig FROM pg_proc WHERE oid = 'risk_query.lookup_active_cell(text)'::regprocedure").fetchone()
        self.assertTrue(settings[0])
        self.assertEqual(settings[1], 's')
        self.assertIn('search_path=pg_catalog, pg_temp', settings[2])

    def test_untrusted_role_cannot_call_function(self):
        role = 'risk_query_untrusted_' + uuid.uuid4().hex
        try:
            self.admin.execute(sql.SQL('CREATE ROLE {} NOLOGIN').format(sql.Identifier(role)))
            self.assertFalse(self.admin.execute("SELECT has_function_privilege(%s,'risk_query.lookup_active_cell(text)','EXECUTE')", (role,)).fetchone()[0])
            self.admin.execute(sql.SQL('SET ROLE {}').format(sql.Identifier(role)))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                self.admin.execute("SELECT * FROM risk_query.lookup_active_cell('88a8100c01fffff')")
        finally:
            self.admin.execute('RESET ROLE')
            self.admin.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(role)))


if __name__ == '__main__':
    unittest.main()
