"""Location validation and projection of the active serving assessment."""

from copy import deepcopy
from typing import Protocol

from location_query.geography import SERVING_RESOLUTION, location_to_serving_cell

CONTRACT_VERSION = '1.0.0'
SCOPES = ('overall', 'theft', 'robbery')


class AssessmentReader(Protocol):
    def lookup(self, cell: str) -> dict | None: ...


def empty_response(cell: str | None, status: str) -> dict:
    return {
        'contract_version': CONTRACT_VERSION, 'serving_contract_version': None,
        'reasons_version': None, 'snapshot_id': None, 'h3_cell': cell,
        'h3_resolution': SERVING_RESOLUTION if cell else None,
        'reference_start': None, 'reference_end': None, 'status': status,
        'overall': None, 'theft': None, 'robbery': None,
        'model_version': None, 'data_version': None,
    }


def assess_location(latitude, longitude, reader: AssessmentReader) -> dict:
    """No coordinates are persisted or passed to the database; one cell lookup."""
    cell = location_to_serving_cell(latitude, longitude)
    if cell is None:
        return empty_response(None, 'INVALID_LOCATION')
    row = reader.lookup(cell)
    result = empty_response(cell, 'NO_ACTIVE_SNAPSHOT')
    if row is None:
        return result
    if row['serving_contract_version'] != '1.0.0' or row['reasons_version'] != '1.0.0':
        raise ValueError('Unsupported serving or reasons version.')
    for field in ('snapshot_id', 'serving_contract_version', 'reasons_version',
                  'model_version', 'data_version'):
        result[field] = row[field]
    for field in ('reference_start', 'reference_end'):
        result[field] = row[field].isoformat()
    result['status'] = 'CELL_NOT_OBSERVED'
    if row['h3_cell'] is None:
        return result
    if row['h3_cell'] != cell:
        raise ValueError('Repository returned a different cell.')
    for scope in SCOPES:
        result[scope] = {'index': row[f'{scope}_index'],
                         'confidence': row[f'{scope}_confidence'],
                         'reasons': deepcopy(row['reasons'][scope])}
    result['status'] = ('ASSESSMENT_PARTIAL' if any(result[s]['index'] is None for s in SCOPES)
                        else 'ASSESSMENT_AVAILABLE')
    return result
