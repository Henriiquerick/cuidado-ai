WITH groups AS (
    SELECT layer, 'all_occupied' AS cohort, * FROM cell_metrics
    UNION ALL
    SELECT layer, 'at_least_10', * FROM cell_metrics WHERE total_events >= 10
    UNION ALL
    SELECT layer, 'at_least_30', * FROM cell_metrics WHERE total_events >= 30
)
SELECT layer, cohort, COUNT(*) AS cells, SUM(total_events) AS events,
       SUM(active_days = 1) AS one_day_cells,
       SUM(active_months = 1) AS one_month_cells,
       SUM(concentrated_in_few_days) AS concentrated_cells,
       SUM(CASE WHEN concentrated_in_few_days THEN total_events ELSE 0 END) AS concentrated_events,
       SUM(temporal_screen_pass) AS temporal_pass_cells,
       MAX(max_events_single_day) AS max_events_single_day
FROM groups GROUP BY layer, cohort ORDER BY layer, cohort;
