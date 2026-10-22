SELECT split, time_precision, COUNT(*) AS events
FROM events WHERE split IN ('train','validation')
GROUP BY split, time_precision ORDER BY split, time_precision;
