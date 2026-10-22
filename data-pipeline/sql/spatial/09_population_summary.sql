SELECT COUNT(*) AS events, MIN(occurrence_date) AS first_date, MAX(occurrence_date) AS last_date,
       SUM(crime_category='phone_theft') AS theft, SUM(crime_category='phone_robbery') AS robbery,
       SUM(time_precision='EXACT') AS exact, SUM(time_precision='PERIOD_ONLY') AS period_only,
       SUM(time_precision='UNKNOWN') AS unknown, SUM(vehicle_context) AS vehicle_context,
       SUM(h3_r8 <> parent_r8) AS direct_parent_mismatch
FROM eligible_events;
