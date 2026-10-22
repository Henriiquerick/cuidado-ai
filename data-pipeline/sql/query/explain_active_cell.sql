-- Administrative diagnostic only. :h3_cell is a bound text parameter supplied
-- by the SQL client (psql: use :'h3_cell'). Never expose this SQL to consumers.
-- Explain the same JOIN as the fixed SECURITY DEFINER projection; EXPLAIN of
-- only the function shows Function Scan and hides its internal execution plan.
EXPLAIN (ANALYZE, BUFFERS)
SELECT s.snapshot_id, s.contract_version, s.reasons_version,
       s.reference_start, s.reference_end, s.model_version, s.data_version,
       a.h3_cell, a.overall_index, a.overall_confidence,
       a.theft_index, a.theft_confidence, a.robbery_index, a.robbery_confidence, a.reasons
FROM risk_private.risk_snapshots AS s
LEFT JOIN risk_private.risk_cell_assessments AS a
  ON a.snapshot_id = s.snapshot_id AND a.h3_cell = :'h3_cell'
WHERE s.is_active AND s.is_complete AND :'h3_cell' ~ '^88[0-9a-f]{13}$';

-- After a significant load, if statistics are stale, the administrator may run:
-- ANALYZE risk_private.risk_snapshots;
-- ANALYZE risk_private.risk_cell_assessments;
