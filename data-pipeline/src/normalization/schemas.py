"""Explicit Arrow contracts for the local canonical layers."""

import pyarrow as pa

from normalization.cellphones import PIPELINE_VERSION, RAW_FIELDS, TEXT_FIELDS


def record_schema():
    strings = ["record_id", "bo_key", "bo_key_quality", "occurrence_period", "time_precision",
               "city_normalized", "neighborhood_normalized", "location_quality", "crime_category",
               "source_dataset", "source_file", "source_sha256", "source_sheet", "pipeline_version",
               "raw_cell_types"] + list(RAW_FIELDS) + list(TEXT_FIELDS)
    fields = [(name, pa.string()) for name in strings]
    fields += [("occurrence_date", pa.date32()), ("occurrence_year", pa.int32()),
               ("occurrence_time", pa.time64("us")), ("report_datetime", pa.timestamp("us")),
               ("registration_year", pa.int32()), ("source_row", pa.int64()),
               ("latitude", pa.float64()), ("longitude", pa.float64())]
    fields += [(name, pa.bool_()) for name in ("criminal_risk_excluded", "vehicle_context", "hour_present", "period_present")]
    fields += [(name, pa.list_(pa.string())) for name in ("vehicle_evidence", "normalization_issues")]
    return pa.schema(fields, metadata={"pipeline_version": PIPELINE_VERSION, "layer": "cellphone_records"})


def event_schema():
    fields = [(field.name + "_values", pa.list_(field.type)) for field in record_schema()
              if field.name not in {"record_id", "bo_key"}]
    fields += [("event_id", pa.string()), ("bo_key", pa.string()),
               ("record_ids", pa.list_(pa.string())), ("record_count", pa.int64()),
               ("field_null_counts", pa.map_(pa.string(), pa.int64())),
               ("conflict_fields", pa.list_(pa.string())), ("crime_category", pa.string()),
               ("crime_ambiguous", pa.bool_()), ("category_counts", pa.map_(pa.string(), pa.int64())),
               ("rubric_count", pa.int64()), ("criminal_risk_excluded", pa.bool_()),
               ("capital_status", pa.string()), ("vehicle_context", pa.bool_()),
               ("location_observations", pa.list_(pa.struct([
                   ("latitude", pa.float64()), ("longitude", pa.float64()),
                   ("location_quality", pa.string()), ("record_count", pa.int64())])))]
    return pa.schema(fields, metadata={"pipeline_version": PIPELINE_VERSION, "layer": "cellphone_events"})
