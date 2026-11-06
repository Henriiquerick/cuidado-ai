"""Sprint 2.9.3 explicit stages. No Auth users, invitations or cloud resources created."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import re

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from cloud_common import ROOT, LOCAL
from preflight_remote_auth import preflight, OUTPUT
from prepare_supabase import approved_bundle, MIGRATIONS
from publish_feedback_compatibility import admin, snapshot, cloud_state, hash_value

MIGRATION = '20261105000100_alpha_accounts.sql'


def save(name, value):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / name).write_text(json.dumps(value, indent=2, default=str) + '\n', encoding='utf-8')


def migration_body(raw):
    """Only unwrap the reviewed file's outer transaction, not PL/pgSQL blocks."""
    source = raw.decode('utf-8')
    starts = list(re.finditer(r'^BEGIN;\s*$', source, re.M))
    ends = list(re.finditer(r'^COMMIT;\s*$', source, re.M))
    if len(starts) != 1 or len(ends) != 1 or ends[0].end() != len(source):
        raise ValueError('UNEXPECTED_TRANSACTION_WRAPPER')
    if any(line.strip() and not line.lstrip().startswith('--')
           for line in source[:starts[0].start()].splitlines()):
        raise ValueError('SQL_BEFORE_TRANSACTION')
    return source[starts[0].end():ends[0].start()]


def feedback_digest(conn):
    # Entire row (including taxonomy) is hashed inside PostgreSQL; no content exits.
    return conn.execute("""SELECT count(*), md5(coalesce(string_agg(
        md5(to_jsonb(f)::text), '' ORDER BY feedback_id), ''))
        FROM feedback_private.product_feedback f""").fetchone()


def require(condition, code):
    if not condition:
        raise ValueError(code)


