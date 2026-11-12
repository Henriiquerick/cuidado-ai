"""Read-only gate before the single internal Email Auth validation invitation."""
from datetime import datetime, timezone
import json
import re

from cloud_common import LOCAL
from apply_remote_accounts import postcheck, feedback_digest, require
from publish_feedback_compatibility import admin, snapshot
from prepare_supabase import approved_bundle
from probe_remote_auth import public_config, request
from smoke_active_snapshot import baseline, POINT
from risk_http.mobile_projection import project_mobile
from validate_public_preview import timed

OUTPUT = LOCAL / 'sprint293b'


def run():
    prior = json.loads((LOCAL/'sprint293/migration.json').read_text())
    approved_cloud = json.loads((LOCAL/'sprint293/smoke-after.json').read_text())
    url, key = public_config()
    evidence = {'verified_at': datetime.now(timezone.utc).isoformat()}
    with admin() as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        postcheck(conn)
        require(conn.execute('SELECT count(*) FROM auth.users').fetchone() == (0,), 'AUTH_USERS_NOT_EMPTY')
        require(conn.execute('SELECT (SELECT count(*) FROM storage.objects),(SELECT count(*) FROM storage.buckets)').fetchone() == (0,0), 'STORAGE_NOT_EMPTY')
        current, metadata = snapshot(conn, approved_bundle(LOCAL/'approved-serving'))
        require(metadata == prior['snapshot_metadata'], 'SNAPSHOT_METADATA_CHANGED')
        require(list(feedback_digest(conn)) == prior['feedback_before'], 'ORIGINAL_FEEDBACK_CHANGED')
        evidence.update(snapshot_reconciled=True, cells=current['cells'], sample_size=current['sample_events'],
                        original_feedback_preserved=True, storage_empty=True,
                        auth_users=0, enrollments=0, profiles=0, notification_preferences=0,
                        grants_and_rls_match=True)
    status, settings = request(url,key,'/auth/v1/settings')
    require(status == 200 and isinstance(settings,dict), 'AUTH_SETTINGS_UNAVAILABLE')
    require(settings.get('external',{}).get('email') is True and settings.get('mailer_autoconfirm') is False
            and settings.get('disable_signup') is False, 'EMAIL_AUTH_SETTINGS_DIVERGED')
    for table in ('profiles','notification_preferences'):
        status,data = request(url,key,f'/rest/v1/{table}?select=user_id&limit=0')
        require(status in (401,403) and isinstance(data,dict) and data.get('code') == '42501', 'ANON_ACCESS_DIVERGED')
    status,data = request(url,key,'/rest/v1/enrollments?select=slot&limit=0',headers={'Accept-Profile':'alpha_private'})
    require(status == 406 and isinstance(data,dict) and data.get('code') == 'PGRST106', 'PRIVATE_SCHEMA_EXPOSED')
    evidence.update(email_confirmation_required=True, private_schema_not_exposed=True, anon_denied=True)
    # Only public runtime GET/POST risk; never invoke feedback or send identity.
    service_url = approved_cloud['cloud']['url']
    checks = [('health','/health',None,{'status':'ALIVE'}),
              ('ready','/ready',None,{'status':'READY'}),
              ('risk','/v1/risk/location',{'latitude':POINT[0],'longitude':POINT[1]},project_mobile(baseline()))]
    for name,path,body,expected in checks:
        response = timed(service_url,path,body)
        status, data, elapsed = response['http_status'], response['body'], response['roundtrip_ms']
        require(status == 200 and data == expected, 'RISK_SMOKE_DIVERGED')
        evidence[name] = {'status':status,'baseline_match':True,'duration_ms':elapsed}
    evidence.update(internal_invite_created=False, signup_attempted=False,
                    hook_enabled='REQUIRES_CURRENT_DASHBOARD_CONFIRMATION')
    OUTPUT.mkdir(parents=True,exist_ok=True)
    (OUTPUT/'preflight.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    return evidence


if __name__ == '__main__':
    try:
        print(json.dumps(run()))
    except Exception as error:
        result = {'status':'STOP','exception_class':type(error).__name__, 'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code'] = str(error)
        print(json.dumps(result))
        raise SystemExit(1)
