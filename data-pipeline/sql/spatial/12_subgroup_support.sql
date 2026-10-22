SELECT m.layer, t.minimum_sample_size,
       SUM(m.total_events >= t.minimum_sample_size AND m.exact_time_events < t.minimum_sample_size) AS exact_below_threshold,
       SUM(m.total_events >= t.minimum_sample_size AND m.vehicle_context_events < t.minimum_sample_size) AS vehicle_below_threshold,
       SUM(m.total_events >= t.minimum_sample_size AND m.phone_theft_events < t.minimum_sample_size) AS theft_below_threshold,
       SUM(m.total_events >= t.minimum_sample_size AND m.phone_robbery_events < t.minimum_sample_size) AS robbery_below_threshold
FROM cell_metrics m CROSS JOIN sample_thresholds t
GROUP BY m.layer,t.minimum_sample_size ORDER BY m.layer,t.minimum_sample_size;
