SELECT SUBSTR(occurrence_date,1,7) AS month, COUNT(*) AS events,
       COUNT(DISTINCT h3_r8) AS active_r8_cells FROM eligible_events
GROUP BY month ORDER BY month;
