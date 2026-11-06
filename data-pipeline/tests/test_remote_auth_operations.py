"""Pure safety checks for the one-migration runner; no remote access."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/alpha'))
from apply_remote_accounts import migration_body, MIGRATION
from preflight_remote_auth import EXPECTED_FKS, reviewed_foreign_keys
from invite_internal_alpha import normalize_email, hidden_email
from probe_remote_auth import validate_public_config, PROJECT_URL, NoRedirect
from configure_public_auth import render_environment


class RemoteAuthOperationTests(unittest.TestCase):
    def test_public_setup_preserves_maps_and_api_and_replaces_only_target_values(self):
        key='sb_publishable_'+'x'*20
        unchanged=b'# EXPO_PUBLIC_SUPABASE_URL=comment\r\nGOOGLE_MAPS_ANDROID_API_KEY=synthetic-map\r\nEXPO_PUBLIC_RISK_API_URL=https://example.test\r\n'
        original=unchanged+b'EXPO_PUBLIC_SUPABASE_URL=old\r\nexport EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY=old\r\nEXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY=duplicate\r\n'
        result=render_environment(original,key)
        self.assertTrue(result.startswith(unchanged))
        self.assertNotIn(b'=old',result)
        self.assertNotIn(b'=duplicate',result)
        self.assertEqual(result.count(b'EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY='),1)
        self.assertEqual(render_environment(result,key),result)
        self.assertIn(PROJECT_URL.encode(),result)

    def test_public_setup_handles_missing_final_newline_and_rejects_privileged_key(self):
        result=render_environment(b'EXPO_PUBLIC_RISK_API_URL=https://example.test','sb_publishable_'+'x'*20)
        self.assertIn(b'https://example.test\nEXPO_PUBLIC_SUPABASE_URL=',result)
        with self.assertRaises(ValueError):
            render_environment(b'UNCHANGED=value','sb_secret_'+'x'*20)

    def test_probe_reports_missing_public_configuration_without_values(self):
        for url,key in (('',''),(None,'sb_publishable_'+'x'*20),(PROJECT_URL,'')):
            with self.subTest(url_missing=not url,key_missing=not key):
                with self.assertRaisesRegex(ValueError,'^PUBLIC_CLIENT_CONFIG_MISSING$'):
                    validate_public_config(url,key)

    def test_probe_rejects_privileged_keys_and_wrong_project(self):
        public_key = 'sb_publishable_' + 'x'*20
        self.assertEqual(validate_public_config(PROJECT_URL,public_key),(PROJECT_URL,public_key))
        for key in (None,'eyJhbGciOi','sb_secret_'+'x'*20,'service_role',''):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_public_config(PROJECT_URL,key)
        for url in (None,PROJECT_URL+'/',PROJECT_URL+'/auth',PROJECT_URL.replace('https:','http:'),'https://other.supabase.co'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_public_config(url,public_key)

    def test_probe_does_not_forward_key_on_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'redirect',{},'https://other.example'))

    def test_invitation_email_normalization(self):
        self.assertEqual(normalize_email(' A.B+alpha@EXAMPLE.TEST '),'a.b+alpha@example.test')
        for value in (None, '', 'a@example', 'a@b.test\n', 'a b@example.test', 'a'*255+'@b.test'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_email(value)

    def test_no_noninteractive_email_prompt_fallback(self):
        with patch('invite_internal_alpha.sys.stdin.isatty',return_value=False), patch('invite_internal_alpha.getpass.getpass') as prompt:
            with self.assertRaisesRegex(ValueError,'INTERACTIVE_TERMINAL_REQUIRED'):
                hidden_email()
            prompt.assert_not_called()

    def test_only_outer_wrapper_removed(self):
        body = migration_body((ROOT/'supabase/migrations'/MIGRATION).read_bytes())
        self.assertNotIn('COMMIT;', body)
        self.assertNotIn('BEGIN;', body)
        self.assertIn('BEGIN\n', body)
        self.assertIn('END;\n$$;', body)
        self.assertIn('CREATE TRIGGER alpha_bind_created_account', body)

    def test_unreviewed_wrapper_rejected(self):
        for value in (b'SELECT 1;\nBEGIN;\nSELECT 2;\nCOMMIT;\n',
                      b'BEGIN;\nCOMMIT;\nSELECT 1;', b'BEGIN;\nSELECT 1;',
                      b'BEGIN;\nBEGIN;\nCOMMIT;'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                migration_body(value)

    def test_dependency_changes_fail_closed(self):
        rows = [{'child':child,'parent':parent,'definition':definition}
                for child,(parent,definition) in EXPECTED_FKS.items()]
        self.assertTrue(reviewed_foreign_keys(rows))
        self.assertFalse(reviewed_foreign_keys(rows[:-1]))
        self.assertFalse(reviewed_foreign_keys(rows + [rows[0]]))
        changed = [dict(row) for row in rows]
        changed[0]['definition'] += ' DEFERRABLE'
        self.assertFalse(reviewed_foreign_keys(changed))
        changed[0] = dict(rows[0],child='public.unreviewed')
        self.assertFalse(reviewed_foreign_keys(changed))


if __name__ == '__main__': unittest.main()
