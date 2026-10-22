-- True logical r9 -> r8 parent, not the direct r8 bin from the coordinate.
WITH relations AS (
    SELECT h3_r9, MIN(parent_r8) AS parent_r8
    FROM eligible_events GROUP BY h3_r9
), decisions AS (
    SELECT t.minimum_sample_size, d.h3_cell, d.total_events,
           CASE WHEN d.total_events >= t.minimum_sample_size THEN 'r9'
                WHEN p.total_events >= t.minimum_sample_size THEN 'parent_r8'
                ELSE 'insufficient_support' END AS count_only_choice,
           CASE WHEN d.total_events >= t.minimum_sample_size AND d.temporal_screen_pass THEN 'r9'
                WHEN p.total_events >= t.minimum_sample_size AND p.temporal_screen_pass THEN 'parent_r8'
                ELSE 'insufficient_support' END AS temporal_choice
    FROM cell_metrics d JOIN relations r ON r.h3_r9 = d.h3_cell
    JOIN cell_metrics p ON p.layer = 'r8_parent' AND p.h3_cell = r.parent_r8
    CROSS JOIN sample_thresholds t WHERE d.layer = 'r9_detail'
), scenarios AS (
    SELECT minimum_sample_size, h3_cell, total_events, 'count_only' AS scenario, count_only_choice AS choice FROM decisions
    UNION ALL
    SELECT minimum_sample_size, h3_cell, total_events, 'with_temporal_screen', temporal_choice FROM decisions
)
SELECT minimum_sample_size, scenario, choice, COUNT(*) AS r9_cells,
       SUM(total_events) AS events
FROM scenarios GROUP BY minimum_sample_size, scenario, choice
ORDER BY minimum_sample_size, scenario, choice;
