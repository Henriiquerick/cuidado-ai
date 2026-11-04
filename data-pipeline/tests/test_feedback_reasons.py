"""Taxonomy parity and transport validation, exclusively artificial payloads."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient
from alpha_api.app import create_app, validate_feedback
from alpha_api.feedback import POSITIVE_REASONS, NEGATIVE_REASONS, LEGACY_REASONS, valid_reason


class FeedbackReasonTests(unittest.TestCase):
    def test_schema_backend_and_http_agree_on_every_reason_pair(self):
        root = Path(__file__).resolve().parents[2]
        schema = json.loads((root / 'contracts/feedback.v1.schema.json').read_text(encoding='utf-8'))
        conditional = schema['allOf'][0]
        self.assertEqual(conditional['if'], {'properties': {'helpful': {'const': True}}})
        self.assertEqual(set(schema['properties']['reason_code']['enum']), POSITIVE_REASONS | NEGATIVE_REASONS | LEGACY_REASONS | {None})
        self.assertEqual(set(conditional['then']['properties']['reason_code']['enum']), POSITIVE_REASONS | LEGACY_REASONS | {None})
        self.assertEqual(set(conditional['else']['properties']['reason_code']['enum']), NEGATIVE_REASONS | LEGACY_REASONS | {None})
        self.assertNotIn('taxonomy_version', schema['required'])
        self.assertEqual(schema['properties']['taxonomy_version']['enum'], [1, 2])
        self.assertEqual(set(schema['allOf'][1]['then']['properties']['reason_code']['enum']), LEGACY_REASONS | {None})
        strict = schema['allOf'][2]['then']['allOf'][0]
        self.assertEqual(set(strict['then']['properties']['reason_code']['enum']), POSITIVE_REASONS | {None})
        self.assertEqual(set(strict['else']['properties']['reason_code']['enum']), NEGATIVE_REASONS | {None})
        writer = Mock()
        client = TestClient(create_app(Mock(), writer))
        for helpful in [True, False]:
            allowed = (POSITIVE_REASONS if helpful else NEGATIVE_REASONS) | LEGACY_REASONS
            for reason in POSITIVE_REASONS | NEGATIVE_REASONS | LEGACY_REASONS | {None, 'UNKNOWN'}:
                payload = {'helpful': helpful, 'reason_code': reason, 'platform': 'android',
                           'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}
                expected = reason is None or reason in allowed
                with self.subTest(helpful=helpful, reason=reason):
                    self.assertEqual(valid_reason(helpful, reason), expected)
                    before = writer.submit.call_count
                    response = client.post('/v1/feedback', json=payload)
                    self.assertEqual(response.status_code, 201 if expected else 400)
                    self.assertEqual(writer.submit.call_count - before, int(expected))
                    if expected:
                        self.assertIsNone(writer.submit.call_args.args[0]['comment'])

    def test_explicit_taxonomy_and_inference_never_convert_reason(self):
        base = {'helpful': True, 'reason_code': None, 'platform': 'android',
                'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_PARTIAL'}
        for helpful in [True, False]:
            for version in [None, 1, 2]:
                allowed = (POSITIVE_REASONS if helpful else NEGATIVE_REASONS)
                allowed = LEGACY_REASONS if version == 1 else allowed if version == 2 else allowed | LEGACY_REASONS
                for reason in POSITIVE_REASONS | NEGATIVE_REASONS | LEGACY_REASONS | {None, 'UNKNOWN'}:
                    payload = base | {'helpful': helpful, 'reason_code': reason}
                    if version is not None:
                        payload['taxonomy_version'] = version
                    with self.subTest(helpful=helpful, version=version, reason=reason):
                        if reason is None or reason in allowed:
                            result = validate_feedback(payload)
                            self.assertEqual(result['reason_code'], reason)
                            inferred = 1 if reason is None or reason in LEGACY_REASONS else 2
                            self.assertEqual(result['taxonomy_version'], version or inferred)
                        else:
                            with self.assertRaises(ValueError):
                                validate_feedback(payload)
        for version in [None, True, False, 0, 3, '2', 2.0, [], {}]:
            with self.subTest(version=version), self.assertRaises(ValueError):
                validate_feedback(base | {'taxonomy_version': version})

    def test_types_and_optional_comment_are_independent(self):
        payload = {'helpful': True, 'reason_code': 'HELPED_DECISION', 'platform': 'ios',
                   'app_version': '1.0.0', 'assessment_status': 'ASSESSMENT_AVAILABLE'}
        for helpful, reason in [(1, None), ('true', 'OTHER'), (None, None), (True, []), (False, {}), (True, 1)]:
            self.assertFalse(valid_reason(helpful, reason))
        for comment in [None, '', '  ']:
            self.assertIsNone(validate_feedback(payload | {'comment': comment})['comment'])
        self.assertEqual(validate_feedback(payload | {'comment': '  dicas claras  '})['comment'], 'dicas claras')
