"""Offline checks for the release's bounded operations; never invokes cloud tools."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
import publish_feedback_compatibility as rollout
import preview_sprint27 as preview
import preview_sprint28 as visual_preview
from alpha_api.app import validate_feedback


class FeedbackRolloutTests(unittest.TestCase):
    def test_visual_preview_blocks_unapproved_and_repeat_builds(self):
        with TemporaryDirectory() as temp, patch.object(visual_preview, 'RELEASE', Path(temp)):
            with patch.object(visual_preview, 'load', return_value={}), patch.object(visual_preview, 'eas') as eas:
                with self.assertRaisesRegex(ValueError, 'SPRINT28_BUILD_APPROVAL_REQUIRED'):
                    visual_preview.submit()
                eas.assert_not_called()
            (Path(temp) / 'preview-build-attempt.json').write_text('{}')
            with patch.object(visual_preview, 'load', return_value={'scope': 'SPRINT28_MOBILE_ONLY', 'authorized_builds': 1}), patch.object(visual_preview, 'eas') as eas:
                with self.assertRaisesRegex(ValueError, 'PREVIEW_ALREADY_ATTEMPTED'):
                    visual_preview.submit()
                eas.assert_not_called()

    def test_preview_requires_human_legacy_success_and_blocks_repeat_submission(self):
        with TemporaryDirectory() as temp, patch.object(preview, 'RELEASE', Path(temp)):
            with patch.object(preview, 'load', return_value={'result': 'PENDING'}), patch.object(preview, 'eas') as eas:
                with self.assertRaisesRegex(ValueError, 'LEGACY_PHYSICAL_VALIDATION_REQUIRED'):
                    preview.submit()
                eas.assert_not_called()
            (Path(temp) / 'preview-build-attempt.json').write_text('{}')
            with patch.object(preview, 'load', return_value={'result': 'DEVICE_ASSESSMENT_FEEDBACK_PASSED'}), patch.object(preview, 'eas') as eas:
                with self.assertRaisesRegex(ValueError, 'PREVIEW_ALREADY_ATTEMPTED'):
                    preview.submit()
                eas.assert_not_called()

    def test_remote_fixture_matrix_matches_current_contract(self):
        cases = rollout.cases('0.0.0-20261103')
        self.assertEqual(len(cases), 32)
        self.assertEqual(len({name for name, _, _, _ in cases}), 32)
        self.assertEqual(sum(valid and taxonomy == 1 for _, _, valid, taxonomy in cases), 14)
        self.assertEqual(sum(valid and taxonomy == 2 for _, _, valid, taxonomy in cases), 14)
        for name, payload, valid, taxonomy in cases:
            with self.subTest(name=name):
                if valid:
                    result = validate_feedback(payload)
                    self.assertEqual(result['taxonomy_version'], taxonomy)
                    self.assertEqual(result['reason_code'], payload['reason_code'])
                else:
                    with self.assertRaises(ValueError):
                        validate_feedback(payload)

    def test_build_attempt_guard_blocks_any_second_submission_before_cloud_access(self):
        for filename in ['build-attempt.json', 'build-submission.json']:
            with self.subTest(filename=filename), TemporaryDirectory() as temp:
                release = Path(temp)
                (release / 'database-validation.json').write_text('{}')
                (release / filename).write_text(json.dumps({'test': True}))
                with patch.object(rollout, 'RELEASE', release), patch.object(rollout, 'cloud_state') as cloud:
                    with self.assertRaisesRegex(ValueError, 'BUILD_ALREADY_ATTEMPTED'):
                        rollout.build_submit()
                    cloud.assert_not_called()
