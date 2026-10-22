CREATE VIEW daily_counts AS
SELECT layer, h3_cell, occurrence_date, COUNT(*) AS day_events
FROM event_cells GROUP BY layer, h3_cell, occurrence_date;

CREATE VIEW ranked_days AS
SELECT *, ROW_NUMBER() OVER (
    PARTITION BY layer, h3_cell ORDER BY day_events DESC, occurrence_date
) AS day_rank FROM daily_counts;

CREATE TABLE cell_metrics AS
WITH totals AS (
    SELECT layer, h3_cell, COUNT(*) AS total_events,
           SUM(crime_category = 'phone_theft') AS phone_theft_events,
           SUM(crime_category = 'phone_robbery') AS phone_robbery_events,
           SUM(time_precision = 'EXACT') AS exact_time_events,
           SUM(time_precision = 'PERIOD_ONLY') AS period_only_events,
           SUM(time_precision = 'UNKNOWN') AS unknown_time_events,
           SUM(vehicle_context = 1) AS vehicle_context_events,
           COUNT(DISTINCT occurrence_date) AS active_days,
           COUNT(DISTINCT SUBSTR(occurrence_date, 1, 7)) AS active_months
    FROM event_cells GROUP BY layer, h3_cell
), peaks AS (
    SELECT layer, h3_cell, MAX(day_events) AS max_events_single_day,
           SUM(CASE WHEN day_rank <= 3 THEN day_events ELSE 0 END) AS top3_day_events
    FROM ranked_days GROUP BY layer, h3_cell
), metrics AS (
    SELECT t.*, p.max_events_single_day, p.top3_day_events,
           1.0 * t.phone_robbery_events / t.total_events AS robbery_share,
           1.0 * t.total_events / t.active_days AS events_per_active_day,
           1.0 * p.max_events_single_day / t.total_events AS max_day_share,
           1.0 * p.top3_day_events / t.total_events AS top3_day_share,
           1.0 * t.exact_time_events / t.total_events AS exact_time_share,
           1.0 * t.period_only_events / t.total_events AS period_only_share,
           1.0 * t.unknown_time_events / t.total_events AS unknown_time_share,
           1.0 * t.vehicle_context_events / t.total_events AS vehicle_context_share
    FROM totals t JOIN peaks p USING (layer, h3_cell)
)
SELECT m.*,
       (active_days >= s.min_active_days AND active_months >= s.min_active_months
        AND m.max_day_share <= s.max_day_share AND top3_day_share <= s.max_top3_share
       ) AS temporal_screen_pass,
       (m.max_day_share > s.max_day_share OR top3_day_share > s.max_top3_share
       ) AS concentrated_in_few_days
FROM metrics m CROSS JOIN temporal_screen s;
CREATE UNIQUE INDEX cell_identity ON cell_metrics(layer, h3_cell);
