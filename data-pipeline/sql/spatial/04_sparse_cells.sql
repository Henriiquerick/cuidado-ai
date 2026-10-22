WITH cutoffs(value) AS (VALUES (5), (10), (20), (30), (50))
SELECT m.layer, c.value AS strictly_below,
       SUM(total_events < c.value) AS cells,
       100.0 * SUM(total_events < c.value) / COUNT(*) AS cells_percentage,
       SUM(CASE WHEN total_events < c.value THEN total_events ELSE 0 END) AS events,
       100.0 * SUM(CASE WHEN total_events < c.value THEN total_events ELSE 0 END) / SUM(total_events) AS events_percentage
FROM cell_metrics m CROSS JOIN cutoffs c
GROUP BY m.layer, c.value ORDER BY m.layer, c.value;