def postcheck(conn):
    tables = conn.execute("""SELECT n.nspname,c.relname,pg_get_userbyid(c.relowner),c.relrowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind='r' AND ((n.nspname='public' AND c.relname IN ('profiles','notification_preferences'))
        OR n.nspname='alpha_private') ORDER BY n.nspname,c.relname""").fetchall()
    require(tables == [('alpha_private','enrollments','postgres',True),
                      ('public','notification_preferences','postgres',True),
                      ('public','profiles','postgres',True)], 'TABLE_OWNER_OR_RLS_DIVERGENCE')
    funcs = conn.execute("""SELECT n.nspname,p.proname,pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig
        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
        WHERE n.nspname='alpha_private' OR (n.nspname='public' AND p.proname IN
        ('alpha_verified_account','alpha_touch_updated_at','delete_my_alpha_account'))
        ORDER BY n.nspname,p.proname""").fetchall()
    expected = {'before_user_created':False,'bind_created_account':True,'normalize_enrollment':False,
                'alpha_touch_updated_at':False,'alpha_verified_account':True,'delete_my_alpha_account':True}
    require(len(funcs) == 6 and all(owner == 'postgres' and expected.get(name) == definer
            and settings == ['search_path=""'] for _,name,owner,definer,settings in funcs), 'FUNCTION_SECURITY_DIVERGENCE')
    checks = []
    for role in ('anon','authenticated','service_role','supabase_auth_admin'):
        private = conn.execute("""SELECT has_schema_privilege(%s,'alpha_private','USAGE'),
            has_schema_privilege(%s,'alpha_private','CREATE'),
            has_table_privilege(%s,'alpha_private.enrollments','SELECT'),
            has_table_privilege(%s,'alpha_private.enrollments','INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'),
            has_function_privilege(%s,'alpha_private.before_user_created(jsonb)','EXECUTE'),
            has_function_privilege(%s,'alpha_private.bind_created_account()','EXECUTE'),
            has_function_privilege(%s,'alpha_private.normalize_enrollment()','EXECUTE')""", (role,)*7).fetchone()
        require(private == ((True,False,True,False,True,False,False) if role == 'supabase_auth_admin'
                            else (False,)*7), 'PRIVATE_GRANT_DIVERGENCE')
        checks.append({'role': role, 'private_permissions_match': True})
    for table, mutable in (('profiles',['age_range','cep_prefix']),
                           ('notification_preferences',['monitoring_enabled','notifications_enabled','high_enabled','very_high_enabled'])):
        relation = 'public.' + table
        require(conn.execute("SELECT has_table_privilege('anon',%s,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')",(relation,)).fetchone() == (False,), 'ANON_TABLE_ACCESS')
        require(conn.execute("""SELECT has_table_privilege('authenticated',%s,'SELECT'),
            has_table_privilege('authenticated',%s,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'),
            has_column_privilege('authenticated',%s,'user_id','UPDATE'),
            has_column_privilege('authenticated',%s,'user_id','INSERT')""",(relation,)*4).fetchone() == (True,False,False,True), 'AUTHENTICATED_TABLE_GRANT_DIVERGENCE')
        for column in mutable:
            require(conn.execute("SELECT has_column_privilege('authenticated',%s,%s,'INSERT'),has_column_privilege('authenticated',%s,%s,'UPDATE')",(relation,column,relation,column)).fetchone() == (True,True), 'COLUMN_GRANT_DIVERGENCE')
    policies = conn.execute("""SELECT schemaname,tablename,policyname,roles,cmd,qual,with_check FROM pg_policies
        WHERE schemaname='alpha_private' OR (schemaname='public' AND tablename IN
        ('profiles','notification_preferences')) ORDER BY schemaname,tablename,policyname""").fetchall()
    require(len(policies) == 7, 'POLICY_COUNT_DIVERGENCE')
    for schema,table,name,roles,command,using,check in policies:
        if schema == 'alpha_private':
            require(roles == ['supabase_auth_admin'] and command == 'SELECT' and using == 'true', 'PRIVATE_POLICY_DIVERGENCE')
        else:
            require(roles == ['authenticated'] and command in ('SELECT','INSERT','UPDATE'), 'PUBLIC_POLICY_DIVERGENCE')
            for expression in [v for v in (using,check) if v]:
                require(all(fragment in expression for fragment in ('user_id','auth.uid()','alpha_verified_account()')), 'POLICY_PREDICATE_DIVERGENCE')
    constraints = conn.execute("""SELECT conrelid::regclass::text,conname,convalidated,pg_get_constraintdef(oid)
        FROM pg_constraint WHERE conrelid IN ('alpha_private.enrollments'::regclass,'public.profiles'::regclass,
        'public.notification_preferences'::regclass) ORDER BY conrelid::regclass::text,conname""").fetchall()
    require(all(r[2] for r in constraints) and len(constraints) == 12, 'CONSTRAINT_DIVERGENCE')
    triggers = conn.execute("""SELECT tgrelid::regclass::text,tgname,tgenabled,pg_get_triggerdef(oid)
        FROM pg_trigger WHERE NOT tgisinternal AND tgrelid IN ('auth.users'::regclass,
        'alpha_private.enrollments'::regclass,'public.profiles'::regclass,'public.notification_preferences'::regclass)
        ORDER BY tgname""").fetchall()
    require(len(triggers) == 4 and all(t[2] == 'O' for t in triggers), 'TRIGGER_DIVERGENCE')
    counts = conn.execute('SELECT (SELECT count(*) FROM alpha_private.enrollments), (SELECT count(*) FROM public.profiles), (SELECT count(*) FROM public.notification_preferences)').fetchone()
    require(counts == (0,0,0), 'ACCOUNTS_NOT_EMPTY')
    return {'tables': tables, 'functions': funcs, 'private_permissions': checks,
            'policies': policies, 'constraints': constraints, 'triggers': triggers,
            'empty_enrollment_profiles_preferences': True}


