"""Read-only remote Auth gate. Emits metadata/aggregates only, never Auth rows."""
from datetime import datetime, timezone
import hashlib
import json
import os

import psycopg
from psycopg.rows import dict_row

from cloud_common import ROOT, LOCAL
from prepare_supabase import approved_bundle, MIGRATIONS
from activate_approved_snapshot import inspect
from validate_supabase_connection import main as validate_admin

OUTPUT = LOCAL / 'sprint293'

# Catalog dependencies reviewed against Supabase Auth migrations. SCIM deliberately
# retains its resource with user_id NULL; account deletion is not a SCIM purge.
EXPECTED_FKS = {
    child: ('auth.users', 'FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE')
    for child in ('auth.identities', 'auth.mfa_factors', 'auth.mfa_recovery_code_sets',
                  'auth.oauth_authorizations', 'auth.oauth_consents', 'auth.one_time_tokens',
                  'auth.sessions', 'auth.webauthn_challenges', 'auth.webauthn_credentials')
}
EXPECTED_FKS.update({
    'auth.mfa_amr_claims': ('auth.sessions', 'FOREIGN KEY (session_id) REFERENCES auth.sessions(id) ON DELETE CASCADE'),
    'auth.refresh_tokens': ('auth.sessions', 'FOREIGN KEY (session_id) REFERENCES auth.sessions(id) ON DELETE CASCADE'),
    'auth.scim_users': ('auth.users', 'FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE SET NULL'),
})


def reviewed_foreign_keys(rows):
    return (len(rows) == len(EXPECTED_FKS) and
            {r['child']: (r['parent'], r['definition']) for r in rows} == EXPECTED_FKS)


