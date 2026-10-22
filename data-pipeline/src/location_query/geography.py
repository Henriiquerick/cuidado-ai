"""Canonical operational location mapping, matching the serving r8-parent keys."""

import math
from numbers import Real

import h3

SERVING_RESOLUTION = 8
INTERMEDIATE_RESOLUTION = 9


def location_to_serving_cell(latitude, longitude) -> str | None:
    """Return the logical r8 parent of the point's r9 cell, or None if invalid.

    This is the only operational coordinate-to-cell implementation. Consumers
    send coordinates; direct r8 indexing is reserved for offline comparisons.
    """
    for value, limit in ((latitude, 90), (longitude, 180)):
        if isinstance(value, bool) or not isinstance(value, Real):
            return None
        if not -limit <= value <= limit or not math.isfinite(value):
            return None
    detail = h3.latlng_to_cell(float(latitude), float(longitude), INTERMEDIATE_RESOLUTION)
    return h3.cell_to_parent(detail, SERVING_RESOLUTION)
