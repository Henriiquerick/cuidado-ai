"""Fixed third-attempt controls, tested without a database, mail or network."""
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/alpha'))
import retry_reviewed_email_signup as retry
import reconcile_email_attempts as reconcile


def clean_state():
    return dict(auth_users=0,enrollments=1,profiles=0,notification_preferences=0,
        identities=0,sessions=0,refresh_tokens=0,
        enrollment_state=[dict(slot=1,enabled=True,bound=False,linked_user_exists=False,matching_email_users=0,binding_matches_email=False)],
        related=dict(users=0,confirmed_users=0,confirmation_sent_users=0,identities=0,sessions=0,refresh_tokens=0,profiles=0,notification_preferences=0))


class ReviewedEmailRetryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.patches=[patch.object(retry,'OUTPUT',self.root),patch.object(reconcile,'OUTPUT',self.root)]
        for p in self.patches:p.start();self.addCleanup(p.stop)
        now=datetime.now(timezone.utc)
        for name in reconcile.LEDGER_FILES:self.write(name,{})
        self.write('eligible-signup-attempt-after-smtp-correction.json',{'attempted_at':(now-timedelta(hours=2)).isoformat()})
        self.write('signup-result-after-smtp-correction.json',{'status':'SIGNUP_NOT_CONFIRMED','http_status':500,'provider_error_category':'CONFIRMATION_EMAIL_DISPATCH_ERROR'})
        self.review={**clean_state(),'verified_at':now.isoformat(),'clean_for_signup':True,
            'snapshot_preserved':True,'feedback_preserved':True,'storage_empty':True,'ledger_sha256':reconcile.ledger_hashes()}
        self.write('reviewed-retry-reconciliation.json',self.review)

    def write(self,name,value): (self.root/name).write_text(json.dumps(value),encoding='utf-8')

    def test_confirmation_is_explicit_and_interactive(self):
        with patch.object(retry.sys.stdin,'isatty',return_value=False),patch('builtins.input') as prompt:
            with self.assertRaisesRegex(ValueError,'INTERACTIVE_TERMINAL_REQUIRED'): retry.confirm_operator()
            prompt.assert_not_called()
        with patch.object(retry.sys.stdin,'isatty',return_value=True),patch('builtins.input',return_value='sim'):
            with self.assertRaisesRegex(ValueError,'EXPLICIT_CONFIRMATION_REQUIRED'): retry.confirm_operator()
        with patch.object(retry.sys.stdin,'isatty',return_value=True),patch('builtins.input',return_value=retry.CONFIRMATION):retry.confirm_operator()

    def test_guard_preserves_all_previous_files_and_blocks_fourth(self):
        original={name:(self.root/name).read_bytes() for name in reconcile.LEDGER_FILES}
        ledger=retry.eligibility()
        with patch.object(retry,'request',return_value=(500,{'msg':'Error sending confirmation email secret@example.invalid'})) as request:
            with self.assertRaisesRegex(ValueError,'SIGNUP_NOT_ACCEPTED'):retry.dispatch('url','key','email','password','challenge',ledger)
            with self.assertRaisesRegex(ValueError,'ATTEMPT_3_ALREADY_CONSUMED'):retry.dispatch('url','key','email','password','challenge',ledger)
            self.assertEqual(request.call_count,1)
        for name,data in original.items():self.assertEqual((self.root/name).read_bytes(),data)
        self.assertNotIn('secret@example.invalid',(self.root/retry.RESULT).read_text())

    def test_timeout_consumes_guard(self):
        with patch.object(retry,'request',side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):retry.dispatch('url','key','email','password','challenge',retry.eligibility())
        with self.assertRaisesRegex(ValueError,'ATTEMPT_3_ALREADY_CONSUMED'):retry.eligibility()

    def test_modified_ledger_rejected(self):
        self.write('signup-result.json',{'changed':True})
        with self.assertRaisesRegex(ValueError,'PREVIOUS_LEDGER_CHANGED'):retry.eligibility()

    def test_old_reconciliation_rejected(self):
        self.review['verified_at']=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
        self.write('reviewed-retry-reconciliation.json',self.review)
        with self.assertRaisesRegex(ValueError,'FRESH_RECONCILIATION_REQUIRED'):retry.eligibility()

    def test_rate_window_not_bypassed(self):
        self.write('eligible-signup-attempt-after-smtp-correction.json',{'attempted_at':(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()})
        self.review['ledger_sha256']=reconcile.ledger_hashes()
        self.write('reviewed-retry-reconciliation.json',self.review)
        with self.assertRaisesRegex(ValueError,'EMAIL_RATE_WINDOW_NOT_ELAPSED'):retry.eligibility()

    def test_partial_state_is_not_eligible(self):
        for key in ('auth_users','profiles','notification_preferences','identities','sessions','refresh_tokens'):
            state=clean_state();state[key]=1
            self.assertFalse(reconcile.is_clean_for_signup(state))
        state=clean_state();state['enrollment_state'][0]['bound']=True
        self.assertFalse(reconcile.is_clean_for_signup(state))

    def test_live_partial_user_stops_without_network_signup(self):
        conn=MagicMock();conn.__enter__.return_value=conn
        state=clean_state();state['auth_users']=1
        with patch.object(retry,'confirm_operator'),patch.object(retry,'public_config',return_value=('url','key')),patch.object(retry,'hidden_email',return_value='fixture@example.invalid'),patch.object(retry,'hidden_password',return_value='synthetic-password'),patch.object(retry,'admin',return_value=conn),patch.object(retry,'inspect_state',return_value=state),patch.object(retry,'request') as request:
            with self.assertRaisesRegex(ValueError,'REMOTE_STATE_CHANGED_DO_NOT_SIGNUP'):retry.run()
            request.assert_not_called()
            self.assertFalse((self.root/retry.MARKER).exists())
