import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
from render_cloud_run import manifest


class CloudPlanTests(unittest.TestCase):
    image = 'us-east4-docker.pkg.dev/cuidado-ai/alpha/risk-api@sha256:' + 'a' * 64

    def test_rejects_mutable_or_wrong_destination_image_and_secret_versions(self):
        for image in (self.image.split('@')[0] + ':latest', self.image.replace('cuidado-ai/', 'other/')):
            with self.assertRaises(ValueError):
                manifest(image, '1', '1', '1')
        for version in ('latest', '0', '-1', '1/password'):
            with self.assertRaises(ValueError):
                manifest(self.image, version, '1', '1')

    def test_no_inline_credentials_owner_or_public_iam_and_bounded_scaling(self):
        value = manifest(self.image, '1', '2', '3')
        container = value['spec']['template']['spec']['containers'][0]
        self.assertTrue(all('value' not in env for env in container['env']))
        self.assertEqual({env['name'] for env in container['env']}, {'RISK_READER_DATABASE_URL', 'FEEDBACK_DATABASE_URL'})
        serialized = json.dumps(value)
        for forbidden in ('RISK_ALPHA_ADMIN_DSN', 'RISK_DATABASE_URL', 'allUsers', 'postgresql://'):
            self.assertNotIn(forbidden, serialized)
        self.assertEqual(value['metadata']['annotations']['run.googleapis.com/invoker-iam-disabled'], 'false')
        self.assertEqual(value['metadata']['annotations']['run.googleapis.com/maxScale'], '1')
        self.assertEqual(container['startupProbe']['httpGet']['path'], '/health')
