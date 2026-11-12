"""Artificial signup guards. Never contacts Supabase or sends mail."""
import base64
import hashlib
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs,urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/alpha'))
import signup_internal_email as signup


class InternalEmailSignupTests(unittest.TestCase):
    def retry_fixture(self,root,*,hours=2,users=0):
        now=datetime.now(timezone.utc)
        (root/'eligible-signup-attempt.json').write_text(json.dumps({'attempted_at':(now-timedelta(hours=hours)).isoformat()}))
        (root/'signup-result.json').write_text(json.dumps({'status':'SIGNUP_NOT_CONFIRMED','http_status':500}))
        check={key:True for key in ('database_preconditions_for_one_new_attempt','original_attempt_guard_preserved',
               'snapshot_preserved','original_feedback_preserved','storage_empty','enabled','other_slots_empty')}
        check.update({key:0 for key in ('auth_users','identities','sessions','profiles','notification_preferences')})
        check.update(verified_at=now.isoformat(),enrollments=1,slot=1,enrollment_bound=False,auth_users=users)
        (root/'after-smtp-correction-reconciliation.json').write_text(json.dumps(check))

    def test_second_attempt_preserves_first_evidence_and_blocks_third(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request',return_value=(500,{'error_code':'unexpected_failure'})) as request:
            root=Path(folder)
            self.retry_fixture(root)
            original={name:(root/name).read_bytes() for name in ('eligible-signup-attempt.json','signup-result.json')}
            with self.assertRaisesRegex(ValueError,'SIGNUP_NOT_ACCEPTED'):
                signup.single_request('url','key','mail','password','challenge',retry_after_smtp_correction=True)
            for name,value in original.items(): self.assertEqual((root/name).read_bytes(),value)
            self.assertTrue((root/'signup-result-after-smtp-correction.json').exists())
            with self.assertRaises(FileExistsError):
                signup.single_request('url','key','mail','password','challenge',retry_after_smtp_correction=True)
            self.assertEqual(request.call_count,1)

    def test_retry_requires_rate_window_and_empty_remote_reconciliation(self):
        for hours,users,expected in ((0.1,0,'EMAIL_RATE_WINDOW_NOT_ELAPSED'),(2,1,'POST_CORRECTION_COUNTS_DIVERGED')):
            with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request') as request:
                self.retry_fixture(Path(folder),hours=hours,users=users)
                with self.assertRaisesRegex(ValueError,expected):
                    signup.single_request('url','key','mail','password','challenge',retry_after_smtp_correction=True)
                request.assert_not_called()

    def test_second_attempt_timeout_remains_blocked(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request',side_effect=TimeoutError) as request:
            self.retry_fixture(Path(folder))
            with self.assertRaises(TimeoutError):
                signup.single_request('url','key','mail','password','challenge',retry_after_smtp_correction=True)
            with self.assertRaises(FileExistsError):
                signup.single_request('url','key','mail','password','challenge',retry_after_smtp_correction=True)
            self.assertEqual(request.call_count,1)

    def test_default_path_stays_blocked_after_first_attempt(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request') as request:
            self.retry_fixture(Path(folder))
            with self.assertRaisesRegex(ValueError,'SIGNUP_ALREADY_ATTEMPTED_NO_RETRY'): signup.run()
            request.assert_not_called()

    def test_pkce_is_s256_with_fresh_high_entropy_verifier(self):
        first,challenge=signup.pkce_pair()
        self.assertTrue(43<=len(first)<=128)
        self.assertEqual(challenge,base64.urlsafe_b64encode(hashlib.sha256(first.encode()).digest()).decode().rstrip('='))
        self.assertNotEqual(first,signup.pkce_pair()[0])

    def test_noninteractive_password_input_is_rejected(self):
        with patch.object(signup.sys.stdin,'isatty',return_value=False),patch.object(signup.getpass,'getpass') as prompt:
            with self.assertRaisesRegex(ValueError,'INTERACTIVE_TERMINAL_REQUIRED'): signup.hidden_password()
            prompt.assert_not_called()

    def test_wrong_invite_stops_before_send(self):
        conn=MagicMock()
        conn.execute.return_value.fetchone.return_value=(0,1,0,0)
        conn.execute.return_value.fetchall.return_value=[(1,True,True,False)]
        with self.assertRaisesRegex(ValueError,'AUTHORIZED_ENROLLMENT_MISMATCH'):
            signup.before_signup(conn,'fixture@example.invalid')

    def test_existing_user_stops(self):
        conn=MagicMock()
        conn.execute.return_value.fetchone.return_value=(1,1,0,0)
        with self.assertRaisesRegex(ValueError,'PRE_SIGNUP_COUNTS_DIVERGED'):
            signup.before_signup(conn,'fixture@example.invalid')

    def test_one_request_uses_exact_redirect_and_writes_no_secrets(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request',return_value=(200,{'id':'artificial'})) as request:
            signup.single_request('https://project.example.test','synthetic-key','fixture@example.invalid','synthetic-password','synthetic-challenge')
            args=request.call_args.args
            self.assertEqual(parse_qs(urlsplit(args[2]).query),{'redirect_to':['cuidadoai://auth/callback']})
            self.assertEqual(args[3]['code_challenge_method'],'s256')
            with self.assertRaises(FileExistsError):
                signup.single_request('https://project.example.test','key','mail','pass','challenge')
            self.assertEqual(request.call_count,1)
            evidence=(Path(folder)/'eligible-signup-attempt.json').read_text()
            for forbidden in ('fixture@example.invalid','synthetic-password','synthetic-key','synthetic-challenge'):
                self.assertNotIn(forbidden,evidence)

    def test_timeout_leaves_attempt_guard_and_does_not_retry(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request',side_effect=TimeoutError) as request:
            with self.assertRaises(TimeoutError): signup.single_request('url','key','mail','password','challenge')
            self.assertTrue((Path(folder)/'eligible-signup-attempt.json').exists())
            self.assertEqual(request.call_count,1)

    def test_http_failure_never_saves_raw_body(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(signup,'OUTPUT',Path(folder)),patch.object(signup,'request',return_value=(429,{'message':'sensitive-provider-detail'})):
            with self.assertRaisesRegex(ValueError,'SIGNUP_NOT_ACCEPTED'):
                signup.single_request('url','key','mail','password','challenge')
            saved=(Path(folder)/'signup-result.json').read_text()
            self.assertNotIn('sensitive-provider-detail',saved)
            self.assertEqual(json.loads(saved)['http_status'],429)

    def test_pending_confirmation_and_exact_binding_required(self):
        conn=MagicMock()
        conn.execute.return_value.fetchone.side_effect=[(1,1,0,0),(1,True,True,True,True)]
        with patch.object(signup,'preserved'):
            result=signup.after_signup(conn,{'id':'synthetic-user-id'})
        self.assertEqual(result['confirmation'],'PENDING')
        self.assertEqual(result['email_received'],'PENDING_HUMAN_CHECK')
        self.assertNotIn('synthetic-user-id',json.dumps(result))

    def test_unexpected_session_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'UNEXPECTED_AUTH_SESSION'):
            signup.after_signup(MagicMock(),{'user':{'id':'synthetic'},'access_token':'synthetic'})

    def test_sanitized_failure_keeps_only_known_codes_and_static_categories(self):
        result=signup.sanitized_failure(500,{'error_code':'unexpected_failure',
            'msg':'Error sending confirmation email: secret fixture@example.invalid token=fixture'})
        self.assertEqual(result['auth_error_code'],'unexpected_failure')
        self.assertEqual(result['provider_error_category'],'CONFIRMATION_EMAIL_DISPATCH_ERROR')
        for value in ('secret','fixture@example.invalid','token=fixture'):
            self.assertNotIn(value,json.dumps(result))
        database=signup.sanitized_failure(500,{'message':'Database error saving new user: sensitive-detail'})
        self.assertEqual(database['provider_error_category'],'DATABASE_USER_CREATION_ERROR')

    def test_untrusted_codes_and_non_string_messages_never_escape(self):
        for body in ({'error_code':'sensitive-detail','code':500,'message':'sensitive-detail'},
                     {'error_code':{},'code':[],'message':{'email':'fixture@example.invalid'}},None):
            result=signup.sanitized_failure(500,body)
            self.assertIsNone(result['auth_error_code'])
            self.assertEqual(result['provider_error_category'],'UNCLASSIFIED_PROVIDER_ERROR')
            self.assertNotIn('fixture@example.invalid',json.dumps(result))
