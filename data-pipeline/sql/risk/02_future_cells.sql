-- Logical parents only. No r8_direct input is used.
SELECT 'r8_parent' AS layer, parent_r8 AS h3_cell, crime_category, COUNT(*) AS events
FROM events WHERE split = 'validation' GROUP BY parent_r8, crime_category
UNION ALL
SELECT 'r9' AS layer, h3_r9 AS h3_cell, crime_category, COUNT(*) AS events
FROM events WHERE split = 'validation' GROUP BY h3_r9, crime_category
ORDER BY layer, h3_cell, crime_category;
