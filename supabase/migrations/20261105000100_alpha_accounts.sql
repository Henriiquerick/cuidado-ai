-- Sprint 2.9 LOCAL REVIEW ONLY. Apply as one transaction after human approval.
-- Sprint 2.9.1 review: SECURITY DEFINER ownership inherits the migration actor.
-- Deployment gate: scripts/alpha/review_accounts_preflight.sql must confirm a
-- trusted administrative owner (expected postgres), never an application role.
-- Local tests do not emulate Supabase Auth session/Storage lifecycle. Verify
-- deployed FK/session semantics and zero owned Storage objects before release.
BEGIN;

-- Sprint 2.9.2 candidate. No invitations are seeded in Git or the mobile bundle.
-- Keep this schema OUT of Supabase's exposed schemas.
CREATE SCHEMA alpha_private;
REVOKE ALL ON SCHEMA alpha_private FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA alpha_private TO supabase_auth_admin;

CREATE TABLE alpha_private.enrollments (
  slot smallint PRIMARY KEY CHECK (slot BETWEEN 1 AND 5),
  email_normalized text NOT NULL UNIQUE CHECK (
    length(email_normalized) BETWEEN 3 AND 254
    AND email_normalized = lower(btrim(email_normalized))
    AND email_normalized ~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
  ),
  enabled boolean NOT NULL DEFAULT true,
  user_id uuid UNIQUE REFERENCES auth.users(id) ON DELETE SET NULL
);
ALTER TABLE alpha_private.enrollments ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON alpha_private.enrollments FROM PUBLIC, anon, authenticated, service_role, supabase_auth_admin;
GRANT SELECT ON alpha_private.enrollments TO supabase_auth_admin;
CREATE POLICY enrollment_auth_lookup ON alpha_private.enrollments
FOR SELECT TO supabase_auth_admin USING (true);

CREATE FUNCTION alpha_private.normalize_enrollment() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  NEW.email_normalized = lower(btrim(NEW.email_normalized));
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION alpha_private.normalize_enrollment() FROM PUBLIC, anon, authenticated, service_role, supabase_auth_admin;
CREATE TRIGGER enrollment_normalized BEFORE INSERT OR UPDATE ON alpha_private.enrollments
FOR EACH ROW EXECUTE FUNCTION alpha_private.normalize_enrollment();

