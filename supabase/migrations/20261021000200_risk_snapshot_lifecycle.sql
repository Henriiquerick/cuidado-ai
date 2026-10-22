-- Integrity/lifecycle operations are SECURITY INVOKER and private.
CREATE FUNCTION risk_private.assert_snapshot_counts(target_id text)
RETURNS void LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE snapshot risk_private.risk_snapshots; actual_count bigint; actual_sample numeric;
BEGIN
  SELECT * INTO STRICT snapshot FROM risk_private.risk_snapshots WHERE snapshot_id = target_id;
  SELECT count(*), coalesce(sum(sample_size), 0) INTO actual_count, actual_sample
    FROM risk_private.risk_cell_assessments WHERE snapshot_id = target_id;
  IF actual_count <> snapshot.expected_cell_count OR actual_sample <> snapshot.expected_sample_size THEN
    RAISE EXCEPTION 'Snapshot count reconciliation failed' USING ERRCODE = '23514';
  END IF;
END;
$$;

CREATE FUNCTION risk_private.guard_snapshot()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Snapshots cannot be deleted by the ingestion lifecycle' USING ERRCODE = '23514';
  ELSIF TG_OP = 'INSERT' THEN
    IF NEW.is_active OR NEW.is_complete THEN
      RAISE EXCEPTION 'New snapshots must start inactive and incomplete' USING ERRCODE = '23514';
    END IF;
  ELSE
    IF (to_jsonb(NEW) - 'is_active' - 'is_complete') IS DISTINCT FROM
       (to_jsonb(OLD) - 'is_active' - 'is_complete') THEN
      RAISE EXCEPTION 'Snapshot identity, versions and content metadata are immutable' USING ERRCODE = '23514';
    END IF;
    IF OLD.is_complete AND NOT NEW.is_complete THEN
      RAISE EXCEPTION 'Completed snapshots cannot be reopened' USING ERRCODE = '23514';
    END IF;
    IF NEW.is_complete THEN PERFORM risk_private.assert_snapshot_counts(OLD.snapshot_id); END IF;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER risk_snapshot_guard BEFORE INSERT OR UPDATE OR DELETE
  ON risk_private.risk_snapshots FOR EACH ROW EXECUTE FUNCTION risk_private.guard_snapshot();

CREATE FUNCTION risk_private.guard_assessment()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE snapshot risk_private.risk_snapshots; months integer;
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'Assessment content is immutable' USING ERRCODE = '23514';
  END IF;
  SELECT * INTO snapshot FROM risk_private.risk_snapshots WHERE snapshot_id = NEW.snapshot_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Snapshot does not exist' USING ERRCODE = '23503'; END IF;
  IF snapshot.is_complete THEN
    RAISE EXCEPTION 'Completed snapshots cannot accept assessments' USING ERRCODE = '23514';
  END IF;
  months := (extract(year FROM snapshot.reference_end)::integer - extract(year FROM snapshot.reference_start)::integer) * 12
            + extract(month FROM snapshot.reference_end)::integer - extract(month FROM snapshot.reference_start)::integer + 1;
  IF NEW.active_days > snapshot.reference_end - snapshot.reference_start + 1 OR NEW.active_months > months THEN
    RAISE EXCEPTION 'Activity exceeds the reference period' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER risk_assessment_guard BEFORE INSERT OR UPDATE OR DELETE
  ON risk_private.risk_cell_assessments FOR EACH ROW EXECUTE FUNCTION risk_private.guard_assessment();

CREATE FUNCTION risk_private.check_completed_snapshot()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF NOT (SELECT is_complete FROM risk_private.risk_snapshots WHERE snapshot_id = NEW.snapshot_id) THEN
    RAISE EXCEPTION 'Cannot commit an incomplete snapshot' USING ERRCODE = '23514';
  END IF;
  PERFORM risk_private.assert_snapshot_counts(NEW.snapshot_id);
  RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER risk_snapshot_complete_at_commit
  AFTER INSERT OR UPDATE ON risk_private.risk_snapshots DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION risk_private.check_completed_snapshot();

CREATE FUNCTION risk_private.finish_snapshot(target_id text)
RETURNS void LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  PERFORM 1 FROM risk_private.risk_snapshots WHERE snapshot_id = target_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Snapshot does not exist' USING ERRCODE = '23503'; END IF;
  PERFORM risk_private.assert_snapshot_counts(target_id);
  UPDATE risk_private.risk_snapshots SET is_complete = true WHERE snapshot_id = target_id;
END;
$$;

CREATE FUNCTION risk_private.activate_snapshot(target_id text)
RETURNS text LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  -- Serialize every activation, including the initial state with no active row.
  PERFORM pg_advisory_xact_lock(214021, 2);
  PERFORM 1 FROM risk_private.risk_snapshots WHERE snapshot_id = target_id AND is_complete FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Snapshot missing or incomplete' USING ERRCODE = '23514'; END IF;
  PERFORM risk_private.assert_snapshot_counts(target_id);
  UPDATE risk_private.risk_snapshots SET is_active = false WHERE is_active AND snapshot_id <> target_id;
  UPDATE risk_private.risk_snapshots SET is_active = true WHERE snapshot_id = target_id AND NOT is_active;
  RETURN target_id;
END;
$$;

CREATE FUNCTION risk_private.reject_truncate()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  RAISE EXCEPTION 'Snapshot retention forbids TRUNCATE' USING ERRCODE = '23514';
END;
$$;
CREATE TRIGGER risk_snapshots_no_truncate BEFORE TRUNCATE ON risk_private.risk_snapshots
  FOR EACH STATEMENT EXECUTE FUNCTION risk_private.reject_truncate();
CREATE TRIGGER risk_assessments_no_truncate BEFORE TRUNCATE ON risk_private.risk_cell_assessments
  FOR EACH STATEMENT EXECUTE FUNCTION risk_private.reject_truncate();

CREATE VIEW risk_private.active_risk_cell_assessments WITH (security_barrier = true) AS
  SELECT s.snapshot_id, s.contract_version, s.model_version, s.data_version, s.reasons_version,
         s.generated_at, s.reference_start, s.reference_end,
         a.h3_cell, a.h3_resolution, a.overall_index, a.overall_confidence,
         a.theft_index, a.theft_confidence, a.robbery_index, a.robbery_confidence,
         a.sample_size, a.active_days, a.active_months, a.reasons
    FROM risk_private.risk_snapshots AS s
    JOIN risk_private.risk_cell_assessments AS a USING (snapshot_id)
   WHERE s.is_active AND s.is_complete;

REVOKE ALL ON ALL TABLES IN SCHEMA risk_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA risk_private FROM PUBLIC;
-- Supabase roles may not exist on plain PostgreSQL. Explicitly remove any
-- inherited default grants on these new objects when those roles do exist.
DO $$
DECLARE role_name text;
BEGIN
  FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
      EXECUTE format('REVOKE ALL ON SCHEMA risk_private FROM %I', role_name);
      EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA risk_private FROM %I', role_name);
      EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA risk_private FROM %I', role_name);
    END IF;
  END LOOP;
END;
$$;
