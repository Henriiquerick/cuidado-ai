"""Real loopback HTTP requests with artificial serving rows; no SSP fixtures."""

from copy import deepcopy
from contextlib import closing
from http.client import HTTPConnection
import io
import json
import logging
import os
from pathlib import Path
import sys
from threading import Thread
import unittest
from unittest.mock import Mock, patch

import h3
import psycopg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline/src'))
from risk_http.application import Application, DatabaseReader, parse_origins
from risk_http.server import Server, LOGGER
from location_query.service import assess_location
from risk_http.mobile_projection import project_mobile
from location_http_contract_assertions import validate
from test_location_query import stored_row

SCHEMA = json.loads((ROOT / 'contracts/mobile-risk-assessment.v1.schema.json').read_text(encoding='utf-8'))


class RiskHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = Mock()
        cls.app = Application(cls.reader, parse_origins('http://localhost:8081'))
        cls.server = Server(cls.app)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.reader.reset_mock(side_effect=True, return_value=True)
        self.reader.lookup.return_value = stored_row()
        self.logs = io.StringIO()
        self.handler = logging.StreamHandler(self.logs)
        self.previous_level = LOGGER.level
        LOGGER.setLevel(logging.INFO)
        LOGGER.addHandler(self.handler)
        self.addCleanup(LOGGER.removeHandler, self.handler)
        self.addCleanup(LOGGER.setLevel, self.previous_level)

    def request(self, path='/v1/risk/location?lat=-23.55&lon=-46.63', method='GET', headers=None, body=None):
        with closing(HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)) as connection:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            content = response.read()
            return response.status, dict(response.getheaders()), json.loads(content) if content else None

    def assert_contract(self, response):
        validate(response, SCHEMA)

    def test_available_contract_reasons_version_and_zero_preserved(self):
        status, headers, body = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(body, project_mobile(assess_location(-23.55, -46.63, self.reader)))
        self.assertEqual(body['overall']['index'], 0.0)
        self.assertNotIn('reasons', body['robbery'])
        self.assertEqual(body['contract_version'], '1.0.0')
        self.assert_contract(body)
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertNotIn('Server', headers)

    def test_partial_contract(self):
        row = stored_row()
        row.update(theft_index=None, theft_confidence='LOW')
        row['reasons']['theft'] = ['INSUFFICIENT_CATEGORY_SUPPORT']
        self.reader.lookup.return_value = row
        status, _, body = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(body['status'], 'ASSESSMENT_PARTIAL')
        self.assertIsNone(body['theft']['index'])
        self.assert_contract(body)

    def test_unobserved_and_no_active_snapshot_are_different(self):
        for row, expected, http in [(stored_row() | {'h3_cell': None}, 'CELL_NOT_OBSERVED', 200),
                                     (None, 'NO_ACTIVE_SNAPSHOT', 503)]:
            self.reader.lookup.return_value = row
            status, _, body = self.request()
            self.assertEqual((status, body['status']), (http, expected))
            self.assert_contract(body)

    def test_invalid_missing_duplicate_extra_and_nonfinite_parameters(self):
        queries = ['', 'lat=1', 'lon=1', 'lat=&lon=1', 'lat=true&lon=1', 'lat=1&lon=false',
                   'lat=NaN&lon=1', 'lat=1&lon=Infinity', 'lat=-Infinity&lon=1',
                   'lat=91&lon=0', 'lat=-91&lon=0', 'lat=0&lon=181', 'lat=0&lon=-181',
                   'lat=1e999&lon=0', 'lat=bad&lon=0', 'lat=1_0&lon=0',
                   'lat=1&lat=2&lon=3', 'lat=1&lon=2&h3_cell=forbidden', 'h3_cell=88a8100c29fffff']
        for query in queries:
            with self.subTest(query=query):
                status, _, body = self.request('/v1/risk/location?' + query)
                self.assertEqual((status, body['status']), (400, 'INVALID_LOCATION'))
                self.assert_contract(body)
        self.reader.lookup.assert_not_called()

    def test_global_boundaries_use_existing_validation(self):
        self.reader.lookup.return_value = None
        for lat, lon in [(90, 180), (-90, -180), (90, -180), (-90, 180), (0, 0)]:
            status, _, body = self.request(f'/v1/risk/location?lat={lat}&lon={lon}')
            self.assertEqual(status, 503)  # Valid coordinates, no active snapshot.
            self.assert_contract(body)

    def test_canonical_boundary_mapping_is_the_only_lookup(self):
        self.reader.lookup.return_value = None
        conversion = h3.latlng_to_cell
        with patch('h3.latlng_to_cell', wraps=conversion) as called:
            status, _, body = self.request('/v1/risk/location?lat=-23.559&lon=-46.615')
        self.assertEqual(status, 503)
        self.assertNotIn('h3_cell', body)
        self.reader.lookup.assert_called_once_with('88a8100c29fffff')
        self.assertEqual([c.args[2] for c in called.call_args_list], [9])

    def test_health_and_readiness(self):
        self.reader.lookup.side_effect = psycopg.OperationalError('secret DSN and private relation')
        self.assertEqual(self.request('/health')[::2], (200, {'status': 'ALIVE'}))
        self.reader.lookup.assert_not_called()
        self.assertEqual(self.request('/ready')[::2], (503, {'status': 'NOT_READY'}))
        self.reader.lookup.side_effect = None
        self.reader.lookup.return_value = None
        self.assertEqual(self.request('/ready')[::2], (503, {'status': 'NOT_READY'}))
        self.reader.lookup.return_value = stored_row() | {'h3_cell': None}
        self.assertEqual(self.request('/ready')[::2], (200, {'status': 'READY'}))

    def test_failures_sanitized_and_never_missing_data(self):
        for error, expected in [(psycopg.OperationalError('password=secret risk_private lat=-23.55'), 503),
                                (RuntimeError('password=secret risk_private lat=-23.55'), 500)]:
            self.reader.lookup.side_effect = error
            status, _, body = self.request()
            self.assertEqual(status, expected)
            self.assertEqual(set(body), {'error'})
            serialized = json.dumps(body) + self.logs.getvalue()
            for private in ('secret', 'risk_private', '-23.55', 'password'):
                self.assertNotIn(private, serialized)

    def test_logs_have_only_allowed_fields_and_generated_request_id(self):
        status, headers, body = self.request(headers={'X-Request-ID': 'latitude=-23.55'})
        log = json.loads(self.logs.getvalue().splitlines()[-1])
        self.assertEqual(set(log), {'request_id', 'status', 'duration_ms', 'snapshot_id'})
        self.assertEqual(log['request_id'], headers['X-Request-ID'])
        self.assertEqual(log['snapshot_id'], stored_row()['snapshot_id'])
        self.assertNotIn('snapshot_id', body)
        self.assertGreaterEqual(log['duration_ms'], 0)
        for forbidden in ('lat', 'lon', '-23.55', '-46.63', '/v1/risk', 'SELECT', 'password'):
            self.assertNotIn(forbidden, self.logs.getvalue())

    def test_no_write_methods_or_activation_route(self):
        for method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            self.assertEqual(self.request(method=method)[0], 405)
        self.assertEqual(self.request('/activate_snapshot')[0], 404)
        self.assertEqual(self.request(body='{"lat":1,"lon":2}')[0], 400)
        self.reader.lookup.assert_not_called()

    def test_cors_is_explicit(self):
        _, headers, _ = self.request()
        self.assertNotIn('Access-Control-Allow-Origin', headers)
        _, headers, _ = self.request(headers={'Origin': 'http://localhost:8081'})
        self.assertEqual(headers['Access-Control-Allow-Origin'], 'http://localhost:8081')
        self.assertNotIn('Access-Control-Allow-Credentials', headers)
        self.assertEqual(self.request(headers={'Origin': 'https://untrusted.example'})[0], 403)
        result = self.request(method='OPTIONS', headers={'Origin': 'http://localhost:8081',
                              'Access-Control-Request-Method': 'GET'})
        self.assertEqual(result[0], 204)
        self.assertEqual(result[1]['Access-Control-Allow-Methods'], 'GET')
        for origin in ('*', 'https://*.example', 'null', 'http://user:password@localhost', 'http://localhost/path'):
            with self.assertRaises(ValueError):
                parse_origins(origin)

    def test_runtime_never_reads_owner_environment(self):
        with patch.dict(os.environ, {'RISK_DATABASE_URL': 'owner-secret'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'RISK_READER_DATABASE_URL'):
                Application.from_environment()
        reader_dsn = 'dbname=artificial user=cuidado_ai_risk_reader'
        with patch.dict(os.environ, {'RISK_READER_DATABASE_URL': reader_dsn,
                                     'RISK_DATABASE_URL': 'owner-secret'}, clear=True), \
             patch('risk_http.application.open_reader') as opened:
            opened.return_value.__enter__.return_value.lookup.return_value = None
            app = Application.from_environment()
            app.dispatch('GET', '/v1/risk/location?lat=0&lon=0', {})
            opened.assert_called_once_with(reader_dsn)

    def test_contract_checker_rejects_leaks_and_invalid_pairs(self):
        _, _, body = self.request()
        bad = deepcopy(body)
        bad['latitude'] = 1
        with self.assertRaises(AssertionError):
            self.assert_contract(bad)
        bad = deepcopy(body)
        bad['overall']['confidence'] = 'LOW'
        with self.assertRaises(AssertionError):
            self.assert_contract(bad)

    @unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires local owner DSN to verify rejection.')
    def test_actual_owner_credential_is_rejected_by_runtime(self):
        with patch('risk_http.application.open_reader') as opened:
            with self.assertRaises(ValueError):
                DatabaseReader(os.environ['RISK_TEST_ADMIN_DSN'])
            opened.assert_not_called()


if __name__ == '__main__':
    unittest.main()
