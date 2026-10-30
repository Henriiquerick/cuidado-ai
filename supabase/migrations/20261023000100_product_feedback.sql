-- Independent product feedback; no relation to cells, snapshots or events.
CREATE ROLE cuidado_ai_feedback_writer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
  NOINHERIT NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA feedback_private;
REVOKE ALL ON SCHEMA feedback_private FROM PUBLIC;
CREATE TABLE feedback_private.product_feedback (
  feedback_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  helpful boolean NOT NULL,
  reason_code text CHECK (reason_code IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER')),
  app_version text NOT NULL CHECK (length(app_version) BETWEEN 1 AND 32 AND app_version ~ '^[0-9.-]+$'),
  platform text NOT NULL CHECK (platform IN ('android','ios')),
  assessment_status text NOT NULL CHECK (assessment_status IN ('ASSESSMENT_AVAILABLE','ASSESSMENT_PARTIAL','CELL_NOT_OBSERVED','NO_ACTIVE_SNAPSHOT','INVALID_LOCATION'))
);
ALTER TABLE feedback_private.product_feedback ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON feedback_private.product_feedback FROM PUBLIC;
CREATE FUNCTION feedback_private.submit_feedback(payload jsonb) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
  IF jsonb_typeof(payload) <> 'object' OR jsonb_typeof(payload->'helpful') <> 'boolean'
    OR NOT (payload ?& ARRAY['helpful','reason_code','app_version','platform','assessment_status'])
    OR (payload - ARRAY['helpful','reason_code','app_version','platform','assessment_status']) <> '{}'::jsonb
    OR jsonb_typeof(payload->'app_version') <> 'string'
    OR jsonb_typeof(payload->'platform') <> 'string'
    OR jsonb_typeof(payload->'assessment_status') <> 'string'
    OR jsonb_typeof(payload->'reason_code') NOT IN ('string','null') THEN
    RAISE EXCEPTION 'Invalid feedback';
  END IF;
  INSERT INTO feedback_private.product_feedback(helpful, reason_code, app_version, platform, assessment_status)
    VALUES ((payload->>'helpful')::boolean, payload->>'reason_code', payload->>'app_version',
            payload->>'platform', payload->>'assessment_status');
END $$;
REVOKE ALL ON FUNCTION feedback_private.submit_feedback(jsonb) FROM PUBLIC;
GRANT USAGE ON SCHEMA feedback_private TO cuidado_ai_feedback_writer;
GRANT EXECUTE ON FUNCTION feedback_private.submit_feedback(jsonb) TO cuidado_ai_feedback_writer;
ALTER DEFAULT PRIVILEGES IN SCHEMA feedback_private REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
