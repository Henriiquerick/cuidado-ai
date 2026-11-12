"""One interactive eligible signup per reviewed attempt. No automatic retry.

This gate validates signup and pending confirmation, not browser-to-app completion.
The PKCE verifier exists only in this process; no callback/session is consumed here.
"""
import argparse
import base64
from datetime import datetime, timezone
import getpass
import hashlib
import json
import re
import secrets
import sys
from urllib.parse import urlencode
import warnings

from cloud_common import LOCAL
from apply_remote_accounts import feedback_digest, require
from publish_feedback_compatibility import admin, snapshot
from prepare_supabase import approved_bundle
from probe_remote_auth import public_config, request
from invite_internal_alpha import hidden_email

OUTPUT = LOCAL / 'sprint293b'
REDIRECT = 'cuidadoai://auth/callback'
SAFE_ERROR_CODES = frozenset({
    'unexpected_failure','validation_failed','bad_json','email_exists','user_already_exists',
    'signup_disabled','email_provider_disabled','weak_password','over_request_rate_limit',
    'over_email_send_rate_limit','email_address_not_authorized','email_address_invalid',
    'hook_timeout','hook_timeout_after_retry','hook_payload_over_size_limit',
    'hook_payload_invalid_content_type','request_timeout','captcha_failed',
})


def sanitized_failure(status,response):
    """Retain diagnostic categories only, never arbitrary provider strings."""
    data=response if isinstance(response,dict) else {}
    code=data.get('error_code')
    if not isinstance(code,str) or code not in SAFE_ERROR_CODES:
        candidate=data.get('code')
        code=candidate if isinstance(candidate,str) and candidate in SAFE_ERROR_CODES else None
    message=data.get('msg',data.get('message',''))
    category='UNCLASSIFIED_PROVIDER_ERROR'
    # Match only in memory and emit a fixed category, not SMTP/DB raw details.
    if isinstance(message,str):
        for prefix,label in (
            ('Error sending confirmation email','CONFIRMATION_EMAIL_DISPATCH_ERROR'),
            ('Database error saving new user','DATABASE_USER_CREATION_ERROR'),
            ('Error running hook','AUTH_HOOK_EXECUTION_ERROR'),
            ('ALPHA_ENROLLMENT_UNAVAILABLE','ENROLLMENT_REJECTED'),
        ):
            if message.startswith(prefix):
                category=label
                break
    return {'status':'SIGNUP_NOT_CONFIRMED','http_status':status,'automatic_retry':False,
            'auth_error_code':code,'provider_error_category':category,
            'provider_message_retained':False}


def hidden_password():
    require(sys.stdin.isatty(), 'INTERACTIVE_TERMINAL_REQUIRED')
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        first = getpass.getpass('Senha temporaria forte (16-128 caracteres, oculta): ')
        second = getpass.getpass('Repita a senha (oculta): ')
    require(first == second, 'PASSWORD_CONFIRMATION_MISMATCH')
    require(16 <= len(first) <= 128 and len(set(first)) >= 8, 'STRONG_TEMPORARY_PASSWORD_REQUIRED')
    return first


def pkce_pair():
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).decode('ascii').rstrip('=')
    return verifier, challenge


def preserved(conn):
    prior = json.loads((LOCAL/'sprint293/migration.json').read_text())
    summary, metadata = snapshot(conn, approved_bundle(LOCAL/'approved-serving'))
    require(metadata == prior['snapshot_metadata'], 'SNAPSHOT_CHANGED')
    require(list(feedback_digest(conn)) == prior['feedback_before'], 'ORIGINAL_FEEDBACK_CHANGED')
    require(conn.execute('SELECT (SELECT count(*) FROM storage.objects),(SELECT count(*) FROM storage.buckets)').fetchone() == (0,0), 'STORAGE_NOT_EMPTY')
    return summary


def counts(conn):
    return conn.execute('SELECT (SELECT count(*) FROM auth.users),(SELECT count(*) FROM alpha_private.enrollments),(SELECT count(*) FROM public.profiles),(SELECT count(*) FROM public.notification_preferences)').fetchone()


def before_signup(conn,email):
    require(counts(conn) == (0,1,0,0), 'PRE_SIGNUP_COUNTS_DIVERGED')
    require(conn.execute('SELECT slot,enabled,user_id IS NULL,email_normalized=%s FROM alpha_private.enrollments',(email,)).fetchall() == [(1,True,True,True)], 'AUTHORIZED_ENROLLMENT_MISMATCH')
    preserved(conn)


def after_signup(conn, response):
    require(isinstance(response,dict), 'INVALID_SIGNUP_RESPONSE')
    user = response.get('user',response)
    require(isinstance(user,dict) and isinstance(user.get('id'),str), 'AUTH_USER_NOT_RETURNED')
    require(not response.get('access_token') and not response.get('session'), 'UNEXPECTED_AUTH_SESSION')
    require(counts(conn) == (1,1,0,0), 'POST_SIGNUP_COUNTS_DIVERGED')
    row = conn.execute('''SELECT e.slot,e.enabled,e.user_id=u.id,
        u.email_confirmed_at IS NULL,u.confirmation_sent_at IS NOT NULL
        FROM alpha_private.enrollments e JOIN auth.users u ON u.id=e.user_id
        WHERE u.id::text=%s''',(user['id'],)).fetchone()
    require(row == (1,True,True,True,True), 'PENDING_CONFIRMATION_OR_BINDING_DIVERGED')
    preserved(conn)
    return {'status':'SIGNUP_PENDING_EMAIL_CONFIRMATION','signup_eligible':'accepted',
            'hook_accepted':True,'slot':1,'auth_users':1,'enrollments':1,'profiles':0,
            'notification_preferences':0,'enrollment_binding_matches':True,
            'email_dispatch_recorded':True,'smtp_acceptance':'NOT_INDEPENDENTLY_OBSERVED',
            'email_received':'PENDING_HUMAN_CHECK','confirmation':'PENDING',
            'callback_exchange':'NOT_TESTED','snapshot_preserved':True,'original_feedback_preserved':True}


