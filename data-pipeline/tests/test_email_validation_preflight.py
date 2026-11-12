"""Synthetic read-only gate tests; no network or database is contacted."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/alpha'))
import preflight_email_validation as gate


class EmailValidationGateTests(unittest.TestCase):
    def execute(self, *, users=0, storage=(0,0), feedback=(2,'synthetic'), metadata=None):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root=Path(directory)
            (root/'sprint293').mkdir()
            (root/'sprint293/migration.json').write_text(json.dumps({'snapshot_metadata':{'version':'fixture'},'feedback_before':[2,'synthetic']}))
            (root/'sprint293/smoke-after.json').write_text(json.dumps({'cloud':{'url':'https://runtime.example.test'}}))
            stack.enter_context(patch.object(gate,'LOCAL',root))
            stack.enter_context(patch.object(gate,'OUTPUT',root/'output'))
            conn=MagicMock()
            conn.__enter__.return_value=conn
            conn.execute.return_value.fetchone.side_effect=[(users,),storage]
            stack.enter_context(patch.object(gate,'admin',return_value=conn))
            stack.enter_context(patch.object(gate,'postcheck'))
            stack.enter_context(patch.object(gate,'approved_bundle'))
            stack.enter_context(patch.object(gate,'snapshot',return_value=({'cells':1475,'sample_events':87493}, metadata or {'version':'fixture'})))
            stack.enter_context(patch.object(gate,'feedback_digest',return_value=feedback))
            stack.enter_context(patch.object(gate,'public_config',return_value=('https://project.example.test','synthetic')))
            request=stack.enter_context(patch.object(gate,'request',side_effect=[
                (200,{'external':{'email':True},'mailer_autoconfirm':False,'disable_signup':False}),
                (403,{'code':'42501'}),(403,{'code':'42501'}),(406,{'code':'PGRST106'})]))
            stack.enter_context(patch.object(gate,'baseline',return_value={}))
            stack.enter_context(patch.object(gate,'project_mobile',return_value={'status':'fixture'}))
            stack.enter_context(patch.object(gate,'timed',side_effect=[
                {'http_status':200,'body':body,'roundtrip_ms':1}
                for body in ({'status':'ALIVE'},{'status':'READY'},{'status':'fixture'})]))
            result=gate.run()
            self.assertTrue(all(call.args[2] != '/auth/v1/signup' for call in request.call_args_list))
            self.assertFalse(any(word in str(call).upper() for call in conn.execute.call_args_list for word in ('INSERT ','UPDATE ','DELETE ')))
            return result

    def test_success_never_invites_or_sends_email(self):
        result=self.execute()
        self.assertFalse(result['internal_invite_created'])
        self.assertFalse(result['signup_attempted'])
        self.assertEqual(result['hook_enabled'],'REQUIRES_CURRENT_DASHBOARD_CONFIRMATION')

    def test_existing_user_stops(self):
        with self.assertRaisesRegex(ValueError,'AUTH_USERS_NOT_EMPTY'): self.execute(users=1)

    def test_storage_divergence_stops(self):
        with self.assertRaisesRegex(ValueError,'STORAGE_NOT_EMPTY'): self.execute(storage=(0,1))

    def test_feedback_divergence_stops(self):
        with self.assertRaisesRegex(ValueError,'ORIGINAL_FEEDBACK_CHANGED'): self.execute(feedback=(3,'changed'))

    def test_metadata_divergence_stops(self):
        with self.assertRaisesRegex(ValueError,'SNAPSHOT_METADATA_CHANGED'): self.execute(metadata={'version':'changed'})