def preflight(conn):
    evidence = {'verified_at': datetime.now(timezone.utc).isoformat()}
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        def rows(query, params=()):
            cur.execute(query, params or None)
            return cur.fetchall()
        evidence['actor'] = rows("""SELECT current_user, session_user,
          has_schema_privilege(current_user,'auth','USAGE') AS auth_usage,
          has_schema_privilege(current_user,'public','CREATE') AS public_create,
          has_database_privilege(current_user,current_database(),'CREATE') AS schema_create,
          has_table_privilege(current_user,'auth.users','SELECT') AS auth_select,
          has_table_privilege(current_user,'auth.users','DELETE') AS auth_delete,
          has_table_privilege(current_user,'auth.users','REFERENCES') AS auth_references,
          has_table_privilege(current_user,'auth.users','TRIGGER') AS auth_trigger""")[0]
        evidence['roles'] = rows("""SELECT rolname, rolsuper, rolcanlogin, rolbypassrls
          FROM pg_roles WHERE rolname IN ('postgres','authenticated','anon','supabase_auth_admin','service_role') ORDER BY rolname""")
        evidence['schemas'] = rows("""SELECT nspname,pg_get_userbyid(nspowner) AS owner FROM pg_namespace
          WHERE nspname IN ('auth','public','storage','alpha_private') ORDER BY nspname""")
        evidence['auth_table_owners'] = rows("""SELECT c.relname,pg_get_userbyid(c.relowner) AS owner
          FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='auth' AND c.relname IN ('users','sessions','identities','refresh_tokens') ORDER BY c.relname""")
        evidence['foreign_keys'] = rows("""SELECT conrelid::regclass::text AS child,
          confrelid::regclass::text AS parent, pg_get_constraintdef(oid) AS definition
          FROM pg_constraint WHERE contype='f' AND (confrelid='auth.users'::regclass
          OR confrelid=to_regclass('auth.sessions')) ORDER BY conrelid::regclass::text,conname""")
        evidence['auth_user_triggers'] = rows("""SELECT tgname,pg_get_triggerdef(oid) AS definition
          FROM pg_trigger WHERE tgrelid='auth.users'::regclass AND NOT tgisinternal ORDER BY tgname""")
        evidence['existing_candidate_objects'] = rows("""SELECT n.nspname,c.relname FROM pg_class c
          JOIN pg_namespace n ON n.oid=c.relnamespace WHERE
          (n.nspname='public' AND c.relname IN ('profiles','notification_preferences'))
          OR n.nspname='alpha_private' ORDER BY n.nspname,c.relname""")
        evidence['auth_uid'] = rows("""SELECT p.prosecdef,p.provolatile,pg_get_userbyid(p.proowner) AS owner,
          has_function_privilege('authenticated',p.oid,'EXECUTE') AS authenticated_execute
          FROM pg_proc p WHERE p.oid='auth.uid()'::regprocedure""")
        evidence['exposed_schema_settings'] = rows("""SELECT r.rolname,
          split_part(setting,'=',2) AS exposed_schemas FROM pg_db_role_setting s
          LEFT JOIN pg_roles r ON r.oid=s.setrole CROSS JOIN LATERAL unnest(s.setconfig) setting
          WHERE setting LIKE 'pgrst.db_schemas=%'""")
        evidence['session_exposed_schemas'] = rows("SELECT current_setting('pgrst.db_schemas',true) AS value")[0]['value']
        evidence['storage'] = rows("""SELECT
          (SELECT count(*) FROM storage.objects) AS objects,
          (SELECT count(*) FROM storage.buckets) AS buckets""")[0]
        history = {row['name']: row['sha256'] for row in rows('SELECT name,sha256 FROM alpha_operations.migration_history ORDER BY name')}
        expected = {name:hashlib.sha256((ROOT/'supabase/migrations'/name).read_bytes()).hexdigest() for name in MIGRATIONS}
        evidence['migration_history_matches'] = history == expected
        evidence['ledger'] = history
        summary, metadata = inspect(cur, approved_bundle(LOCAL/'approved-serving'), active=True)
        evidence['snapshot'] = summary | {k:metadata[k] for k in ('contract_version','model_version','data_version','content_sha256','parquet_sha256')}
    actor = evidence['actor']
    reasons = []
    if actor['current_user'] != 'postgres' or actor['session_user'] != 'postgres' or not all(v for k,v in actor.items() if k not in ('current_user','session_user')):
        reasons.append('OWNER_OR_PRIVILEGE_DIVERGENCE')
    if len(evidence['roles']) != 5: reasons.append('MISSING_EXPECTED_ROLES')
    if not evidence['migration_history_matches']: reasons.append('MIGRATION_HISTORY_DIVERGENCE')
    if evidence['existing_candidate_objects']: reasons.append('CANDIDATE_OBJECTS_ALREADY_EXIST')
    if any(evidence['storage'].values()): reasons.append('STORAGE_NOT_EMPTY')
    if evidence['auth_user_triggers']: reasons.append('EXISTING_AUTH_TRIGGER_REQUIRES_REVIEW')
    if {r['relname']: r['owner'] for r in evidence['auth_table_owners']} != {
            name: 'supabase_auth_admin' for name in ('users','sessions','identities','refresh_tokens')}:
        reasons.append('AUTH_TABLE_OWNER_DIVERGENCE')
    if evidence['auth_uid'] != [{'prosecdef': False, 'provolatile': 's',
                                'owner': 'supabase_auth_admin', 'authenticated_execute': True}]:
        reasons.append('AUTH_UID_DIVERGENCE')
    if not reviewed_foreign_keys(evidence['foreign_keys']):
        reasons.append('FOREIGN_KEY_DEPENDENCIES_REQUIRE_REVIEW')
    evidence['stop_reasons'] = reasons
    evidence['database_gate'] = 'STOP' if reasons else 'METADATA_CHECKS_PASSED'
    evidence['dashboard_gate'] = 'MANUALLY_CONFIRMED_BY_PROJECT_OWNER_2026_11_05'
    evidence['manual_dashboard_evidence'] = {
        'exposed_schemas': ['graphql_public', 'public'],
        'postgres_hook_available': True, 'schema_and_function_selectors_available': True,
        'hook_saved': False, 'source': 'User confirmation in Sprint 2.9.3 conversation',
    }
    return evidence


def main():
    if validate_admin(): return 1
    try:
        with psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'],autocommit=True,
                             connect_timeout=10,prepare_threshold=None) as conn:
            conn.execute('SET extra_float_digits=3')
            conn.execute("SET statement_timeout='120s'")
            result = preflight(conn)
        OUTPUT.mkdir(parents=True,exist_ok=True)
        (OUTPUT/'preflight.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(result,indent=2))
        return 1 if result['stop_reasons'] else 0
    except Exception as error:
        print(json.dumps({'status':'AUTH_PREFLIGHT_FAILED','exception_class':type(error).__name__,
                          'sqlstate':getattr(error,'sqlstate',None)}))
        return 1


if __name__ == '__main__': raise SystemExit(main())
