-- Risk Serving v1 storage. PostgreSQL 14+, no Supabase or H3 extension required.
-- Apply as the dedicated database/migration owner, never as a mobile role.
CREATE SCHEMA risk_private;
REVOKE ALL ON SCHEMA risk_private FROM PUBLIC;

CREATE FUNCTION risk_private.valid_reasons_v1(value jsonb, overall_available boolean,
                                             theft_available boolean, robbery_available boolean)
RETURNS boolean LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
  SELECT coalesce(
    jsonb_typeof(value) = 'object'
    AND value ?& ARRAY['overall', 'theft', 'robbery']
    AND value - 'overall' - 'theft' - 'robbery' = '{}'::jsonb
    AND CASE WHEN overall_available
      THEN value->'overall' IN ('[]'::jsonb, '["HIGH_HISTORICAL_CONCENTRATION"]'::jsonb)
      ELSE value->'overall' = '["LIMITED_SAMPLE"]'::jsonb END
    AND CASE WHEN theft_available
      THEN value->'theft' IN ('[]'::jsonb, '["RECENT_THEFT_CONCENTRATION"]'::jsonb)
      ELSE value->'theft' = '["INSUFFICIENT_CATEGORY_SUPPORT"]'::jsonb END
    AND CASE WHEN robbery_available
      THEN value->'robbery' IN ('[]'::jsonb, '["RECENT_ROBBERY_CONCENTRATION"]'::jsonb)
      ELSE value->'robbery' = '["INSUFFICIENT_CATEGORY_SUPPORT"]'::jsonb END,
    false);
$$;

CREATE TABLE risk_private.risk_snapshots (
  snapshot_id text PRIMARY KEY CHECK (snapshot_id ~ '^[0-9a-f]{64}$'),
  contract_version text NOT NULL CHECK (contract_version = '1.0.0'),
  reasons_version text NOT NULL CHECK (reasons_version = '1.0.0'),
  model_version text NOT NULL CHECK (model_version ~ '^risk-serving-model-[0-9]+\.[0-9]+\.[0-9]+\+[0-9a-f]{64}$'),
  data_version text NOT NULL CHECK (data_version ~ '^sha256:[0-9a-f]{64}$'),
  generated_at timestamptz NOT NULL CHECK (isfinite(generated_at) AND date_trunc('second', generated_at) = generated_at),
  reference_start date NOT NULL CHECK (isfinite(reference_start)),
  reference_end date NOT NULL CHECK (isfinite(reference_end)),
  is_active boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT transaction_timestamp(),
  -- Load-integrity metadata; not new model fields or public API properties.
  expected_cell_count integer NOT NULL CHECK (expected_cell_count > 0),
  expected_sample_size bigint NOT NULL CHECK (expected_sample_size > 0),
  content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
  parquet_sha256 text NOT NULL CHECK (parquet_sha256 ~ '^[0-9a-f]{64}$'),
  is_complete boolean NOT NULL DEFAULT false,
  CHECK (reference_start <= reference_end),
  CHECK (generated_at >= (reference_end + 1)::timestamp AT TIME ZONE INTERVAL '-03:00'),
  CHECK (NOT is_active OR is_complete)
);

CREATE UNIQUE INDEX risk_snapshots_one_active
  ON risk_private.risk_snapshots ((true)) WHERE is_active;

CREATE TABLE risk_private.risk_cell_assessments (
  snapshot_id text NOT NULL REFERENCES risk_private.risk_snapshots(snapshot_id) ON DELETE RESTRICT,
  h3_cell text NOT NULL CHECK (h3_cell ~ '^88[0-9a-f]{13}$'),
  h3_resolution smallint NOT NULL CHECK (h3_resolution = 8),
  overall_index double precision CHECK (overall_index BETWEEN 0 AND 100),
  overall_confidence text NOT NULL CHECK (overall_confidence IN ('LOW', 'MEDIUM')),
  theft_index double precision CHECK (theft_index BETWEEN 0 AND 100),
  theft_confidence text NOT NULL CHECK (theft_confidence IN ('LOW', 'MEDIUM')),
  robbery_index double precision CHECK (robbery_index BETWEEN 0 AND 100),
  robbery_confidence text NOT NULL CHECK (robbery_confidence IN ('LOW', 'MEDIUM')),
  sample_size bigint NOT NULL CHECK (sample_size > 0),
  active_days integer NOT NULL CHECK (active_days > 0 AND active_days <= sample_size),
  active_months integer NOT NULL CHECK (active_months > 0 AND active_months <= active_days),
  reasons jsonb NOT NULL,
  PRIMARY KEY (snapshot_id, h3_cell),
  CHECK ((overall_confidence = 'LOW' AND overall_index IS NULL)
      OR (overall_confidence = 'MEDIUM' AND overall_index IS NOT NULL)),
  CHECK ((theft_confidence = 'LOW' AND theft_index IS NULL)
      OR (theft_confidence = 'MEDIUM' AND theft_index IS NOT NULL)),
  CHECK ((robbery_confidence = 'LOW' AND robbery_index IS NULL)
      OR (robbery_confidence = 'MEDIUM' AND robbery_index IS NOT NULL)),
  CHECK (risk_private.valid_reasons_v1(reasons, overall_index IS NOT NULL,
                                      theft_index IS NOT NULL, robbery_index IS NOT NULL))
);

ALTER TABLE risk_private.risk_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE risk_private.risk_cell_assessments ENABLE ROW LEVEL SECURITY;
-- No policies: ordinary roles are denied. Offline operations use the owner.
REVOKE ALL ON ALL TABLES IN SCHEMA risk_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA risk_private FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA risk_private REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA risk_private REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
