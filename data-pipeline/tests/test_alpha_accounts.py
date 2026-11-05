"""RLS/lifecycle on disposable local PostgreSQL; auth.uid is a test-only JWT stand-in."""
import os
from pathlib import Path
import re
import unittest
import uuid
import psycopg
from psycopg import sql

SOURCE = Path(__file__).resolve().parents[2] / 'supabase/migrations/20261105000100_alpha_accounts.sql'

@unittest.skipUnless(os.environ.get('RISK_TEST_ADMIN_DSN'), 'Requires LOCAL test PostgreSQL')
class AlphaAccountTests(unittest.TestCase):
    def setUp(self):
        self.dsn = os.environ['RISK_TEST_ADMIN_DSN']
        options = psycopg.conninfo.conninfo_to_dict(self.dsn)
        if options.get('host') not in ('localhost', '127.0.0.1', '::1') or options.get('hostaddr', '127.0.0.1') not in ('127.0.0.1', '::1'):
            raise RuntimeError('LOCAL_TEST_DATABASE_REQUIRED')
        suffix = uuid.uuid4().hex
        self.db = 'alpha_accounts_test_' + suffix
        self.roles = {'anon': 'anon_' + suffix, 'authenticated': 'auth_' + suffix}
        self.addCleanup(self.cleanup)
        with psycopg.connect(self.dsn, autocommit=True) as admin:
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.db)))
            for role in self.roles.values(): admin.execute(sql.SQL('CREATE ROLE {} NOLOGIN').format(sql.Identifier(role)))
        self.conn = psycopg.connect(psycopg.conninfo.make_conninfo(self.dsn, dbname=self.db), autocommit=True)
        self.conn.execute("CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY, email_confirmed_at timestamptz)")
        self.conn.execute("CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$")
        for role in self.roles.values():
            self.conn.execute(sql.SQL('GRANT USAGE ON SCHEMA auth, public TO {}').format(sql.Identifier(role)))
        source = SOURCE.read_text(encoding='utf-8')
        for role, replacement in self.roles.items(): source = re.sub(r'\b' + role + r'\b', replacement, source)
        self.conn.execute(source)
        self.a, self.b, self.unverified = [uuid.uuid4() for _ in range(3)]
        self.conn.execute('INSERT INTO auth.users VALUES (%s,now()),(%s,now()),(%s,NULL)', (self.a,self.b,self.unverified))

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
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users').fetchone()[0],3)
        self.as_user(self.a,"SELECT public.delete_my_alpha_account('EXCLUIR')")
        self.assertEqual(self.conn.execute('SELECT count(*) FROM auth.users WHERE id=%s',(self.a,)).fetchone()[0],0)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM public.profiles').fetchone()[0],1)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM public.notification_preferences').fetchone()[0],1)
        self.assertEqual(self.as_user(self.a,'SELECT * FROM public.profiles'),[])
        self.assertEqual(self.as_user(self.b,'SELECT user_id FROM public.profiles'),[(self.b,)])
        with self.assertRaises(psycopg.errors.InsufficientPrivilege): self.as_user(self.a,'INSERT INTO public.profiles(user_id,age_range) VALUES (%s,%s)',(self.a,'18-24'))

if __name__ == '__main__': unittest.main()
