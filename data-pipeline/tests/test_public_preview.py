"""The public-opening policy grants only anonymous service invocation."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/alpha'))
from validate_public_preview import bindings, public_bindings, unchanged


class PublicPreviewTests(unittest.TestCase):
    def test_invoker_grant_preserves_existing_conditional_and_other_roles(self):
        original = {'bindings': [
            {'role': 'roles/run.viewer', 'members': ['user:synthetic@example.invalid']},
            {'role': 'roles/run.invoker', 'members': ['serviceAccount:synthetic@example.invalid'],
             'condition': {'expression': 'false', 'title': 'artificial'}},
        ]}
        actual = public_bindings(original)
        expected = {'bindings': original['bindings'] + [{'role': 'roles/run.invoker', 'members': ['allUsers']}]}
        self.assertEqual(actual, bindings(expected))
        self.assertEqual(len(original['bindings']), 2)

    def test_existing_unconditional_invoker_binding_is_extended_idempotently(self):
        original = {'bindings': [{'role': 'roles/run.invoker', 'members': ['user:synthetic@example.invalid']}]}
        actual = public_bindings(original)
        self.assertEqual(actual[0]['members'], ['allUsers', 'user:synthetic@example.invalid'])
        self.assertEqual(public_bindings({'bindings': actual}), actual)

    def test_cloud_changes_fail_closed(self):
        state = {key: 'synthetic' for key in ('url', 'revision', 'spec_sha256', 'annotations_sha256',
                                            'logging_policy_sha256', 'project_policy_sha256')}
        unchanged(state, dict(state))
        for key in state:
            with self.subTest(key=key), self.assertRaises(ValueError):
                unchanged(state, state | {key: 'changed'})
