"""Pure canonicalization rules. No storage, infrastructure, or risk calculation."""

from collections import Counter
from datetime import datetime, time
import hashlib
import json
import math
import re

from discovery.analyze_cellphones import canonical, is_missing, parse_date, parse_year

PIPELINE_VERSION = "cellphones-1.2.0"
SOURCE_DATASET = "SSP-SP/CelularesSubtraidos"
CRIME_MAPPING = {
    "furto (art. 155)": "phone_theft",
    "roubo (art. 157)": "phone_robbery",
    "perda/extravio": "lost_or_misplaced",
}
KNOWN_PERIODS = {"a tarde", "a noite", "pela manha", "de madrugada"}
VEHICLE_VALUES = {
    "interior de veiculo", "interior de veiculo particular",
    "interior de veiculo de carga", "veiculo em movimento", "veiculo",
}
CONTEXT_COLUMNS = ("DESCR_CONDUTA", "DESCR_TIPOLOCAL", "DESCR_SUBTIPOLOCAL")
RAW_FIELDS = {
    "station_raw": "NOME_DELEGACIA", "bo_year_raw": "ANO_BO", "bo_number_raw": "NUM_BO",
    "occurrence_date_raw": "DATA_OCORRENCIA_BO", "occurrence_time_raw": "HORA_OCORRENCIA",
    "occurrence_period_raw": "DESCR_PERIODO", "report_datetime_raw": "DATAHORA_REGISTRO_BO",
    "registration_year_raw": "ANO_REGISTRO_BO", "city_raw": "CIDADE",
    "neighborhood_raw": "BAIRRO", "street_raw": "LOGRADOURO",
    "latitude_raw": "LATITUDE", "longitude_raw": "LONGITUDE", "rubric_raw": "RUBRICA",
}
TEXT_FIELDS = {
    "conduct_context": "DESCR_CONDUTA", "location_type": "DESCR_TIPOLOCAL",
    "location_subtype": "DESCR_SUBTIPOLOCAL", "object_type": "DESCR_TIPO_OBJETO",
    "object_subtype": "DESCR_SUBTIPO_OBJETO", "object_brand": "MARCA_OBJETO",
    "source_object_reference": "CONT_OBJETO", "object_quantity_raw": "QUANTIDADE_OBJETO",
    "source_bo_version": "VERSAO",
}


def normalize_text(value):
    return None if is_missing(value) else canonical(value).upper()


def normalize_city(value):
    text = normalize_text(value)
    return "SAO PAULO" if text == "S.PAULO" else text


def normalize_neighborhood(value):
    return normalize_text(value)


def raw_text(value):
    """Lossless text for string cells; other scalar values serialized with type metadata."""
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def text_value(value):
    return None if is_missing(value) else str(value).strip()


def stable_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=raw_text)


def stable_id(namespace, values):
    return namespace + ":" + hashlib.sha256(stable_json(values).encode("utf-8")).hexdigest()


def make_record_id(source_sha256, sheet, row_number):
    # Snapshot identity: retains physically identical rows at different positions.
    return stable_id("ssp-record-v1", [source_sha256, sheet, row_number])


def make_bo_key(station, year, number, record_id):
    if any(is_missing(v) for v in (station, year, number)):
        return stable_id("ssp-incomplete-bo-v1", [record_id]), "INCOMPLETE"
    # Conservative source key, matching the profiler, not fuzzy station matching.
    return stable_id("ssp-bo-v1", [str(v).strip() for v in (station, year, number)]), "COMPLETE"


def normalize_time(value):
    if is_missing(value) or isinstance(value, bool):
        return None
    if isinstance(value, datetime):
        return value.time() if value.tzinfo is None else None
    if isinstance(value, time):
        return value if value.tzinfo is None else None
    if isinstance(value, (float, int)):
        if not math.isfinite(value) or not 0 <= value < 1:
            return None
        microseconds = round(value * 86_400_000_000)
        if microseconds >= 86_400_000_000:
            return None
        hours, remainder = divmod(microseconds, 3_600_000_000)
        minutes, remainder = divmod(remainder, 60_000_000)
        seconds, micros = divmod(remainder, 1_000_000)
        return time(hours, minutes, seconds, micros)
    if isinstance(value, str) and re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?", value.strip()):
        try:
            hours, remainder = value.strip().split(":", 1)
            return time.fromisoformat(hours.zfill(2) + ":" + remainder)
        except ValueError:
            return None
    return None


def time_precision(hour, period):
    if normalize_time(hour) is not None:
        return "EXACT"
    if not is_missing(period) and canonical(period) in KNOWN_PERIODS:
        return "PERIOD_ONLY"
    return "UNKNOWN"


def crime_category(rubric):
    return CRIME_MAPPING.get(canonical(rubric), "other") if not is_missing(rubric) else "other"


def numeric_coordinate(value):
    if is_missing(value) or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def location_quality(latitude, longitude):
    lat, lon = numeric_coordinate(latitude), numeric_coordinate(longitude)
    # Invalid supplied values take precedence over a missing counterpart.
    if ((not is_missing(latitude) and (lat is None or not -90 <= lat <= 90)) or
            (not is_missing(longitude) and (lon is None or not -180 <= lon <= 180))):
        return "INVALID_GLOBAL"
    if is_missing(latitude) or is_missing(longitude):
        return "MISSING"
    return "VALID" if -34 <= lat <= 6 and -74 <= lon <= -34 else "OUTSIDE_EXPECTED_REGION"


def vehicle_evidence(row):
    return sorted(f"{field}={row[field]}" for field in CONTEXT_COLUMNS
                  if not is_missing(row.get(field)) and canonical(row[field]) in VEHICLE_VALUES)


