"""Explicit internal Parquet contracts, including empty/unsupported populations."""

import pyarrow as pa


def assessment_schema():
    strings=('view','h3_cell','source_cell','confidence','temporal_context','temporal_fallback')
    integers=('spatial_level_used','spatial_resolution_used','train_event_count','sample_size','active_days','active_months')
    numbers=('historical_risk_index','theft_index','robbery_index','temporal_modifier','max_day_share','top3_day_share',
             'spatial_volume_signal','temporal_signal','crime_composition_signal','theft_signal','robbery_signal')
    evidence=pa.struct([('source_cell',pa.string()),('sample_size',pa.int64()),('fallback_used',pa.bool_()),('supported',pa.bool_())])
    return pa.schema([(k,pa.string()) for k in strings]+[(k,pa.int64()) for k in integers]+[(k,pa.float64()) for k in numbers]+[
        ('fallback_used',pa.bool_()),('sample_support',pa.bool_()),
        ('time_precision_coverage',pa.struct([(k,pa.float64()) for k in ('EXACT','PERIOD_ONLY','UNKNOWN')])),
        ('recency_signal',pa.map_(pa.string(),pa.float64())),('composition_sensitivity',pa.map_(pa.string(),pa.float64())),
        ('category_evidence',pa.struct([('theft',evidence),('robbery',evidence)])),('reasons',pa.list_(pa.string()))])


def scenario_schema():
    return pa.schema([('view',pa.string()),('scenario',pa.string()),('h3_cell',pa.string()),('risk_index_v0',pa.float64())])


def temporal_profile_schema():
    return pa.schema([('h3_cell',pa.string()),('resolution',pa.int32()),('precision',pa.string()),('bucket',pa.string()),
                      ('train_events',pa.int64()),('precision_sample_size',pa.int64()),('precision_sample_support',pa.bool_())])
