-- SQLite 3.25+; input populated from validated Parquet files by the Python runner.
-- This connection is in-memory; it does not touch the operational database.
CREATE TABLE input_events (
    event_id TEXT PRIMARY KEY,
    h3_r8 TEXT NOT NULL,
    h3_r9 TEXT NOT NULL,
    parent_r8 TEXT NOT NULL,
    occurrence_date TEXT,
    occurrence_year INTEGER,
    criminal_risk_excluded INTEGER NOT NULL,
    crime_category TEXT NOT NULL,
    time_precision TEXT NOT NULL,
    vehicle_context INTEGER NOT NULL
);

CREATE VIEW eligible_events AS
SELECT * FROM input_events
WHERE occurrence_year = 2026
  AND criminal_risk_excluded = 0
  AND crime_category IN ('phone_theft', 'phone_robbery');

CREATE VIEW event_cells AS
SELECT 'r8_direct' AS layer, h3_r8 AS h3_cell, * FROM eligible_events
UNION ALL
SELECT 'r9_detail', h3_r9, * FROM eligible_events
UNION ALL
SELECT 'r8_parent', parent_r8, * FROM eligible_events;

CREATE TABLE sample_thresholds (minimum_sample_size INTEGER PRIMARY KEY);
INSERT INTO sample_thresholds VALUES (10), (20), (30), (50);

-- Exploratory temporal screen, not a calibrated significance test or confidence score.
CREATE TABLE temporal_screen (
    min_active_days INTEGER,
    min_active_months INTEGER,
    max_day_share REAL,
    max_top3_share REAL
);
INSERT INTO temporal_screen VALUES (5, 2, 0.25, 0.50);
