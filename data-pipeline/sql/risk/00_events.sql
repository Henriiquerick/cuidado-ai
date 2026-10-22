-- SQLite, in memory. Splits are assigned by the Python loader using versioned config.
CREATE TABLE events (
    event_id TEXT PRIMARY KEY,
    h3_r9 TEXT NOT NULL,
    parent_r8 TEXT NOT NULL,
    occurrence_date TEXT,
    report_date TEXT,
    crime_category TEXT NOT NULL,
    time_precision TEXT NOT NULL,
    split TEXT NOT NULL
);
