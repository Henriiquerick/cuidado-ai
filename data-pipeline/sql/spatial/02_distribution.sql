-- Linear interpolation at 1 + (n - 1) * p; every occupied cell has equal weight.
WITH ordered AS (
    SELECT layer, total_events,
           ROW_NUMBER() OVER (PARTITION BY layer ORDER BY total_events, h3_cell) AS rank,
           COUNT(*) OVER (PARTITION BY layer) AS cell_count
    FROM cell_metrics
), probabilities(label, p) AS (
    VALUES ('min', 0.0), ('p25', 0.25), ('median', 0.5), ('p75', 0.75),
           ('p90', 0.9), ('p95', 0.95), ('max', 1.0)
), positions AS (
    SELECT DISTINCT layer, label, 1 + (cell_count - 1) * p AS position
    FROM ordered CROSS JOIN probabilities
), endpoints AS (
    SELECT p.layer, p.label, p.position,
           MAX(CASE WHEN o.rank = CAST(p.position AS INTEGER) THEN total_events END) AS lower_value,
           MAX(CASE WHEN o.rank = CAST(p.position AS INTEGER) + 1 THEN total_events END) AS upper_value
    FROM positions p JOIN ordered o ON o.layer = p.layer
    GROUP BY p.layer, p.label, p.position
)
SELECT layer, label,
       lower_value + (COALESCE(upper_value, lower_value) - lower_value)
           * (position - CAST(position AS INTEGER)) AS events_per_cell
FROM endpoints ORDER BY layer, position, label;