def migrate():
    raw = (ROOT/'supabase/migrations'/MIGRATION).read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    body = migration_body(raw)
    baseline = json.loads((OUTPUT/'smoke-before.json').read_text())
    require(baseline['passed'] is True, 'PRE_MIGRATION_SMOKE_REQUIRED')
    bundle = approved_bundle(LOCAL/'approved-serving')
    with admin() as conn:
        gates = preflight(conn)
        save('preflight.json', gates)
        require(not gates['stop_reasons'], 'PREFLIGHT_STOP')
        with conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(214026,1)')
            expected = {name:hashlib.sha256((ROOT/'supabase/migrations'/name).read_bytes()).hexdigest() for name in MIGRATIONS}
            require(dict(conn.execute('SELECT name,sha256 FROM alpha_operations.migration_history')) == expected, 'LEDGER_DIVERGENCE')
            # Keep reconciliation stable while preserving all existing product data.
            conn.execute('LOCK TABLE risk_private.risk_snapshots,risk_private.risk_cell_assessments,feedback_private.product_feedback IN SHARE MODE')
            before = snapshot(conn,bundle)
            feedback_before = feedback_digest(conn)
            conn.execute(body)
            checks = postcheck(conn)
            conn.execute('INSERT INTO alpha_operations.migration_history(name,sha256) VALUES (%s,%s)',(MIGRATION,checksum))
            require(snapshot(conn,bundle) == before and feedback_digest(conn) == feedback_before, 'EXISTING_DATA_CHANGED')
        # Separate read-only transaction proves the committed state.
        with conn.transaction():
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            require(snapshot(conn,bundle) == before, 'POST_COMMIT_SNAPSHOT_CHANGED')
            checks = postcheck(conn)
            require(conn.execute('SELECT sha256 FROM alpha_operations.migration_history WHERE name=%s',(MIGRATION,)).fetchone() == (checksum,), 'POST_COMMIT_LEDGER_MISMATCH')
    result = {'applied_at': datetime.now(timezone.utc).isoformat(), 'migration':MIGRATION,
              'sha256':checksum, 'status':'COMMITTED', 'snapshot':before[0],
              'snapshot_metadata':before[1], 'feedback_before':feedback_before,
              'existing_feedback_unchanged_in_transaction':True, 'checks':checks,
              'hook_dashboard_activation':'PENDING', 'real_auth_flow':'NOT_TESTED'}
    save('migration.json',result)
    print(json.dumps({k:result[k] for k in ('status','migration','sha256','snapshot','hook_dashboard_activation')}))


