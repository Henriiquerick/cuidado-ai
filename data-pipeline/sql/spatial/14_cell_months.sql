SELECT layer,h3_cell,SUBSTR(occurrence_date,1,7) AS month,
       COUNT(*) AS total_events,COUNT(DISTINCT occurrence_date) AS active_days
FROM event_cells GROUP BY layer,h3_cell,month ORDER BY layer,h3_cell,month;
