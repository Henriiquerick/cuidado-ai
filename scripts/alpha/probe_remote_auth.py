"""Public-client Auth/Data API probe. No real email, tokens or response dumps."""
import argparse
from datetime import datetime, timezone
import json
import os
import re
import secrets
import urllib.error
import urllib.request
import uuid

from cloud_common import ROOT
from apply_remote_accounts import OUTPUT, admin, postcheck, require, save, feedback_digest

PROJECT_URL = 'https://mfhwvdpowqmhypugaplr.supabase.co'
PUBLIC_NAMES = ('EXPO_PUBLIC_SUPABASE_URL','EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY')


def validate_public_config(url,key):
    require(bool(url) and bool(key), 'PUBLIC_CLIENT_CONFIG_MISSING')
    require(url == PROJECT_URL, 'PUBLIC_PROJECT_URL_MISMATCH')
    require(isinstance(key,str) and re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]{16,}',key),
            'PUBLISHABLE_KEY_REQUIRED')
    return url,key


def public_config():
    # Read ONLY two explicitly public settings. Never load/evaluate the dotenv file.
    values = {name:os.environ.get(name,'') for name in PUBLIC_NAMES}
    path = ROOT/'mobile/.env.local'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            name,sep,value = line.partition('=')
            name = name.strip()
            if sep and name in PUBLIC_NAMES and not values[name]:
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"',"'"):
                    value = value[1:-1]
                values[name] = value
    return validate_public_config(*(values[name] for name in PUBLIC_NAMES))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None


def request(url,key,path,body=None,headers=None):
    req = urllib.request.Request(url+path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'apikey':key,'Content-Type':'application/json',**(headers or {})})
    try:
        response = urllib.request.build_opener(NoRedirect()).open(req,timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read(262145)
        require(len(raw) <= 262144,'RESPONSE_TOO_LARGE')
        try:
            data = json.loads(raw)
        except ValueError:
            raise ValueError('NON_JSON_AUTH_RESPONSE') from None
        return response.status,data


def run(signup_denial=False):
    url,key = public_config()
    confirmation = json.loads((OUTPUT/'hook-dashboard-confirmation.json').read_text())
    require(confirmation['enabled'] is True and confirmation['schema'] == 'alpha_private', 'HOOK_CONFIRMATION_REQUIRED')
    results = {'verified_at':datetime.now(timezone.utc).isoformat(),'client_credential_type':'publishable',
               'signup_denial_requested':signup_denial}
    with admin() as conn:
        postcheck(conn)
        before = feedback_digest(conn)
        # Aggregate count only; never select existing users' fields.
        users_before = conn.execute('SELECT count(*) FROM auth.users').fetchone()[0]
        status,settings = request(url,key,'/auth/v1/settings')
        require(status == 200 and isinstance(settings,dict),'AUTH_SETTINGS_UNAVAILABLE')
        results['email_provider_enabled'] = settings.get('external',{}).get('email') is True
        results['email_confirmation_required'] = settings.get('mailer_autoconfirm') is False
        results['google_provider_enabled'] = settings.get('external',{}).get('google') is True
        results['signup_enabled'] = settings.get('disable_signup') is False
        for table in ('profiles','notification_preferences'):
            status,data = request(url,key,f'/rest/v1/{table}?select=user_id&limit=0')
            require(status in (401,403) and isinstance(data,dict) and data.get('code') == '42501','ANON_DATA_API_NOT_DENIED')
            results['anon_'+table+'_denied'] = True
        status,data = request(url,key,'/rest/v1/enrollments?select=slot&limit=0',headers={'Accept-Profile':'alpha_private'})
        require(status == 406 and isinstance(data,dict) and data.get('code') == 'PGRST106','PRIVATE_SCHEMA_API_GATE_FAILED')
        results['private_schema_not_exposed_http'] = True
        if signup_denial:
            require(results['email_provider_enabled'] and results['email_confirmation_required'] and results['signup_enabled'], 'EMAIL_CONFIGURATION_GATE_FAILED')
            # One request only. Never repeat automatically if the network outcome is uncertain.
            OUTPUT.mkdir(parents=True,exist_ok=True)
            with (OUTPUT/'signup-negative-attempt.json').open('x',encoding='utf-8') as file:
                json.dump({'attempted_at':results['verified_at'],'synthetic':True,'automatic_retry':False},file)
            status,data = request(url,key,'/auth/v1/signup',{
                'email':'closed-alpha-negative-'+uuid.uuid4().hex+'@example.com',
                'password':secrets.token_urlsafe(32),
            })
            results['signup_http_status'] = status
            results['generic_hook_denial'] = (status == 403 and isinstance(data,dict)
                and data.get('msg',data.get('message')) == 'ALPHA_ENROLLMENT_UNAVAILABLE')
            # Persist no raw GoTrue body: even failures can carry email/token fields.
            save('public-auth-probe.json',results)
            require(results['generic_hook_denial'],'EXPECTED_GENERIC_HOOK_REJECTION_NOT_OBSERVED')
        require(conn.execute('SELECT count(*) FROM auth.users').fetchone()[0] == users_before,'AUTH_USER_COUNT_CHANGED')
        require(feedback_digest(conn) == before,'AUTH_PROBE_FEEDBACK_CHANGED')
        postcheck(conn)
    results.update({'auth_user_count_unchanged':True,'enrollment_empty':True,'existing_feedback_unchanged':True,
                    'google_oauth_flow_tested':False,'real_email_sent':False})
    save('public-auth-probe.json',results)
    print(json.dumps(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--signup-denial',action='store_true',help='One synthetic signup expected to be blocked by the active hook.')
    args = parser.parse_args()
    try:
        run(args.signup_denial)
        return 0
    except Exception as error:
        result = {'status':'STOP','exception_class':type(error).__name__,'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code'] = str(error)
        print(json.dumps(result))
        return 1


if __name__ == '__main__': raise SystemExit(main())
