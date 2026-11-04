-- Optional product text only; no change to the risk snapshot or runtime grants.
ALTER TABLE feedback_private.product_feedback ADD COLUMN comment text;
ALTER TABLE feedback_private.product_feedback ADD CONSTRAINT feedback_comment_length
  CHECK (comment IS NULL OR (char_length(comment) BETWEEN 1 AND 500 AND comment = btrim(comment, E' \t\r\n')));

CREATE OR REPLACE FUNCTION feedback_private.submit_feedback(payload jsonb) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
  comment_text text;
  candidate text;
BEGIN
  IF jsonb_typeof(payload) IS DISTINCT FROM 'object'
    OR NOT (payload ?& ARRAY['helpful','reason_code','app_version','platform','assessment_status'])
    OR (payload - ARRAY['helpful','reason_code','app_version','platform','assessment_status','comment']) <> '{}'::jsonb
    OR jsonb_typeof(payload->'helpful') IS DISTINCT FROM 'boolean'
    OR jsonb_typeof(payload->'app_version') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'platform') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'assessment_status') IS DISTINCT FROM 'string'
    OR jsonb_typeof(payload->'reason_code') NOT IN ('string','null')
    OR (payload ? 'comment' AND jsonb_typeof(payload->'comment') NOT IN ('string','null'))
    OR (payload->>'reason_code' IS NOT NULL AND payload->>'reason_code' NOT IN ('NOT_UNDERSTOOD','INCORRECT_DATA','MORE_DETAILS','MAP_UNHELPFUL','USEFUL','OTHER'))
    OR payload->>'platform' NOT IN ('android','ios')
    OR payload->>'assessment_status' NOT IN ('ASSESSMENT_AVAILABLE','ASSESSMENT_PARTIAL','CELL_NOT_OBSERVED','NO_ACTIVE_SNAPSHOT','INVALID_LOCATION')
    OR char_length(payload->>'app_version') NOT BETWEEN 1 AND 32
    OR payload->>'app_version' !~ '^[0-9.-]+$' THEN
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
  INSERT INTO feedback_private.product_feedback(helpful, reason_code, app_version, platform, assessment_status, comment)
    VALUES ((payload->>'helpful')::boolean, payload->>'reason_code', payload->>'app_version',
            payload->>'platform', payload->>'assessment_status', comment_text);
END $$;
-- CREATE OR REPLACE preserves the existing narrow EXECUTE grant and owner.
REVOKE ALL ON FUNCTION feedback_private.submit_feedback(jsonb) FROM PUBLIC;