def attempt_paths(retry_after_smtp_correction=False):
    if not retry_after_smtp_correction:
        return OUTPUT/'eligible-signup-attempt.json', OUTPUT/'signup-result.json'
    # A single, explicitly selected second attempt. Preserve the first evidence.
    prior=json.loads((OUTPUT/'eligible-signup-attempt.json').read_text())
    failure=json.loads((OUTPUT/'signup-result.json').read_text())
    reconciliation=json.loads((OUTPUT/'after-smtp-correction-reconciliation.json').read_text())
    require(failure.get('http_status') == 500 and failure.get('status') == 'SIGNUP_NOT_CONFIRMED',
            'REVIEWED_FIRST_FAILURE_REQUIRED')
    now=datetime.now(timezone.utc)
    attempted=datetime.fromisoformat(prior['attempted_at'])
    verified=datetime.fromisoformat(reconciliation['verified_at'])
    require(attempted <= verified <= now and (now-verified).total_seconds() <= 86400,
            'FRESH_POST_CORRECTION_RECONCILIATION_REQUIRED')
    # Conservative: leave a full email-rate window since the first attempt.
    require((now-attempted).total_seconds() >= 3600, 'EMAIL_RATE_WINDOW_NOT_ELAPSED')
    require(all(reconciliation.get(key) is True for key in (
        'database_preconditions_for_one_new_attempt','original_attempt_guard_preserved',
        'snapshot_preserved','original_feedback_preserved','storage_empty','enabled','other_slots_empty')),
        'POST_CORRECTION_INVARIANTS_REQUIRED')
    require(all(reconciliation.get(key) == 0 for key in (
        'auth_users','identities','sessions','profiles','notification_preferences'))
        and reconciliation.get('enrollments') == 1 and reconciliation.get('slot') == 1
        and reconciliation.get('enrollment_bound') is False, 'POST_CORRECTION_COUNTS_DIVERGED')
    return OUTPUT/'eligible-signup-attempt-after-smtp-correction.json', OUTPUT/'signup-result-after-smtp-correction.json'


def single_request(url,key,email,password,challenge,*,retry_after_smtp_correction=False):
    # Create-before-send: crashes/timeouts never authorize an automatic retry.
    OUTPUT.mkdir(parents=True,exist_ok=True)
    marker,result_path=attempt_paths(retry_after_smtp_correction)
    with marker.open('x',encoding='utf-8') as file:
        json.dump({'attempted_at':datetime.now(timezone.utc).isoformat(),'slot':1,'automatic_retry':False},file)
    status,response = request(url,key,'/auth/v1/signup?'+urlencode({'redirect_to':REDIRECT}), {
        'email':email,'password':password,'data':{},'code_challenge':challenge,'code_challenge_method':'s256',
    })
    # Never print the provider error message: it can include PII or credentials.
    if status not in (200,201):
        result=sanitized_failure(status,response)
        result_path.write_text(json.dumps(result)+'\n',encoding='utf-8')
        raise ValueError('SIGNUP_NOT_ACCEPTED_REVIEW_REQUIRED')
    return response


def run(retry_after_smtp_correction=False):
    marker,result_path=attempt_paths(retry_after_smtp_correction)
    require(not marker.exists(), 'SIGNUP_ALREADY_ATTEMPTED_NO_RETRY')
    manual=json.loads((OUTPUT/'dashboard-confirmation.json').read_text())
    require(manual.get('before_user_created_enabled') is True and manual.get('schema')=='alpha_private'
            and manual.get('function')=='before_user_created'
            and manual.get('exposed_schemas')==['graphql_public','public'], 'HUMAN_HOOK_GATE_REQUIRED')
    url,key=public_config()
    email=hidden_email()
    password=hidden_password()
    with admin() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        before_signup(conn,email)
    status,settings=request(url,key,'/auth/v1/settings')
    require(status==200 and isinstance(settings,dict) and settings.get('external',{}).get('email') is True
            and settings.get('mailer_autoconfirm') is False and settings.get('disable_signup') is False,
            'EMAIL_AUTH_SETTINGS_DIVERGED')
    verifier,challenge=pkce_pair()
    try:
        response=single_request(url,key,email,password,challenge,
                                retry_after_smtp_correction=retry_after_smtp_correction)
        password=None
        email=None
        with admin() as conn,conn.transaction():
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            result=after_signup(conn,response)
        result_path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        return result
    finally:
        # Best-effort removal of references; Python strings cannot guarantee zeroization.
        verifier=challenge=password=email=None


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-single-signup',action='store_true')
    parser.add_argument('--retry-after-smtp-correction',action='store_true',
                        help='Select the one reconciled second attempt; preserves the first attempt and blocks further retries.')
    args=parser.parse_args()
    if not args.execute_single_signup:
        parser.error('Explicit --execute-single-signup is required. No automatic retry.')
    try:
        print(json.dumps(run(args.retry_after_smtp_correction)))
    except (Exception,KeyboardInterrupt) as error:
        result={'status':'STOP','exception_class':type(error).__name__,'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code']=str(error)
        print(json.dumps(result))
        raise SystemExit(1)
