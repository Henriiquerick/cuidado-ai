"""Fixed attempt 3 only: explicit terminal confirmation, fresh reconciliation, no retry."""
import argparse
from datetime import datetime,timedelta,timezone
import json
import re
import sys
from urllib.parse import urlencode

from signup_internal_email import (OUTPUT,REDIRECT,admin,require,public_config,request,
    hidden_email,hidden_password,pkce_pair,before_signup,after_signup,sanitized_failure)
from reconcile_email_attempts import ledger_hashes,inspect_state,is_clean_for_signup

MARKER='eligible-signup-attempt-3.json'
RESULT='signup-result-3.json'
CONFIRMATION='AUTORIZO UMA TENTATIVA 3'


def eligibility():
    require(not (OUTPUT/MARKER).exists(),'ATTEMPT_3_ALREADY_CONSUMED_NO_RETRY')
    review=json.loads((OUTPUT/'reviewed-retry-reconciliation.json').read_text())
    require(review.get('clean_for_signup') is True and is_clean_for_signup(review), 'REMOTE_STATE_NOT_CLEAN')
    require(review.get('snapshot_preserved') is True and review.get('feedback_preserved') is True
            and review.get('storage_empty') is True,'INVARIANT_RECONCILIATION_REQUIRED')
    require(review.get('ledger_sha256')==ledger_hashes(),'PREVIOUS_LEDGER_CHANGED')
    second=json.loads((OUTPUT/'signup-result-after-smtp-correction.json').read_text())
    require(second.get('http_status')==500 and second.get('status')=='SIGNUP_NOT_CONFIRMED'
            and second.get('provider_error_category')=='CONFIRMATION_EMAIL_DISPATCH_ERROR',
            'REVIEWED_EMAIL_DISPATCH_FAILURE_REQUIRED')
    prior=json.loads((OUTPUT/'eligible-signup-attempt-after-smtp-correction.json').read_text())
    attempted=datetime.fromisoformat(prior['attempted_at'])
    checked=datetime.fromisoformat(review['verified_at'])
    now=datetime.now(timezone.utc)
    require(attempted<=checked<=now and (now-checked).total_seconds()<=86400,'FRESH_RECONCILIATION_REQUIRED')
    require(now>=attempted+timedelta(hours=1),'EMAIL_RATE_WINDOW_NOT_ELAPSED')
    return review['ledger_sha256']


def confirm_operator():
    require(sys.stdin.isatty(),'INTERACTIVE_TERMINAL_REQUIRED')
    answer=input('Uma unica tentativa 3; falha/timeout nao libera repeticao. Digite AUTORIZO UMA TENTATIVA 3: ')
    require(answer==CONFIRMATION,'EXPLICIT_CONFIRMATION_REQUIRED')


def dispatch(url,key,email,password,challenge,approved_ledger):
    # Check again before consuming the fixed permit, including prior ledger identity.
    require(eligibility()==approved_ledger,'PREVIOUS_LEDGER_CHANGED')
    with (OUTPUT/MARKER).open('x',encoding='utf-8') as file:
        json.dump({'attempt':3,'attempted_at':datetime.now(timezone.utc).isoformat(),
            'explicit_operator_confirmation':True,'automatic_retry':False,
            'reviewed_ledger_sha256':approved_ledger},file)
    status,data=request(url,key,'/auth/v1/signup?'+urlencode({'redirect_to':REDIRECT}),
        {'email':email,'password':password,'data':{},'code_challenge':challenge,'code_challenge_method':'s256'})
    if status not in (200,201):
        result=sanitized_failure(status,data)
        (OUTPUT/RESULT).write_text(json.dumps(result)+'\n',encoding='utf-8')
        raise ValueError('SIGNUP_NOT_ACCEPTED_REVIEW_REQUIRED')
    return data


def run():
    ledger=eligibility()
    confirm_operator()
    url,key=public_config()
    email=hidden_email()
    password=hidden_password()
    with admin() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        require(is_clean_for_signup(inspect_state(conn)),'REMOTE_STATE_CHANGED_DO_NOT_SIGNUP')
        before_signup(conn,email)
    status,settings=request(url,key,'/auth/v1/settings')
    require(status==200 and isinstance(settings,dict) and settings.get('external',{}).get('email') is True
            and settings.get('mailer_autoconfirm') is False and settings.get('disable_signup') is False,
            'EMAIL_AUTH_SETTINGS_DIVERGED')
    verifier,challenge=pkce_pair()
    try:
        data=dispatch(url,key,email,password,challenge,ledger)
        email=password=None
        with admin() as conn,conn.transaction():
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            result=after_signup(conn,data)
        (OUTPUT/RESULT).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        return result
    finally:
        verifier=challenge=email=password=None


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-reviewed-attempt-3',action='store_true')
    args=parser.parse_args()
    if not args.execute_reviewed_attempt_3:
        parser.error('Explicit --execute-reviewed-attempt-3 and terminal confirmation are required.')
    try:
        print(json.dumps(run()))
    except (Exception,KeyboardInterrupt) as error:
        result={'status':'STOP','exception_class':type(error).__name__,'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):result['code']=str(error)
        print(json.dumps(result))
        raise SystemExit(1)
