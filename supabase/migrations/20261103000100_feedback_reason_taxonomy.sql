-- Temporary v1/v2 compatibility; never rewrites or reclassifies existing feedback.
-- Run inside one transaction. Not yet registered for remote execution.
ALTER TABLE feedback_private.product_feedback ADD COLUMN taxonomy_version smallint;
ALTER TABLE feedback_private.product_feedback DROP CONSTRAINT product_feedback_reason_code_check;
ALTER TABLE feedback_private.product_feedback ADD CONSTRAINT product_feedback_reason_code_check
  CHECK (reason_code IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER','EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL'));
-- Fully validated: every legacy code is explicitly allowed with either helpful value.
ALTER TABLE feedback_private.product_feedback ADD CONSTRAINT feedback_reason_matches_helpful_v2
  CHECK (reason_code IS NULL OR reason_code IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER') OR
    (helpful AND reason_code IN ('EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','OTHER')) OR
    (NOT helpful AND reason_code IN ('DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL','OTHER')));
-- NULL is retained for untouched history and inserts by the restored v1 function.
ALTER TABLE feedback_private.product_feedback ADD CONSTRAINT feedback_taxonomy_version_check
  CHECK (taxonomy_version IS NULL OR
    (taxonomy_version = 1 AND (reason_code IS NULL OR reason_code IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER'))) OR
    (taxonomy_version = 2 AND (reason_code IS NULL OR
      (helpful AND reason_code IN ('EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','OTHER')) OR
      (NOT helpful AND reason_code IN ('DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL','OTHER')))));

CREATE OR REPLACE FUNCTION feedback_private.submit_feedback(payload jsonb) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  comment_text text;
  candidate text;
  taxonomy smallint;
BEGIN
  IF jsonb_typeof(payload) IS DISTINCT FROM 'object'
    OR NOT (payload ?& ARRAY['helpful','reason_code','app_version','platform','assessment_status'])
    OR (payload - ARRAY['helpful','reason_code','app_version','platform','assessment_status','comment','taxonomy_version']) <> '{}'::jsonb
    OR jsonb_typeof(payload->'helpful') IS DISTINCT FROM 'boolean'
    OR jsonb_typeof(payload->'app_version') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'platform') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'assessment_status') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'reason_code') NOT IN ('string','null')
    OR (payload ? 'comment' AND jsonb_typeof(payload->'comment') NOT IN ('string','null'))
    OR (payload->>'reason_code' IS NOT NULL AND NOT (
      payload->>'reason_code' IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER')
      OR (payload->'helpful' = 'true'::jsonb AND payload->>'reason_code' IN ('EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','OTHER'))
      OR (payload->'helpful' = 'false'::jsonb AND payload->>'reason_code' IN ('DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL','OTHER'))))
    OR (payload ? 'taxonomy_version' AND (jsonb_typeof(payload->'taxonomy_version') IS DISTINCT FROM 'number' OR payload->>'taxonomy_version' !~ '^[12]$'))
    OR payload->>'platform' NOT IN ('android','ios')
    OR payload->>'assessment_status' NOT IN ('ASSESSMENT_AVAILABLE','ASSESSMENT_PARTIAL','CELL_NOT_OBSERVED','NO_ACTIVE_SNAPSHOT','INVALID_LOCATION')
    OR char_length(payload->>'app_version') NOT BETWEEN 1 AND 32
    OR payload->>'app_version' !~ '^[0-9.-]+$' THEN
    RAISE EXCEPTION 'Invalid feedback' USING ERRCODE = '22023';
  END IF;
  IF payload ? 'taxonomy_version' THEN
    taxonomy := (payload->>'taxonomy_version')::smallint;
  ELSE
    taxonomy := CASE WHEN payload->>'reason_code' IN ('EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL') THEN 2 ELSE 1 END;
  END IF;
  IF payload->>'reason_code' IS NOT NULL AND
    ((taxonomy = 1 AND payload->>'reason_code' NOT IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER')) OR
     (taxonomy = 2 AND NOT (
       (payload->'helpful' = 'true'::jsonb AND payload->>'reason_code' IN ('EASY_TO_UNDERSTAND','GUIDANCE_USEFUL','MAP_HELPFUL','ENOUGH_DETAIL','HELPED_DECISION','OTHER')) OR
       (payload->'helpful' = 'false'::jsonb AND payload->>'reason_code' IN ('DID_NOT_UNDERSTAND','DATA_SEEMS_WRONG','WANTED_MORE_DETAIL','MAP_NOT_HELPFUL','GUIDANCE_NOT_USEFUL','OTHER'))))) THEN
    RAISE EXCEPTION 'Invalid feedback' USING ERRCODE = '22023';
  END IF;
  comment_text := nullif(regexp_replace(normalize(payload->>'comment', NFKC), '^[[:space:]]+|[[:space:]]+$', '', 'g'), '');
  candidate := comment_text;
  IF char_length(comment_text) > 500
    OR candidate ~ '[<>@]'
    OR candidate ~* '&([a-z]+|#[0-9]+|#x[0-9a-f]+);|%[0-9a-f]{2}|https?://|www\.|mailto:'
    OR candidate ~ '[-+]?[0-9]{1,3}[.,][0-9]{2,}|(\+?[0-9][[:space:]().-]*){7,}'
    OR candidate ~* '\m[0-9a-f]{12,}\M|\m[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\M'
    OR candidate ~* '\m(meu nome|me chamo|my name|sou o|sou a)\M'
    OR candidate ~* '\m(nome|name|email|e-mail|telefone|phone|whatsapp|cpf|rg|imei|imsi|device.?id|android.?id|latitude|longitude|lat|lon|h3)[[:space:]]*[:=]'
    OR replace(replace(candidate, 'Cuidado Aí', ''), 'Google Maps', '') ~ '\m[A-ZÀ-Ý][a-zà-ÿ]+([[:space:]]+(da|de|do|das|dos))?[[:space:]]+[A-ZÀ-Ý][a-zà-ÿ]+\M'
    OR regexp_replace(candidate, E'[\t\r\n]', '', 'g') ~ '[[:cntrl:]]'
    OR candidate ~ U&'[\200B-\200F\202A-\202E\2060-\206F\FEFF]' THEN
    RAISE EXCEPTION 'Invalid feedback' USING ERRCODE = '22023';
  END IF;
  INSERT INTO feedback_private.product_feedback(helpful, reason_code, app_version, platform, assessment_status, comment, taxonomy_version)
    VALUES ((payload->>'helpful')::boolean, payload->>'reason_code', payload->>'app_version',
            payload->>'platform', payload->>'assessment_status', comment_text, taxonomy);
END $$;
-- CREATE OR REPLACE preserves the existing narrow EXECUTE grant and owner.
REVOKE ALL ON FUNCTION feedback_private.submit_feedback(jsonb) FROM PUBLIC;
