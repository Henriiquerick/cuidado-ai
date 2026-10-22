SELECT occurrence_year, COUNT(*) AS events FROM input_events
GROUP BY occurrence_year ORDER BY occurrence_year;
