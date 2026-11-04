import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from fastapi.testclient import TestClient
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from alpha_api.app import create_app
from test_location_query import stored_row


class AlphaTests(TestCase):
    def setUp(self):
        self.reader = Mock()
        self.reader.lookup.side_effect = lambda cell: stored_row() | {'h3_cell': cell}
        self.writer = Mock()
        self.client = TestClient(create_app(self.reader, self.writer))

    def test_location_and_privacy(self):
        with self.assertLogs('alpha', level='INFO') as logs:
            response = self.client.post('/v1/risk/location', json={'latitude': -23.559, 'longitude': -46.615})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('h3_cell', response.json())
        self.assertNotIn('-23.559', str(logs.output))
        self.assertNotIn('-46.615', str(logs.output))
        self.assertEqual(self.client.get('/v1/risk/location').status_code, 405)
        self.assertEqual(self.client.post('/v1/risk/location?lat=secret', json={}).status_code, 400)

    def test_invalid_and_unavailable(self):
        for value in [True, 91, 'NaN', None, [], {}]:
            self.assertEqual(self.client.post('/v1/risk/location', json={'latitude': value, 'longitude': 0}).status_code, 400)
        for lat, lon in [(90, 180), (-90, -180)]:
            self.assertEqual(self.client.post('/v1/risk/location', json={'latitude': lat, 'longitude': lon}).status_code, 200)
        self.reader.lookup.return_value = None
        self.reader.lookup.side_effect = None
        self.assertEqual(self.client.get('/ready').status_code, 503)
        self.reader.lookup.side_effect = RuntimeError('private DSN')
        self.assertEqual(self.client.get('/ready').status_code, 503)
        self.assertEqual(self.client.get('/health').status_code, 200)

    def test_feedback(self):
        value = {'helpful': True, 'reason_code': None, 'platform': 'android', 'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}
        for helpful in [True, False]:
            value['helpful'] = helpful
            self.assertEqual(self.client.post('/v1/feedback', json=value).status_code, 201)
        for extra in [{'latitude': 0}, {'comment': 'x' * 501}, {'reason_code': []}, {'helpful': 1}]:
            self.assertEqual(self.client.post('/v1/feedback', json=value | extra).status_code, 400)
        self.assertEqual(self.client.post('/v1/feedback', content='x' * 2049).status_code, 413)
        self.writer.submit.side_effect = RuntimeError('secret')
        self.assertEqual(self.client.post('/v1/feedback', json=value).status_code, 503)

    def test_optional_comment_normalization_rejection_and_log_privacy(self):
        value = {'helpful': True, 'reason_code': 'GUIDANCE_USEFUL', 'platform': 'android',
                 'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_AVAILABLE'}
        for comment, expected in [(None, None), ('  \n ', None), ('  Mais detalhes no mapa.  ', 'Mais detalhes no mapa.'), ('á' * 500, 'á' * 500)]:
            with self.assertLogs('alpha', level='INFO') as logs:
                response = self.client.post('/v1/feedback', json=value | {'comment': comment})
            self.assertEqual(response.status_code, 201)
            self.assertEqual(self.writer.submit.call_args.args[0]['comment'], expected)
            if expected:
                self.assertNotIn(expected, str(logs.output))
        for comment in ['x' * 501, '<b>texto</b>', '&lt;script&gt;', 'pessoa@example.invalid',
                        '+55 (11) 99999-9999', '-23.559, -46.615', '88a8100c01fffff',
                        '12345678-1234-1234-1234-123456789abc', 'Nome: Pessoa Teste',
                        'João da Silva', 'texto\u200boculto', True, 123, [], {}]:
            with self.subTest(comment_type=type(comment).__name__):
                before = self.writer.submit.call_count
                with self.assertLogs('alpha', level='INFO') as logs:
                    response = self.client.post('/v1/feedback', json=value | {'comment': comment})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.writer.submit.call_count, before)
                self.assertEqual(set(response.json()['error']), {'code'})
                self.assertNotIn('comment', str(logs.output))