def normalize_record(row, source_file, source_sha256, sheet, row_number):
    record_id = make_record_id(source_sha256, sheet, row_number)
    bo_key, key_quality = make_bo_key(row.get("NOME_DELEGACIA"), row.get("ANO_BO"), row.get("NUM_BO"), record_id)
    occurrence = parse_date(row.get("DATA_OCORRENCIA_BO"))
    report = parse_date(row.get("DATAHORA_REGISTRO_BO"))
    hour = normalize_time(row.get("HORA_OCORRENCIA"))
    category = crime_category(row.get("RUBRICA"))
    evidence = vehicle_evidence(row)
    issues = []
    if key_quality == "INCOMPLETE":
        issues.append("incomplete_bo_key")
    for name, parsed in (("DATA_OCORRENCIA_BO", occurrence), ("DATAHORA_REGISTRO_BO", report),
                         ("HORA_OCORRENCIA", hour), ("ANO_REGISTRO_BO", parse_year(row.get("ANO_REGISTRO_BO")))):
        if not is_missing(row.get(name)) and parsed is None:
            issues.append("invalid_" + name.lower())
    if report is not None and report.tzinfo is not None:
        # Source is local, timezone-naive; never silently drop offsets from unexpected input.
        issues.append("unsupported_report_timezone")
        report = None
    period = row.get("DESCR_PERIODO")
    if not is_missing(period) and canonical(period) not in KNOWN_PERIODS:
        issues.append("unknown_occurrence_period")
    result = {
        "record_id": record_id, "bo_key": bo_key, "bo_key_quality": key_quality,
        "occurrence_date": occurrence.date() if occurrence else None,
        "occurrence_year": occurrence.year if occurrence else None,
        "occurrence_time": hour, "occurrence_period": text_value(period),
        "time_precision": time_precision(row.get("HORA_OCORRENCIA"), period),
        "report_datetime": report, "registration_year": parse_year(row.get("ANO_REGISTRO_BO")),
        "city_normalized": normalize_city(row.get("CIDADE")),
        "neighborhood_normalized": normalize_neighborhood(row.get("BAIRRO")),
        "latitude": numeric_coordinate(row.get("LATITUDE")),
        "longitude": numeric_coordinate(row.get("LONGITUDE")),
        "location_quality": location_quality(row.get("LATITUDE"), row.get("LONGITUDE")),
        "crime_category": category,
        "criminal_risk_excluded": category not in {"phone_theft", "phone_robbery"},
        "vehicle_context": bool(evidence), "vehicle_evidence": evidence,
        "hour_present": not is_missing(row.get("HORA_OCORRENCIA")),
        "period_present": not is_missing(period),
        "source_dataset": SOURCE_DATASET, "source_file": source_file,
        "source_sha256": source_sha256, "source_sheet": sheet, "source_row": row_number,
        "pipeline_version": PIPELINE_VERSION, "normalization_issues": sorted(issues),
        "raw_cell_types": stable_json({dest: type(row.get(src)).__name__ for dest, src in RAW_FIELDS.items()}),
    }
    result.update({dest: raw_text(row.get(src)) for dest, src in RAW_FIELDS.items()})
    result.update({dest: text_value(row.get(src)) for dest, src in TEXT_FIELDS.items()})
    return result


def distinct(values):
    by_key = {stable_json(value): value for value in values if value is not None}
    return [by_key[key] for key in sorted(by_key)]


def aggregate_event(records):
    """Aggregate one BO, preserving all record links and all distinct field values."""
    if not records:
        raise ValueError("An event requires at least one record.")
    keys = {r["bo_key"] for r in records}
    if len(keys) != 1:
        raise ValueError("Cannot aggregate records from different BO keys.")
    bo_key = next(iter(keys))
    fields = sorted(set(records[0]) - {"record_id", "bo_key"})
    event = {field + "_values": distinct(r[field] for r in records) for field in fields}
    nulls = {field: sum(r[field] is None for r in records) for field in fields}
    conflict_fields = [field for field in fields if len(event[field + "_values"]) > 1]
    rubric_keys = {normalize_text(r["rubric_raw"]) for r in records if not is_missing(r["rubric_raw"])}
    categories = Counter(r["crime_category"] for r in records)
    ambiguous = len(rubric_keys) > 1 or len(categories) > 1
    category = "ambiguous" if ambiguous else next(iter(categories))
    cities = event["city_normalized_values"]
    city_missing = nulls["city_normalized"] > 0
    capital_status = ("CONFIRMED" if cities == ["SAO PAULO"] and not city_missing else
                      "CONFLICT_OR_MISSING" if "SAO PAULO" in cities else
                      "UNKNOWN" if not cities else "NOT_CAPITAL")
    coordinate_pairs = Counter((r["latitude"], r["longitude"], r["location_quality"]) for r in records)
    event.update({
        "event_id": stable_id("ssp-event-v1", [bo_key]), "bo_key": bo_key,
        "record_ids": sorted(r["record_id"] for r in records), "record_count": len(records),
        "field_null_counts": sorted((k, v) for k, v in nulls.items() if v),
        "conflict_fields": conflict_fields,
        "crime_category": category, "crime_ambiguous": ambiguous,
        "category_counts": sorted(categories.items()), "rubric_count": len(rubric_keys),
        "criminal_risk_excluded": ambiguous or category not in {"phone_theft", "phone_robbery"},
        "capital_status": capital_status, "vehicle_context": any(r["vehicle_context"] for r in records),
        "location_observations": [
            {"latitude": lat, "longitude": lon, "location_quality": quality, "record_count": count}
            for (lat, lon, quality), count in sorted(coordinate_pairs.items(), key=lambda item: stable_json(item[0]))],
    })
    return event
