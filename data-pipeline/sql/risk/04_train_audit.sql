-- Bind :train_start, :train_end, :validation_start, :validation_end from config.
SELECT COUNT(*) AS leakage_rows FROM events
WHERE (split = 'train' AND (occurrence_date IS NULL OR report_date IS NULL
       OR occurrence_date < :train_start OR occurrence_date > :train_end
       OR report_date < occurrence_date OR report_date > :train_end))
   OR (split = 'validation' AND (occurrence_date < :validation_start OR occurrence_date > :validation_end));
