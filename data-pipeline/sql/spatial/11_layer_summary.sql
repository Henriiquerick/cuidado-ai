SELECT layer, COUNT(*) AS cells, SUM(total_events) AS events,
       AVG(total_events) AS mean_events, AVG(active_days) AS mean_active_days,
       AVG(active_months) AS mean_active_months, MAX(active_days) AS max_active_days,
       MAX(max_events_single_day) AS max_events_single_day
FROM cell_metrics GROUP BY layer ORDER BY layer;
