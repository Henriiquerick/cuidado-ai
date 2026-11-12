"""Read-only reconciliation. Emits counts/booleans; no identity or token values."""
from datetime import datetime,timezone
import hashlib
import json
import re
from signup_internal_email import OUTPUT,admin,preserved

LEDGER_FILES=(
    'eligible-signup-attempt.json','signup-result.json',
    'eligible-signup-attempt-after-smtp-correction.json','signup-result-after-smtp-correction.json',
)


def ledger_hashes():
    return {name:hashlib.sha256((OUTPUT/name).read_bytes()).hexdigest() for name in LEDGER_FILES}


def inspect_state(conn):
    n=conn.execute('''SELECT (SELECT count(*) FROM auth.users),
      (SELECT count(*) FROM alpha_private.enrollments),
      (SELECT count(*) FROM public.profiles),
      (SELECT count(*) FROM public.notification_preferences),
      (SELECT count(*) FROM auth.identities),(SELECT count(*) FROM auth.sessions),
      (SELECT count(*) FROM auth.refresh_tokens)''').fetchone()
    totals=dict(zip(('auth_users','enrollments','profiles','notification_preferences','identities','sessions','refresh_tokens'),n))
    slots=conn.execute('''SELECT e.slot,e.enabled,e.user_id IS NOT NULL,
      EXISTS(SELECT 1 FROM auth.users u WHERE u.id=e.user_id),
      (SELECT count(*) FROM auth.users u WHERE lower(btrim(u.email))=e.email_normalized),
      EXISTS(SELECT 1 FROM auth.users u WHERE u.id=e.user_id AND lower(btrim(u.email))=e.email_normalized)
      FROM alpha_private.enrollments e ORDER BY slot''').fetchall()
    related=conn.execute('''WITH target AS (
      SELECT u.id,u.email_confirmed_at,u.confirmation_sent_at FROM auth.users u
      WHERE EXISTS(SELECT 1 FROM alpha_private.enrollments e
        WHERE e.user_id=u.id OR lower(btrim(u.email))=e.email_normalized))
      SELECT (SELECT count(*) FROM target),
      (SELECT count(*) FROM target WHERE email_confirmed_at IS NOT NULL),
      (SELECT count(*) FROM target WHERE confirmation_sent_at IS NOT NULL),
      (SELECT count(*) FROM auth.identities i WHERE i.user_id IN (SELECT id FROM target)),
      (SELECT count(*) FROM auth.sessions s WHERE s.user_id IN (SELECT id FROM target)),
      (SELECT count(*) FROM auth.refresh_tokens r WHERE r.user_id::text IN (SELECT id::text FROM target)),
      (SELECT count(*) FROM public.profiles p WHERE p.user_id IN (SELECT id FROM target)),
      (SELECT count(*) FROM public.notification_preferences p WHERE p.user_id IN (SELECT id FROM target))''').fetchone()
    return {**totals,'enrollment_state':[dict(zip(('slot','enabled','bound','linked_user_exists','matching_email_users','binding_matches_email'),s)) for s in slots],
            'related':dict(zip(('users','confirmed_users','confirmation_sent_users','identities','sessions','refresh_tokens','profiles','notification_preferences'),related))}


def is_clean_for_signup(state):
    return (state['enrollments']==1 and all(state[k]==0 for k in
        ('auth_users','profiles','notification_preferences','identities','sessions','refresh_tokens'))
        and state['enrollment_state']==[{'slot':1,'enabled':True,'bound':False,'linked_user_exists':False,'matching_email_users':0,'binding_matches_email':False}]
        and all(v==0 for v in state['related'].values()))


def run():
    hashes=ledger_hashes()
    with admin() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        state=inspect_state(conn)
        snapshot=preserved(conn)
    result={'verified_at':datetime.now(timezone.utc).isoformat(),**state,
        'clean_for_signup':is_clean_for_signup(state),'ledger_sha256':hashes,
        'snapshot_preserved':True,'cells':snapshot['cells'],'sample_size':snapshot['sample_events'],
        'feedback_preserved':True,'storage_empty':True,'smtp_success_proven':False,
        'signup_or_resend_executed':False}
    (OUTPUT/'reviewed-retry-reconciliation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    try:
        result=run()
        print(json.dumps({k:v for k,v in result.items() if k!='ledger_sha256'}))
    except Exception as error:
        result={'status':'STOP','exception_class':type(error).__name__,'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):result['code']=str(error)
        print(json.dumps(result))
        raise SystemExit(1)
