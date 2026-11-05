-- Sprint 2.9 LOCAL REVIEW ONLY. Apply as one transaction after human approval.
-- Sprint 2.9.1 review: SECURITY DEFINER ownership inherits the migration actor.
-- Deployment gate: scripts/alpha/review_accounts_preflight.sql must confirm a
-- trusted administrative owner (expected postgres), never an application role.
-- Local tests do not emulate Supabase Auth session/Storage lifecycle. Verify
-- deployed FK/session semantics and zero owned Storage objects before release.
BEGIN;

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
  SELECT EXISTS (SELECT 1 FROM auth.users WHERE id = auth.uid() AND email_confirmed_at IS NOT NULL);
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
  IF subject IS NULL OR NOT public.alpha_verified_account() OR confirmation IS DISTINCT FROM 'EXCLUIR' THEN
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
