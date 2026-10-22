"""Deterministic event selection and descriptive H3 aggregation; no risk scoring."""

from collections import Counter
import math
from statistics import mean, median

import h3

from normalization.cellphones import KNOWN_PERIODS, location_quality, normalize_text

CATEGORIES = {"phone_theft", "phone_robbery"}
TIME_FIELDS = ("occurrence_date", "occurrence_time", "occurrence_period")
# DataGEO district envelope (-24,-23.36,-46.84,-46.36) + 0.05 degrees padding.
# Plausibility screen only, not a municipal boundary. CLI can override it.
CAPITAL_ENVELOPE = (-24.05, -23.31, -46.89, -46.31)


def validate_resolution(resolution):
    if isinstance(resolution, bool) or not isinstance(resolution, int) or not 0 <= resolution <= 15:
        raise ValueError("H3 resolution must be an integer from 0 to 15.")


def coordinates_to_cell(latitude, longitude, resolution):
    validate_resolution(resolution)
    if (isinstance(latitude, bool) or isinstance(longitude, bool)
            or not isinstance(latitude, (float, int)) or not isinstance(longitude, (float, int))
            or location_quality(latitude, longitude) != "VALID"):
        raise ValueError("Coordinates must be finite, globally valid and inside the expected Brazil envelope.")
    return h3.latlng_to_cell(latitude, longitude, resolution)


def prepare_event(event, capital_envelope=CAPITAL_ENVELOPE):
    """Return an eligible event or a single, ordered exclusion reason."""
    if event["capital_status"] != "CONFIRMED" or event["city_normalized_values"] != ["SAO PAULO"]:
        return None, "not_confirmed_capital"
    if event["criminal_risk_excluded"] is not False:
        return None, "criminal_risk_excluded"
    if event["crime_ambiguous"] is not False or event["crime_category"] not in CATEGORIES:
        return None, "unsupported_or_ambiguous_category"
    pairs = set()
    rejected = 0
    for observation in event["location_observations"]:
        lat, lon = observation["latitude"], observation["longitude"]
        if (observation["location_quality"] == "VALID"
                and isinstance(lat, (float, int)) and not isinstance(lat, bool)
                and isinstance(lon, (float, int)) and not isinstance(lon, bool)
                and location_quality(lat, lon) == "VALID"):
            pairs.add((lat, lon))
        else:
            rejected += 1
    if not pairs:
        return None, "no_valid_location"
    if len(pairs) > 1:
        return None, "conflicting_valid_locations"
    lat, lon = next(iter(pairs))  # Only one distinct valid pair, never first-row selection.
    south, north, west, east = capital_envelope
    if not (south <= lat <= north and west <= lon <= east):
        return None, "outside_capital_envelope"
    nulls = dict(event["field_null_counts"])
    result = {field: values[0] if len(values := event[field + "_values"]) == 1 and not nulls.get(field) else None
              for field in TIME_FIELDS}
    conflict = any(len(event[field + "_values"]) > 1 or
                   (event[field + "_values"] and nulls.get(field, 0)) for field in TIME_FIELDS)
    precision_values = event["time_precision_values"]
    if not conflict and precision_values == ["EXACT"] and result["occurrence_time"] is not None:
        precision = "EXACT"
    elif (not conflict and precision_values == ["PERIOD_ONLY"] and result["occurrence_period"]
          and normalize_text(result["occurrence_period"]).lower() in KNOWN_PERIODS):
        precision = "PERIOD_ONLY"
    else:
        precision = "UNKNOWN"
    result.update({"event_id": event["event_id"], "crime_category": event["crime_category"],
                   "time_precision": precision, "vehicle_context": event["vehicle_context"],
                   "temporal_conflict": bool(conflict), "latitude": lat, "longitude": lon,
                   "ignored_location_observations": rejected})
    return result, None


def spatial_row(event, resolution):
    return {key: event[key] for key in ("event_id", "crime_category", *TIME_FIELDS,
                                      "time_precision", "vehicle_context", "temporal_conflict")} | {
        "h3_cell": coordinates_to_cell(event["latitude"], event["longitude"], resolution),
        "h3_resolution": resolution,
    }


def aggregate_cells(events, resolution):
    validate_resolution(resolution)
    counts = {}
    seen = set()
    for event in events:
        if event["event_id"] in seen:
            raise ValueError("Duplicate event_id in spatial population.")
        seen.add(event["event_id"])
        cell = event["h3_cell"]
        if event["h3_resolution"] != resolution or h3.get_resolution(cell) != resolution:
            raise ValueError("Mixed or inconsistent H3 resolution.")
        if event["crime_category"] not in CATEGORIES:
            raise ValueError("Unsupported crime category in spatial population.")
        counter = counts.setdefault(cell, Counter())
        counter["total_events"] += 1
        counter[event["crime_category"] + "_events"] += 1
        counter["exact_time_events"] += event["time_precision"] == "EXACT"
        counter["period_only_events"] += event["time_precision"] == "PERIOD_ONLY"
        counter["vehicle_context_events"] += event["vehicle_context"] is True
    rows = []
    for cell, counter in sorted(counts.items()):
        lat, lon = h3.cell_to_latlng(cell)
        rows.append({"h3_cell": cell, "h3_resolution": resolution,
                     **{name: counter[name] for name in ("total_events", "phone_theft_events", "phone_robbery_events",
                                                        "exact_time_events", "period_only_events", "vehicle_context_events")},
                     "robbery_share": counter["phone_robbery_events"] / counter["total_events"],
                     "center_latitude": lat, "center_longitude": lon,
                     "area_km2": h3.cell_area(cell, unit="km^2")})
    return rows


def percentile(values, probability):
    """Linear interpolation at (n-1)*p, including single-value populations."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def resolution_metrics(cells, resolution, few_threshold=5):
    if few_threshold < 1:
        raise ValueError("few_threshold must be positive.")
    counts = [cell["total_events"] for cell in cells]
    total = sum(counts)
    return {"h3_resolution": resolution, "total_events": total, "occupied_cells": len(counts),
            "mean": mean(counts) if counts else None, "median": median(counts) if counts else None,
            "p90": percentile(counts, .90), "p95": percentile(counts, .95),
            "singleton_cells": counts.count(1), "few_cells": sum(n <= few_threshold for n in counts),
            "few_threshold": few_threshold, "few_event_share": sum(n for n in counts if n <= few_threshold) / total if total else 0,
            "maximum": max(counts) if counts else None,
            "largest_cell_share": max(counts) / total if total else 0,
            "average_area_km2": h3.average_hexagon_area(resolution, unit="km^2"),
            "average_edge_m": h3.average_hexagon_edge_length(resolution, unit="m")}
