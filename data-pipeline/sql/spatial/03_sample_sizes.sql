WITH totals AS (
    SELECT layer, COUNT(*) AS cells, SUM(total_events) AS events
    FROM cell_metrics GROUP BY layer
)
SELECT m.layer, t.minimum_sample_size,
       SUM(m.total_events >= t.minimum_sample_size) AS retained_cells,
       100.0 * SUM(m.total_events >= t.minimum_sample_size) / a.cells AS cells_percentage,
       SUM(CASE WHEN m.total_events >= t.minimum_sample_size THEN m.total_events ELSE 0 END) AS covered_events,
       100.0 * SUM(CASE WHEN m.total_events >= t.minimum_sample_size THEN m.total_events ELSE 0 END) / a.events AS events_percentage,
       SUM(m.total_events >= t.minimum_sample_size AND m.temporal_screen_pass) AS temporal_pass_cells,
       100.0 * SUM(CASE WHEN m.total_events >= t.minimum_sample_size AND m.temporal_screen_pass THEN m.total_events ELSE 0 END) / a.events AS temporal_events_percentage,
       SUM(m.total_events >= t.minimum_sample_size AND m.concentrated_in_few_days) AS concentrated_cells
FROM cell_metrics m JOIN totals a USING (layer) CROSS JOIN sample_thresholds t
GROUP BY m.layer, t.minimum_sample_size ORDER BY m.layer, t.minimum_sample_size;
