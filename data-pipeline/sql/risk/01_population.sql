SELECT split, COUNT(*) AS events, MIN(occurrence_date) AS first_occurrence,
       MAX(occurrence_date) AS last_occurrence, MAX(report_date) AS last_report
FROM events GROUP BY split ORDER BY split;