-- Supabase invokes this before inserting auth.users, for password and OAuth.
-- No client-supplied metadata/slot can authorize enrollment. Errors deny signup.
CREATE FUNCTION alpha_private.before_user_created(event jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  denied jsonb := '{"error":{"http_code":403,"message":"ALPHA_ENROLLMENT_UNAVAILABLE"}}'::jsonb;
  email_value text;
BEGIN
  IF jsonb_typeof(event -> 'user') IS DISTINCT FROM 'object'
     OR jsonb_typeof(event #> '{user,email}') IS DISTINCT FROM 'string'
     OR event #>> '{user,app_metadata,provider}' IS NULL
     OR event #>> '{user,app_metadata,provider}' NOT IN ('email','google')
     OR jsonb_typeof(event #> '{user,is_anonymous}') IS DISTINCT FROM 'boolean'
     OR event #>> '{user,is_anonymous}' IS DISTINCT FROM 'false' THEN
    RETURN denied;
  END IF;
  email_value := lower(btrim(event #>> '{user,email}'));
  IF EXISTS (SELECT 1 FROM alpha_private.enrollments
             WHERE enabled AND user_id IS NULL AND email_normalized = email_value) THEN
    RETURN '{}'::jsonb;
  END IF;
  RETURN denied;
END;
$$;
REVOKE ALL ON FUNCTION alpha_private.before_user_created(jsonb) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION alpha_private.before_user_created(jsonb) TO supabase_auth_admin;

-- Atomic UUID binding closes concurrent signup and missing-hook configuration
-- gaps. Existing users are NOT enrolled automatically: an admin must review and
-- bind the matching invitation explicitly before they can access account data.
CREATE FUNCTION alpha_private.bind_created_account() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  UPDATE alpha_private.enrollments SET user_id = NEW.id
  WHERE enabled AND user_id IS NULL AND email_normalized = lower(btrim(NEW.email));
  IF NOT FOUND THEN
    RAISE EXCEPTION 'ALPHA_ENROLLMENT_UNAVAILABLE' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION alpha_private.bind_created_account() FROM PUBLIC, anon, authenticated, service_role, supabase_auth_admin;
CREATE TRIGGER alpha_bind_created_account AFTER INSERT ON auth.users
FOR EACH ROW EXECUTE FUNCTION alpha_private.bind_created_account();

CREATE TABLE public.profiles (
  user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  age_range text NOT NULL CHECK (age_range IN ('18-24','25-34','35-44','45-54','55-64','65+')),
  cep_prefix text CHECK (cep_prefix ~ '^[0-9]{3}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.notification_preferences (
  user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  monitoring_enabled boolean NOT NULL DEFAULT false,
  notifications_enabled boolean NOT NULL DEFAULT false,
  high_enabled boolean NOT NULL DEFAULT true,
  very_high_enabled boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE FUNCTION public.alpha_verified_account() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT EXISTS (
    SELECT 1 FROM auth.users u JOIN alpha_private.enrollments e ON e.user_id = u.id
    WHERE u.id = auth.uid() AND u.email_confirmed_at IS NOT NULL AND e.enabled
      AND e.email_normalized = lower(btrim(u.email))
  );
$$;
REVOKE ALL ON FUNCTION public.alpha_verified_account() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.alpha_verified_account() TO authenticated;

CREATE FUNCTION public.alpha_touch_updated_at() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.alpha_touch_updated_at() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER profiles_updated BEFORE UPDATE ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.alpha_touch_updated_at();
CREATE TRIGGER notification_preferences_updated BEFORE UPDATE ON public.notification_preferences
FOR EACH ROW EXECUTE FUNCTION public.alpha_touch_updated_at();

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notification_preferences ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.profiles, public.notification_preferences FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.profiles, public.notification_preferences TO authenticated;
GRANT INSERT (user_id, age_range, cep_prefix), UPDATE (age_range, cep_prefix) ON public.profiles TO authenticated;
GRANT INSERT (user_id, monitoring_enabled, notifications_enabled, high_enabled, very_high_enabled),
 UPDATE (monitoring_enabled, notifications_enabled, high_enabled, very_high_enabled)
 ON public.notification_preferences TO authenticated;

CREATE POLICY profiles_read ON public.profiles FOR SELECT TO authenticated
USING (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));
CREATE POLICY profiles_create ON public.profiles FOR INSERT TO authenticated
WITH CHECK (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));
CREATE POLICY profiles_update ON public.profiles FOR UPDATE TO authenticated
USING (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()))
WITH CHECK (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));
CREATE POLICY preferences_read ON public.notification_preferences FOR SELECT TO authenticated
USING (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));
CREATE POLICY preferences_create ON public.notification_preferences FOR INSERT TO authenticated
WITH CHECK (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));
CREATE POLICY preferences_update ON public.notification_preferences FOR UPDATE TO authenticated
USING (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()))
WITH CHECK (user_id = (SELECT auth.uid()) AND (SELECT public.alpha_verified_account()));

-- Narrow self-service lifecycle. No client-selected UUID or administrative key.
-- Existing signed JWTs lose profile access immediately through alpha_verified_account.
CREATE FUNCTION public.delete_my_alpha_account(confirmation text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE subject uuid := auth.uid();
BEGIN
  -- Revoking an invitation denies profile/preferences, but must not strand a
  -- confirmed account's self-deletion. Identity still comes exclusively from JWT.
  IF subject IS NULL OR confirmation IS DISTINCT FROM 'EXCLUIR'
     OR NOT EXISTS (SELECT 1 FROM auth.users WHERE id = subject AND email_confirmed_at IS NOT NULL) THEN
    RAISE EXCEPTION 'ACCOUNT_DELETION_NOT_CONFIRMED' USING ERRCODE = '42501';
  END IF;
  DELETE FROM auth.users WHERE id = subject;
END;
$$;
REVOKE ALL ON FUNCTION public.delete_my_alpha_account(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.delete_my_alpha_account(text) TO authenticated;
COMMENT ON FUNCTION public.delete_my_alpha_account(text) IS
  'Alpha self deletion; profile/preferences cascade. Feedback and risk data remain anonymous and untouched. Review before deployment.';
COMMIT;
