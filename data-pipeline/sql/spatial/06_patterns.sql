-- Internal diagnostic cohorts; no ranked locations.
-- SQL parameters :p75 and :median are obtained from 02_distribution.sql (r8_direct).
WITH cohorts AS (
    SELECT 'high_volume_low_robbery_share' AS cohort, * FROM cell_metrics
    WHERE layer = 'r8_direct' AND total_events >= :p75 AND robbery_share <= 0.25
    UNION ALL
    SELECT 'lower_volume_high_robbery_share', * FROM cell_metrics
    WHERE layer = 'r8_direct' AND total_events < :median AND robbery_share >= 0.75
)
SELECT cohort, COUNT(*) AS cells, COALESCE(SUM(total_events), 0) AS events,
       MIN(total_events) AS min_events, MAX(total_events) AS max_events,
       1.0 * SUM(phone_robbery_events) / SUM(total_events) AS pooled_robbery_share,
       SUM(temporal_screen_pass) AS temporal_pass_cells,
       SUM(total_events < 10) AS cells_below_10
FROM cohorts GROUP BY cohort ORDER BY cohort;
