"""RLS/lifecycle on disposable local PostgreSQL; auth.uid is a test-only JWT stand-in."""
import os
from pathlib import Path
import re
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

SOURCE = Path(__file__).resolve().parents[2] / 'supabase/migrations/20261105000100_alpha_accounts.sql'

@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires LOCAL test PostgreSQL')
class AlphaAccountTests(unittest.TestCase):
    def test_internal_invitation_tool_only_reserves_one_slot_without_user(self):
        import hashlib
        import sys
        sys.path.insert(0,str(SOURCE.parents[2]/'scripts/alpha'))
        from invite_internal_alpha import reserve, MIGRATION
        self.conn.execute('DELETE FROM auth.users')
        self.conn.execute('DELETE FROM alpha_private.enrollments')
        self.conn.execute('CREATE SCHEMA alpha_operations; CREATE TABLE alpha_operations.migration_history(name text PRIMARY KEY,sha256 text NOT NULL)')
        self.conn.execute('INSERT INTO alpha_operations.migration_history VALUES (%s,%s)',(MIGRATION,hashlib.sha256(SOURCE.read_bytes()).hexdigest()))
        reserve(self.conn,'  Internal+test@Example.TEST  ')
        self.assertEqual(self.conn.execute('SELECT slot,email_normalized,user_id FROM alpha_private.enrollments').fetchall(),[(1,'internal+test@example.test',None)])
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users').fetchone(),(0,))
        with self.assertRaisesRegex(ValueError,'INITIAL_INVITATION_ALREADY_EXISTS'):
            reserve(self.conn,'second@example.test')
        self.assertEqual(self.conn.execute('SELECT count(*) FROM alpha_private.enrollments').fetchone(),(1,))

    def setUp(self):
        self.dsn = os.environ['RISK_TEST_ADMIN_DSN']
        options = psycopg.conninfo.conninfo_to_dict(self.dsn)
        if options.get('host') not in ('localhost', '127.0.0.1', '::1') or options.get('hostaddr', '127.0.0.1') not in ('127.0.0.1', '::1'):
            raise RuntimeError('LOCAL_TEST_DATABASE_REQUIRED')
        suffix = uuid.uuid4().hex
        self.db = 'alpha_accounts_test_' + suffix
        self.roles = {'anon': 'anon_' + suffix, 'authenticated': 'auth_' + suffix,
                      'supabase_auth_admin': 'auth_admin_' + suffix,
                      'service_role': 'service_' + suffix}
        self.addCleanup(self.cleanup)
        with psycopg.connect(self.dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.db)))
            for role in self.roles.values(): admin.execute(sql.SQL('CREATE ROLE {} NOLOGIN').format(sql.Identifier(role)))
        self.conn = psycopg.connect(psycopg.conninfo.make_conninfo(self.dsn, dbname=self.db), autocommit=True)
        self.conn.execute("CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY, email text, email_confirmed_at timestamptz)")
        self.conn.execute("CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$")
        self.existing = uuid.uuid4()
        self.conn.execute("INSERT INTO auth.users VALUES (%s,'existing@example.test',now())",(self.existing,))
        for role in self.roles.values():
            self.conn.execute(sql.SQL('GRANT USAGE ON SCHEMA auth, public TO {}').format(sql.Identifier(role)))
        source = SOURCE.read_text(encoding='utf-8')
        for role, replacement in self.roles.items(): source = re.sub(r'\b' + role + r'\b', replacement, source)
        self.conn.execute(source)
        self.conn.execute(sql.SQL('GRANT INSERT ON auth.users TO {}').format(sql.Identifier(self.roles['supabase_auth_admin'])))
        self.a, self.b, self.unverified = [uuid.uuid4() for _ in range(3)]
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (1,'a@example.test'),(2,'b@example.test'),(3,'unverified@example.test')")
        self.conn.execute("INSERT INTO auth.users VALUES (%s,'a@example.test',now()),(%s,'b@example.test',now()),(%s,'unverified@example.test',NULL)", (self.a,self.b,self.unverified))

    def cleanup(self):
        if hasattr(self,'conn'): self.conn.close()
        with psycopg.connect(self.dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE IF EXISTS {}').format(sql.Identifier(self.db)))
            for role in self.roles.values(): admin.execute(sql.SQL('DROP ROLE IF EXISTS {}').format(sql.Identifier(role)))

    def as_user(self, user, query, parameters=(), role='authenticated'):
        with self.conn.transaction():
            self.conn.execute(sql.SQL('SET LOCAL ROLE {}').format(sql.Identifier(self.roles[role])))
            self.conn.execute("SELECT set_config('request.jwt.claim.sub',%s,true)", (str(user) if user else '',))
            result = self.conn.execute(query,parameters)
            return result.fetchall() if result.description else result.rowcount

    def seed(self):
        for user in [self.a,self.b]:
            self.as_user(user,'INSERT INTO public.profiles(user_id,age_range,cep_prefix) VALUES (%s,%s,%s)',(user,'25-34','123'))
            self.as_user(user,'INSERT INTO public.notification_preferences(user_id) VALUES (%s)',(user,))

    def hook(self, email, provider='email', **extra):
        payload={'user':{'email':email,'app_metadata':{'provider':provider},'is_anonymous':False,**extra}}
        return self.as_user(None,'SELECT alpha_private.before_user_created(%s)',(Jsonb(payload),),role='supabase_auth_admin')[0][0]

    def test_hook_email_google_and_private_normalized_five_slot_limit(self):
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (4,' New.Email+alpha@Example.TEST '),(5,'fifth@example.test')")
        self.assertEqual(self.conn.execute('SELECT email_normalized FROM alpha_private.enrollments WHERE slot=4').fetchone()[0],'new.email+alpha@example.test')
        for provider in ['email','google']:
            self.assertEqual(self.hook('  NEW.EMAIL+alpha@example.test ',provider),{})
            rejected=self.hook('not-invited@example.test',provider)
            self.assertEqual(rejected,{'error':{'http_code':403,'message':'ALPHA_ENROLLMENT_UNAVAILABLE'}})
            self.assertNotIn('not-invited',str(rejected))
        for slot in [0,6]:
            with self.assertRaises(psycopg.errors.CheckViolation):
                self.conn.execute('INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (%s,%s)',(slot,'sixth@example.test'))
        with self.assertRaises(psycopg.errors.UniqueViolation):
            self.conn.execute("UPDATE alpha_private.enrollments SET email_normalized=' A@EXAMPLE.TEST ' WHERE slot=5")
        self.assertEqual(self.conn.execute('SELECT count(*) FROM alpha_private.enrollments').fetchone()[0],5)
        for role in ['anon','authenticated','service_role']:
            for query,args in [('SELECT * FROM alpha_private.enrollments',()),('SELECT alpha_private.before_user_created(%s)',(Jsonb({}),))]:
                with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(self.a,query,args,role=role)
        for query in ["UPDATE alpha_private.enrollments SET enabled=false",'DELETE FROM alpha_private.enrollments',"INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (1,'x@example.test')"]:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(None,query,role='supabase_auth_admin')

    def test_hook_fail_closed_malformed_revoked_claimed_and_storage_error(self):
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (4,'new@example.test')")
        for email in [None,42,{},'','missing@example.test','new@example.test\n']:
            self.assertIn('error',self.hook(email))
        for provider in ['github','phone',None]: self.assertIn('error',self.hook('new@example.test',provider))
        self.assertIn('error',self.hook('new@example.test',is_anonymous=True))
        self.assertIn('error',self.hook('new@example.test',is_anonymous='false'))
        self.assertIn('error',self.hook('a@example.test'))  # already bound
        self.conn.execute('UPDATE alpha_private.enrollments SET enabled=false WHERE slot=4')
        self.assertIn('error',self.hook('new@example.test'))
        for payload in [None,{},[],{'user':[]},{'user':{'email':'new@example.test'}}]:
            response=self.as_user(None,'SELECT alpha_private.before_user_created(%s)',(Jsonb(payload),),role='supabase_auth_admin')[0][0]
            self.assertIn('error',response)
        self.conn.execute(sql.SQL('REVOKE SELECT ON alpha_private.enrollments FROM {}').format(sql.Identifier(self.roles['supabase_auth_admin'])))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.hook('new@example.test')

    def test_atomic_signup_binding_and_hook_bypass_are_fail_closed(self):
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (4,'new@example.test')")
        self.assertEqual(self.hook('new@example.test','google'),{})
        new_user=uuid.uuid4()
        self.as_user(None,'INSERT INTO auth.users VALUES (%s,%s,now())',(new_user,'new@example.test'),role='supabase_auth_admin')
        self.assertEqual(self.conn.execute('SELECT user_id FROM alpha_private.enrollments WHERE slot=4').fetchone()[0],new_user)
        for email in ['new@example.test','bypass@example.test']:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                self.as_user(None,'INSERT INTO auth.users VALUES (%s,%s,now())',(uuid.uuid4(),email),role='supabase_auth_admin')
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users').fetchone()[0],5)

    def test_concurrent_signup_cannot_share_an_invitation(self):
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (4,'race@example.test')")
        def attempt(_):
            try:
                with psycopg.connect(psycopg.conninfo.make_conninfo(self.dsn,dbname=self.db)) as connection:
                    connection.execute(sql.SQL('SET LOCAL ROLE {}').format(sql.Identifier(self.roles['supabase_auth_admin'])))
                    connection.execute('INSERT INTO auth.users VALUES (%s,%s,now())',(uuid.uuid4(),'race@example.test'))
                return True
            except psycopg.errors.InsufficientPrivilege:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(attempt,range(2)))
        self.assertEqual(sorted(results),[False,True])
        self.assertEqual(self.conn.execute("SELECT count(*) FROM auth.users WHERE email='race@example.test'").fetchone()[0],1)

    def test_existing_account_requires_explicit_uuid_binding(self):
        self.assertEqual(self.as_user(self.existing,'SELECT public.alpha_verified_account()'),[(False,)])
        self.conn.execute("INSERT INTO alpha_private.enrollments(slot,email_normalized) VALUES (4,'existing@example.test')")
        self.assertEqual(self.as_user(self.existing,'SELECT public.alpha_verified_account()'),[(False,)])
        self.conn.execute('UPDATE alpha_private.enrollments SET user_id=%s WHERE slot=4',(self.existing,))
        self.assertEqual(self.as_user(self.existing,'SELECT public.alpha_verified_account()'),[(True,)])

    def test_email_change_revocation_and_old_jwt_deny_profile_preferences(self):
        self.seed()
        for change in ["UPDATE auth.users SET email='changed@example.test' WHERE email='a@example.test'",
                       'UPDATE alpha_private.enrollments SET enabled=false WHERE slot=1']:
            self.conn.execute(change)
            self.assertEqual(self.as_user(self.a,'SELECT public.alpha_verified_account()'),[(False,)])
            for table in ['profiles','notification_preferences']:
                self.assertEqual(self.as_user(self.a,'SELECT * FROM public.'+table),[])
            self.assertEqual(self.as_user(self.a,"UPDATE public.profiles SET age_range='35-44'"),0)
            self.assertEqual(self.as_user(self.a,'UPDATE public.notification_preferences SET monitoring_enabled=true'),0)
            self.conn.execute("UPDATE auth.users SET email='a@example.test' WHERE id=%s",(self.a,))
        self.as_user(self.a,"SELECT public.delete_my_alpha_account('EXCLUIR')")
        self.assertIsNone(self.conn.execute('SELECT user_id FROM alpha_private.enrollments WHERE slot=1').fetchone()[0])
        self.assertFalse(self.conn.execute('SELECT enabled FROM alpha_private.enrollments WHERE slot=1').fetchone()[0])

    def test_definers_owner_empty_path_and_execute_grants(self):
        owner = self.conn.execute('SELECT current_user').fetchone()[0]
        rows = self.conn.execute("""SELECT p.proname, pg_get_userbyid(p.proowner), p.prosecdef, p.proconfig
          FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
          WHERE n.nspname='public' AND p.proname IN ('alpha_verified_account','delete_my_alpha_account')""").fetchall()
        self.assertEqual(len(rows), 2)
        for name, actual_owner, definer, config in rows:
            self.assertEqual(actual_owner, owner)
            self.assertTrue(definer)
            self.assertIn('search_path=""', config)
            signature = 'public.' + name + ('(text)' if name == 'delete_my_alpha_account' else '()')
            for role, expected in [('anon',False),('authenticated',True)]:
                self.assertEqual(self.conn.execute('SELECT has_function_privilege(%s,%s,%s)',
                    (self.roles[role],signature,'EXECUTE')).fetchone()[0],expected)
        hook = self.conn.execute("""SELECT p.prosecdef, p.proconfig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
          WHERE n.nspname='alpha_private' AND p.proname='before_user_created'""").fetchone()
        self.assertFalse(hook[0])
        self.assertIn('search_path=""',hook[1])
        for role, expected in [('anon',False),('authenticated',False),('service_role',False),('supabase_auth_admin',True)]:
            self.assertEqual(self.conn.execute('SELECT has_function_privilege(%s,%s,%s)',
                (self.roles[role],'alpha_private.before_user_created(jsonb)','EXECUTE')).fetchone()[0],expected)
        binder = self.conn.execute("""SELECT pg_get_userbyid(p.proowner), p.prosecdef, p.proconfig FROM pg_proc p
          JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='alpha_private' AND p.proname='bind_created_account'""").fetchone()
        self.assertEqual(binder,(owner,True,['search_path=""']))
        for role in self.roles.values():
            self.assertFalse(self.conn.execute('SELECT has_function_privilege(%s,%s,%s)',
                (role,'alpha_private.bind_created_account()','EXECUTE')).fetchone()[0])
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.as_user(None,"SELECT public.delete_my_alpha_account('EXCLUIR')",role='anon')
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.as_user(self.unverified,"SELECT public.delete_my_alpha_account('EXCLUIR')")

    def test_own_profile_and_preferences_only_immutable_identity(self):
        self.seed()
        self.assertEqual(self.as_user(self.a,'SELECT user_id FROM public.profiles'),[(self.a,)])
        self.assertEqual(self.as_user(self.a,'SELECT user_id FROM public.notification_preferences'),[(self.a,)])
        self.assertEqual(self.as_user(self.a,"UPDATE public.profiles SET age_range='35-44' WHERE user_id=%s",(self.b,)),0)
        self.assertEqual(self.as_user(self.a,"UPDATE public.notification_preferences SET high_enabled=false WHERE user_id=%s",(self.b,)),0)
        self.assertEqual(self.as_user(self.a,"UPDATE public.profiles SET age_range='35-44' WHERE user_id=%s",(self.a,)),1)
        for query,args in [('UPDATE public.profiles SET user_id=%s',(self.b,)),('DELETE FROM public.profiles',()),('INSERT INTO public.profiles(user_id,age_range) VALUES (%s,%s)',(uuid.uuid4(),'18-24'))]:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(self.a,query,args)
        for table in ['profiles','notification_preferences']:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(None,'SELECT * FROM public.'+table,role='anon')

    def test_unverified_denied_minimization_constraints_and_defaults(self):
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            self.as_user(self.unverified,'INSERT INTO public.profiles(user_id,age_range) VALUES (%s,%s)',(self.unverified,'18-24'))
        for age,cep in [('17','123'),('18-24','12345678')]:
            with self.assertRaises(psycopg.errors.CheckViolation): self.as_user(self.a,'INSERT INTO public.profiles(user_id,age_range,cep_prefix) VALUES (%s,%s,%s)',(self.a,age,cep))
        self.seed()
        self.assertEqual(self.as_user(self.a,'SELECT monitoring_enabled,notifications_enabled FROM public.notification_preferences'),[(False,False)])
        columns={row[0] for row in self.conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name IN ('profiles','notification_preferences')")}
        self.assertTrue(columns.isdisjoint({'latitude','longitude','h3_cell','email','password','token','birthdate','address'}))

    def test_confirmed_self_deletion_cascades_and_revokes_stale_jwt_access(self):
        self.seed()
        with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(self.a,"SELECT public.delete_my_alpha_account('no')")
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users').fetchone()[0],4)
        self.as_user(self.a,"SELECT public.delete_my_alpha_account('EXCLUIR')")
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users WHERE id=%s',(self.a,)).fetchone()[0],0)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM public.profiles').fetchone()[0],1)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM public.notification_preferences').fetchone()[0],1)
        self.assertEqual(self.as_user(self.a,'SELECT * FROM public.profiles'),[])
        self.assertEqual(self.as_user(self.b,'SELECT user_id FROM public.profiles'),[(self.b,)])
        with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(self.a,'INSERT INTO public.profiles(user_id,age_range) VALUES (%s,%s)',(self.a,'18-24'))

if __name__ == '__main__': unittest.main()
