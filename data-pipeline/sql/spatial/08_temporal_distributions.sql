WITH metrics AS (
    SELECT 'active_days' AS metric, h3_cell, active_days AS value FROM cell_metrics WHERE layer='r8_direct'
    UNION ALL SELECT 'active_months', h3_cell, active_months FROM cell_metrics WHERE layer='r8_direct'
    UNION ALL SELECT 'events_per_active_day', h3_cell, events_per_active_day FROM cell_metrics WHERE layer='r8_direct'
    UNION ALL SELECT 'max_events_single_day', h3_cell, max_events_single_day FROM cell_metrics WHERE layer='r8_direct'
    UNION ALL SELECT 'max_day_share', h3_cell, max_day_share FROM cell_metrics WHERE layer='r8_direct'
    UNION ALL SELECT 'top3_day_share', h3_cell, top3_day_share FROM cell_metrics WHERE layer='r8_direct'
), ordered AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY metric ORDER BY value, h3_cell) AS rank,
              COUNT(*) OVER (PARTITION BY metric) AS cells FROM metrics
), probabilities(label,p) AS (VALUES ('min',0.0),('median',0.5),('p90',0.9),('max',1.0)),
positions AS (
    SELECT DISTINCT metric,label,1+(cells-1)*p AS position FROM ordered CROSS JOIN probabilities
), endpoints AS (
    SELECT p.metric,p.label,p.position,
           MAX(CASE WHEN rank=CAST(position AS INTEGER) THEN value END) AS lower_value,
           MAX(CASE WHEN rank=CAST(position AS INTEGER)+1 THEN value END) AS upper_value
    FROM positions p JOIN ordered o ON o.metric=p.metric GROUP BY p.metric,p.label,p.position
)
SELECT metric,label,lower_value+(COALESCE(upper_value,lower_value)-lower_value)*(position-CAST(position AS INTEGER)) AS value
FROM endpoints ORDER BY metric,position,label;
