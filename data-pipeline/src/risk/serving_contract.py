"""Serving boundary validation and physical types, independent of model formulas.

The small schema checker supports only the keywords used in our checked-in
contract. It is not a general JSON Schema implementation; new keywords fail
closed until explicitly supported. No network or external validator is needed.
"""

from datetime import date, datetime, time, timedelta, timezone
import json
import math
from pathlib import Path
import re

import h3
import pyarrow as pa

SCHEMA_PATH = Path(__file__).resolve().parents[2] / 'schemas/risk-serving-v1.schema.json'
SCOPES = ('overall', 'theft', 'robbery')
METADATA_FIELDS = ('contract_version', 'generated_at', 'reference_start', 'reference_end',
                   'model_version', 'data_version', 'reasons_version', 'h3_resolution')
KEYWORDS = {'$schema', 'title', 'description', 'type', 'additionalProperties', 'required',
            'properties', 'const', 'enum', 'pattern', 'format', 'minimum', 'maximum',
            'uniqueItems', 'items'}


def load_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding='utf-8'))


def _validate(value, rule, path):
    """Validate this contract's deliberately limited JSON Schema vocabulary."""
    if set(rule) - KEYWORDS:
        raise ValueError(f'Unsupported schema keywords at {path}: {set(rule) - KEYWORDS}')
    types = rule['type'] if isinstance(rule['type'], list) else [rule['type']]
    checks = {'null': value is None, 'string': type(value) is str,
              'integer': type(value) is int, 'number': type(value) in (int, float),
              'object': type(value) is dict, 'array': type(value) is list}
    if not any(checks[t] for t in types):
        raise ValueError(f'{path}: invalid type; expected {types}.')
    if 'const' in rule and value != rule['const']:
        raise ValueError(f'{path}: invalid version or constant.')
    if 'enum' in rule and value not in rule['enum']:
        raise ValueError(f'{path}: unrecognized code.')
    if type(value) in (int, float):
        if (not math.isfinite(value) or value < rule.get('minimum', -math.inf)
                or value > rule.get('maximum', math.inf)):
            raise ValueError(f'{path}: non-finite or out-of-range number.')
    if type(value) is str:
        if 'pattern' in rule and not re.search(rule['pattern'], value):
            raise ValueError(f'{path}: invalid identifier or format.')
        if rule.get('format') == 'date':
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError(f'{path}: expected ISO calendar date.')
        elif rule.get('format') == 'date-time':
            datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    if type(value) is dict:
        properties = rule['properties']
        if set(rule['required']) - value.keys() or (rule['additionalProperties'] is False and value.keys() - properties.keys()):
            raise ValueError(f'{path}: missing or additional fields.')
        for key, item in value.items():
            _validate(item, properties[key], f'{path}.{key}')
    if type(value) is list:
        if rule.get('uniqueItems') and len(value) != len(set(value)):
            raise ValueError(f'{path}: duplicate reasons.')
        for item in value:
            _validate(item, rule['items'], path)


def validate_row(row, schema=None):
    """Check schema fields plus H3, chronology, availability and evidence invariants."""
    _validate(row, schema or load_schema(), 'row')
    if not h3.is_valid_cell(row['h3_cell']) or h3.get_resolution(row['h3_cell']) != row['h3_resolution']:
        raise ValueError('Invalid H3 cell or resolution.')
    start, end = (date.fromisoformat(row[k]) for k in ('reference_start', 'reference_end'))
    # UTC generation must occur after the inclusive local reference day.
    closed_at = datetime.combine(end + timedelta(days=1), time(), timezone(timedelta(hours=-3)))
    if start > end or datetime.fromisoformat(row['generated_at']) < closed_at:
        raise ValueError('Invalid reference period or generation before the closed reference day.')
    months = (end.year - start.year) * 12 + end.month - start.month + 1
    if not (row['active_months'] <= row['active_days'] <= row['sample_size']
            and row['active_days'] <= (end - start).days + 1 and row['active_months'] <= months):
        raise ValueError('Inconsistent total sample evidence.')
    for scope in SCOPES:
        unavailable = row[f'{scope}_index'] is None
        if unavailable != (row[f'{scope}_confidence'] == 'LOW'):
            raise ValueError('v1 requires null/LOW or available/MEDIUM per scope.')
        reasons = row['reasons'][scope]
        missing = 'LIMITED_SAMPLE' if scope == 'overall' else 'INSUFFICIENT_CATEGORY_SUPPORT'
        if (missing in reasons) != unavailable or (unavailable and reasons != [missing]):
            raise ValueError('Reasons disagree with scope availability.')
        if reasons != sorted(reasons):
            raise ValueError('Reasons must use canonical sorted order.')


def validate_snapshot(rows):
    if not rows:
        raise ValueError('No occupied cells to export; refusing an empty snapshot.')
    schema = load_schema()
    for row in rows:
        validate_row(row, schema)
    cells = [r['h3_cell'] for r in rows]
    if cells != sorted(set(cells)):
        raise ValueError('Snapshot cells must be unique and sorted.')
    for key in METADATA_FIELDS:
        if len({row[key] for row in rows}) != 1:
            raise ValueError(f'Snapshot metadata is inconsistent: {key}.')


def arrow_schema():
    fields = []
    for name, rule in load_schema()['properties'].items():
        if name == 'reasons':
            kind = pa.struct([pa.field(s, pa.list_(pa.field('item', pa.string(), nullable=False)), nullable=False) for s in SCOPES])
        elif name == 'generated_at':
            # Fixed UTC offset avoids depending on an OS/IANA timezone database.
            kind = pa.timestamp('us', tz='+00:00')
        elif name in ('reference_start', 'reference_end'):
            kind = pa.date32()
        elif name.endswith('_index'):
            kind = pa.float64()
        elif rule['type'] == 'integer':
            kind = pa.int64()
        else:
            kind = pa.string()
        fields.append(pa.field(name, kind, nullable=name.endswith('_index')))
    return pa.schema(fields)


def to_table(rows):
    validate_snapshot(rows)
    physical = [r | {'generated_at': datetime.fromisoformat(r['generated_at']),
                     'reference_start': date.fromisoformat(r['reference_start']),
                     'reference_end': date.fromisoformat(r['reference_end'])} for r in rows]
    return pa.Table.from_pylist(physical, schema=arrow_schema())


def from_table(table):
    if not table.schema.equals(arrow_schema(), check_metadata=False):
        raise ValueError('Unexpected serving Parquet schema.')
    rows = [r | {'generated_at': r['generated_at'].strftime('%Y-%m-%dT%H:%M:%SZ'),
                 'reference_start': r['reference_start'].isoformat(),
                 'reference_end': r['reference_end'].isoformat()} for r in table.to_pylist()]
    validate_snapshot(rows)
    return rows
