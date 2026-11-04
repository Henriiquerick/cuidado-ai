"""Deployment artifact checks without cloud credentials or network access."""
import base64
import io
from pathlib import Path
import sys
import tarfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
import build_runtime
from provision_runtime_credentials import existing_secret
from verify_private_deploy import log_entries, verify_audit_execution
import copy


class AlphaDeployTests(unittest.TestCase):
    def test_audit_requires_exact_execution_and_immutable_result_even_without_stdout(self):
        expected = {'steps': [{'name': 'docker', 'args': ['synthetic', str(i)]} for i in range(3)],
                    'images': ['registry/synthetic:source-fixed']}
        build = {'status': 'SUCCESS', 'steps': [step | {'status': 'SUCCESS', 'exitCode': 0} for step in expected['steps']],
                 'results': {'images': [{'name': expected['images'][0], 'digest': 'sha256:' + 'a' * 64}]}}
        self.assertTrue(verify_audit_execution(build, expected))
        escaped = copy.deepcopy(expected)
        escaped['steps'][0]['args'] = ['printf %s "$$@"']
        expanded = copy.deepcopy(build)
        expanded['steps'][0]['args'] = ['printf %s "$@"']
        self.assertTrue(verify_audit_execution(expanded, escaped))
        for key, value in [('args', ['different']), ('status', 'FAILURE'), ('exitCode', 1)]:
            changed = copy.deepcopy(build)
            changed['steps'][2][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_audit_execution(changed, expected)
        changed = copy.deepcopy(build)
        changed['results']['images'][0]['digest'] = 'latest'
        with self.assertRaises(ValueError):
            verify_audit_execution(changed, expected)

    def test_empty_log_page_with_token_is_not_treated_as_absence(self):
        class FakeCloud:
            calls = 0
            def request(self, method, url, body):
                self.calls += 1
                if self.calls == 1:
                    return {'nextPageToken': 'next'}
                if body.get('pageToken') != 'next':
                    raise AssertionError('Pagination token missing')
                return {'entries': [{'textPayload': 'artificial audit result'}]}
        cloud = FakeCloud()
        self.assertEqual(log_entries(cloud, 'synthetic filter'), [{'textPayload': 'artificial audit result'}])
        self.assertEqual(cloud.calls, 2)

    def test_context_allowlist_matches_archive_and_audited_runtime(self):
        artifacts = {}
        with patch.object(build_runtime, 'record', side_effect=lambda name, value: artifacts.update({name: value})):
            evidence = build_runtime.prepare()
        files = evidence['source_files']
        for name in files:
            self.assertFalse(any(part in name for part in ('/data/', '.env', 'mobile/', 'persistence/', 'reports/', 'scripts/')))
        config = artifacts['cloud-build.json']
        self.assertNotIn('source', config)
        self.assertNotIn('logsBucket', config)
        encoded = ''.join(config['steps'][0]['args'][3:])
        self.assertTrue(all(len(arg) <= 10000 for step in config['steps'] for arg in step['args']))
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(encoded)), mode='r:gz') as archive:
            self.assertEqual(set(archive.getnames()), set(files))
        self.assertIn('actual==expected', config['steps'][2]['args'][-1])
        self.assertIn('os.getuid()==10001', config['steps'][2]['args'][-1])
        self.assertNotIn(':latest', evidence['image_tag'])
        self.assertEqual(config['timeout'], '600s')

    def test_ambiguous_secret_versions_fail_without_reading_values(self):
        class FakeCloud:
            calls = 0
            def request(self, *args):
                self.calls += 1
                return {'versions': [{'state': 'ENABLED', 'name': 'versions/1'}, {'state': 'ENABLED', 'name': 'versions/2'}]}
        cloud = FakeCloud()
        with self.assertRaisesRegex(ValueError, 'AMBIGUOUS_SECRET_VERSION'):
            existing_secret(cloud, 'cuidado-ai-alpha-reader-dsn')
        self.assertEqual(cloud.calls, 1)