def smoke(stage):
    from validate_public_preview import timed
    from smoke_active_snapshot import baseline, POINT
    from risk_http.mobile_projection import project_mobile
    service, state = cloud_state()
    state['spec_hash'] = hash_value(service['spec'])
    if stage == 'after':
        require(state == json.loads((OUTPUT/'smoke-before.json').read_text())['cloud'], 'CLOUD_CHANGED')
    responses = {}
    for name,path,body,expected in (
        ('health','/health',None,{'status':'ALIVE'}),
        ('ready','/ready',None,{'status':'READY'}),
        ('risk','/v1/risk/location',{'latitude':POINT[0],'longitude':POINT[1]},project_mobile(baseline()))):
        response = timed(state['url'],path,body)
        require(response['http_status'] == 200 and response['body'] == expected, 'HTTP_BASELINE_MISMATCH')
        responses[name] = response
    # Dedicated synthetic marker, no comment/PII; remove only these test records.
    version = '0.0.0-' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')
    with admin() as conn:
        require(conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s',(version,)).fetchone() == (0,), 'TEST_MARKER_COLLISION')
        try:
            for name,body in (
                ('legacy',{'helpful':True,'reason_code':'USEFUL','app_version':version}),
                ('v2',{'helpful':True,'reason_code':'GUIDANCE_USEFUL','taxonomy_version':2,'app_version':version})):
                body.update({'platform':'android','assessment_status':'ASSESSMENT_AVAILABLE'})
                response = timed(state['url'],'/v1/feedback',body)
                responses['feedback_'+name] = response
                require(response['http_status'] == 201 and response['body'] == {'status':'RECEIVED'}, 'FEEDBACK_SMOKE_FAILED')
            require(conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s',(version,)).fetchone() == (2,), 'FEEDBACK_COUNT_MISMATCH')
        finally:
            with conn.transaction():
                removed = conn.execute('DELETE FROM feedback_private.product_feedback WHERE app_version=%s',(version,)).rowcount
            require(conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s',(version,)).fetchone() == (0,), 'SYNTHETIC_CLEANUP_FAILED')
    result = {'verified_at':datetime.now(timezone.utc).isoformat(), 'passed':True,
              'cloud':state, 'responses':responses, 'synthetic_feedback_removed':removed}
    save('smoke-'+stage+'.json',result)
    print(json.dumps({'stage':stage,'passed':True,'http_statuses':{k:v['http_status'] for k,v in responses.items()},'synthetic_feedback_removed':removed,'cloud_revision':state['revision']}))


def verify_sql():
    """Actual DB roles, synthetic hook arguments; no GoTrue/JWT claims of success."""
    results = {}
    with admin() as conn:
        postcheck(conn)
        before = snapshot(conn,approved_bundle(LOCAL/'approved-serving'))
        feedback_before = feedback_digest(conn)

        def as_role(role,query,params=None):
            with conn.transaction():
                conn.execute(sql.SQL('SET LOCAL ROLE {}').format(sql.Identifier(role)))
                try:
                    return conn.execute(query,params).fetchall()
                finally:
                    # On SQL error the savepoint rollback restores the role.
                    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INERROR:
                        conn.execute('RESET ROLE')

        def denied(role,query,params=None):
            try:
                as_role(role,query,params)
            except psycopg.errors.InsufficientPrivilege:
                return True
            raise ValueError('EXPECTED_ACCESS_DENIAL')

        with conn.transaction(force_rollback=True):
            # All fixture/grant changes roll back, even on success.
            for role in ('anon','authenticated','service_role'):
                # Prove SET ROLE itself succeeds before counting any denial.
                require(as_role(role,'SELECT current_user') == [(role,)], 'ROLE_SWITCH_FAILED')
            for role in ('anon','authenticated','service_role'):
                results[role+'_private_denied'] = denied(role,'SELECT 1 FROM alpha_private.enrollments LIMIT 0')
                results[role+'_hook_denied'] = denied(role,'SELECT alpha_private.before_user_created(%s)',(Jsonb({}),))
            for table in ('profiles','notification_preferences'):
                results['anon_'+table+'_denied'] = denied('anon',f'SELECT 1 FROM public.{table} LIMIT 0')
                require(as_role('authenticated',f'SELECT 1 FROM public.{table}') == [], 'UNAUTHENTICATED_PROFILE_VISIBLE')
                results['missing_subject_'+table+'_empty'] = True
            results['unverified_account_denied'] = as_role('authenticated','SELECT public.alpha_verified_account()') == [(False,)]
            results['deletion_without_subject_denied'] = denied('authenticated',"SELECT public.delete_my_alpha_account('EXCLUIR')")
            expected_denial = {'error':{'http_code':403,'message':'ALPHA_ENROLLMENT_UNAVAILABLE'}}
            payload = {'user':{'email':'internal-fixture@example.invalid','app_metadata':{'provider':'email'},'is_anonymous':False}}
            for provider in ('email','google'):
                payload['user']['app_metadata']['provider'] = provider
                require(conn.execute('SELECT alpha_private.before_user_created(%s)',(Jsonb(payload),)).fetchall() == [(expected_denial,)], 'ZERO_INVITATION_HOOK_ALLOWED')
                results[provider+'_zero_invitations_denied'] = True
            conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (1,'internal-fixture@example.invalid')")
            for provider in ('email','google'):
                payload['user']['app_metadata']['provider'] = provider
                require(conn.execute('SELECT alpha_private.before_user_created(%s)',(Jsonb(payload),)).fetchall() == [({},)], 'SYNTHETIC_INVITATION_DENIED')
                results[provider+'_synthetic_invitation_eligible_sql_only'] = True
            conn.execute('UPDATE alpha_private.enrollments SET enabled=false WHERE slot=1')
            require(conn.execute('SELECT alpha_private.before_user_created(%s)',(Jsonb(payload),)).fetchall() == [(expected_denial,)], 'REVOKED_INVITATION_ALLOWED')
            results['revoked_invitation_denied_sql_only'] = True
        postcheck(conn)
        require(snapshot(conn,approved_bundle(LOCAL/'approved-serving')) == before, 'SQL_TEST_SNAPSHOT_CHANGED')
        require(feedback_digest(conn) == feedback_before, 'SQL_TEST_FEEDBACK_CHANGED')
    require(all(results.values()), 'SQL_TEST_FAILED')
    result = {'verified_at':datetime.now(timezone.utc).isoformat(),'checks':results,
              'persisted_invitations':0,'auth_users_created':0,'fixture_and_grants_rolled_back':True,
              'actual_gotrue_hook_dispatch_tested':False,'actual_oauth_tested':False,
              'hook_logic_execution_role':'postgres', 'auth_admin_set_role_available':False,
              'auth_admin_effective_permissions':'catalog checks passed; real GoTrue execution pending',
              'remote_hook_internal_failure_test':'PENDING_GOTRUE; local PostgreSQL test passed'}
    save('sql-validation.json',result)
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['smoke-before','migrate','smoke-after','verify-sql'])
    args = parser.parse_args()
    try:
        if args.stage == 'migrate': migrate()
        elif args.stage == 'verify-sql': verify_sql()
        else: smoke(args.stage.removeprefix('smoke-'))
        return 0
    except Exception as error:
        # No provider detail (may contain connection strings or email values).
        result = {'status':'STOP','stage':args.stage,'exception_class':type(error).__name__,
                  'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code'] = str(error)
        save('last-error.json',result)
        print(json.dumps(result))
        return 1


if __name__ == '__main__': raise SystemExit(main())
