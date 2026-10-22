-- Apply once, in a transaction, after the Sprint 2.1 migrations.
-- No snapshot content or existing migration is changed.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'cuidado_ai_risk_reader') THEN
    CREATE ROLE cuidado_ai_risk_reader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
      NOINHERIT NOREPLICATION NOBYPASSRLS;
  END IF;
  IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'cuidado_ai_risk_reader'
             AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolinherit OR rolreplication OR rolbypassrls))
     OR EXISTS (SELECT FROM pg_catalog.pg_auth_members
                WHERE member = (SELECT oid FROM pg_catalog.pg_roles WHERE rolname = 'cuidado_ai_risk_reader')) THEN
    RAISE EXCEPTION 'Existing risk reader has incompatible privileges';
  END IF;
END $$;

CREATE SCHEMA risk_query;
REVOKE ALL ON SCHEMA risk_query FROM PUBLIC;
GRANT USAGE ON SCHEMA risk_query TO cuidado_ai_risk_reader;

-- One MVCC statement distinguishes no active snapshot from an unobserved cell.
-- Fixed projection, no dynamic SQL, no caller-supplied snapshot identifier.
-- SECURITY DEFINER crosses private RLS only through this narrowly scoped function.
CREATE FUNCTION risk_query.lookup_active_cell(target_cell text)
RETURNS TABLE (
  snapshot_id text, serving_contract_version text, reasons_version text,
  reference_start date, reference_end date, model_version text, data_version text,
  h3_cell text, overall_index double precision, overall_confidence text,
  theft_index double precision, theft_confidence text,
  robbery_index double precision, robbery_confidence text, reasons jsonb
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
  SELECT s.snapshot_id, s.contract_version, s.reasons_version,
         s.reference_start, s.reference_end, s.model_version, s.data_version,
         a.h3_cell, a.overall_index, a.overall_confidence,
         a.theft_index, a.theft_confidence, a.robbery_index, a.robbery_confidence, a.reasons
    FROM risk_private.risk_snapshots AS s
    LEFT JOIN risk_private.risk_cell_assessments AS a
      ON a.snapshot_id = s.snapshot_id AND a.h3_cell = target_cell
   WHERE s.is_active AND s.is_complete AND target_cell ~ '^88[0-9a-f]{13}$';
$$;

REVOKE ALL ON FUNCTION risk_query.lookup_active_cell(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION risk_query.lookup_active_cell(text) TO cuidado_ai_risk_reader;
REVOKE ALL ON SCHEMA risk_private FROM cuidado_ai_risk_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA risk_private FROM cuidado_ai_risk_reader;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA risk_private FROM cuidado_ai_risk_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA risk_query REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER ROLE cuidado_ai_risk_reader SET default_transaction_read_only = on;

COMMENT ON FUNCTION risk_query.lookup_active_cell(text) IS
  'Internal read-only lookup. Zero rows: no active snapshot. NULL h3_cell: unobserved cell. Not a public API.';
