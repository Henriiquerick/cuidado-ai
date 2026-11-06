-- Sprint 2.9.2: read-only metadata review, NOT executed remotely in this sprint.
-- Run only after separate approval, before/after applying the account migration.
-- No email, token, user ID or credential values are returned.
BEGIN TRANSACTION READ ONLY;
SELECT current_user AS migration_actor,
       has_table_privilege(current_user, 'auth.users', 'SELECT') AS can_read_auth,
       has_table_privilege(current_user, 'auth.users', 'DELETE') AS can_delete_auth;
SELECT n.nspname, p.proname, pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef, p.proconfig, p.proacl
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE (n.nspname='public' AND p.proname IN
 ('alpha_verified_account','alpha_touch_updated_at','delete_my_alpha_account'))
 OR (n.nspname='alpha_private' AND p.proname IN
 ('before_user_created','bind_created_account','normalize_enrollment'));
SELECT tablename, policyname, roles, cmd, qual, with_check FROM pg_policies
WHERE (schemaname='public' AND tablename IN ('profiles','notification_preferences'))
 OR (schemaname='alpha_private' AND tablename='enrollments');
SELECT n.nspname, c.relname, c.relrowsecurity, c.relacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE (n.nspname='public' AND c.relname IN ('profiles','notification_preferences'))
 OR (n.nspname='alpha_private' AND c.relname='enrollments');
SELECT nspname, nspacl FROM pg_namespace WHERE nspname='alpha_private';
SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger
WHERE tgrelid='auth.users'::regclass AND tgname='alpha_bind_created_account';
SELECT conrelid::regclass AS child, confrelid::regclass AS parent,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint WHERE contype='f' AND
 (confrelid='auth.users'::regclass OR confrelid=to_regclass('auth.sessions'));
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns WHERE table_schema='storage'
AND table_name IN ('objects','buckets') AND column_name IN ('owner','owner_id');
ROLLBACK;
