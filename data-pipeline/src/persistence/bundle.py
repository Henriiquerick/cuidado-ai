"""Validate a self-contained serving export without reading analytical datasets."""

from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re

import pyarrow as pa
import pyarrow.parquet as pq

from risk.serving_contract import SCHEMA_PATH, from_table, validate_snapshot

ROW_METADATA = ('contract_version', 'reasons_version', 'model_version', 'data_version',
                'generated_at', 'reference_start', 'reference_end')
CELL_COLUMNS = ('h3_cell', 'h3_resolution', 'overall_index', 'overall_confidence',
                'theft_index', 'theft_confidence', 'robbery_index', 'robbery_confidence',
                'sample_size', 'active_days', 'active_months', 'reasons')
SNAPSHOT_COLUMNS = ('snapshot_id', *ROW_METADATA, 'expected_cell_count', 'expected_sample_size',
                    'content_sha256', 'parquet_sha256')


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'


def digest(value):
    return hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key in manifest.')
        result[key] = value
    return result


@dataclass(frozen=True)
class ServingBundle:
    snapshot_id: str
    rows: tuple
    parquet_sha256: str
    content_sha256: str

    def metadata(self):
        first = self.rows[0]
        return {'snapshot_id': self.snapshot_id, **{k: first[k] for k in ROW_METADATA},
                'expected_cell_count': len(self.rows),
                'expected_sample_size': sum(r['sample_size'] for r in self.rows),
                'content_sha256': self.content_sha256, 'parquet_sha256': self.parquet_sha256}


def read_bundle(directory):
    """Read each artifact once, verify its identity and revalidate all contract rows."""
    directory = Path(directory)
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'), object_pairs_hook=_unique_object)
    raw = (directory / 'risk_serving_snapshot.parquet').read_bytes()
    parquet_hash = hashlib.sha256(raw).hexdigest()
    required = {'snapshot_id', 'metadata', 'environment', 'contract_version', 'reasons_version',
                'schema_sha256', 'parquet_sha256', 'summary'}
    if not isinstance(manifest, dict) or required - manifest.keys():
        raise ValueError('Incomplete serving manifest.')
    snapshot_id = manifest['snapshot_id']
    if not isinstance(snapshot_id, str) or not re.fullmatch('[0-9a-f]{64}', snapshot_id):
        raise ValueError('Invalid snapshot ID.')
    if parquet_hash != manifest['parquet_sha256']:
        raise ValueError('Parquet hash differs from the manifest.')
    if hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest() != manifest['schema_sha256']:
        raise ValueError('Manifest contract schema differs from the supported schema.')
    if digest({'metadata': manifest['metadata'], 'environment': manifest['environment']}) != snapshot_id:
        raise ValueError('Snapshot ID differs from its metadata/environment identity.')
    table = pq.read_table(pa.BufferReader(raw))
    arrow_metadata = table.schema.metadata or {}
    if arrow_metadata.get(b'snapshot_id') != snapshot_id.encode() or arrow_metadata.get(b'contract_version') != b'1.0.0':
        raise ValueError('Parquet snapshot/version metadata differs from the manifest.')
    # The v1 JSON contract has whole seconds. Do not silently truncate fractions.
    if any(v is None or v % 1_000_000 for v in table['generated_at'].cast(pa.int64()).to_pylist()):
        raise ValueError('generated_at must have whole UTC seconds.')
    rows = from_table(table)
    expected_metadata = {k: rows[0][k] for k in ('generated_at', 'reference_start', 'reference_end', 'model_version', 'data_version')}
    if manifest['metadata'] != expected_metadata:
        raise ValueError('Manifest and serving reference/version metadata differ.')
    for key in ('contract_version', 'reasons_version'):
        if manifest[key] != rows[0][key]:
            raise ValueError('Manifest and serving contract/reasons versions differ.')
    summary = manifest['summary']
    if (type(summary.get('cells')) is not int or summary['cells'] != len(rows)
            or type(summary.get('sample_events')) is not int
            or summary['sample_events'] != sum(r['sample_size'] for r in rows)):
        raise ValueError('Manifest counts do not reconcile with the serving rows.')
    for key, count in summary.get('null_counts', {}).items():
        if key not in rows[0] or type(count) is not int or count != sum(r[key] is None for r in rows):
            raise ValueError('Manifest null counts do not reconcile.')
    return ServingBundle(snapshot_id, tuple(rows), parquet_hash, digest(rows))


def validate_bundle(bundle):
    validate_snapshot(list(bundle.rows))
    if digest(list(bundle.rows)) != bundle.content_sha256:
        raise ValueError('Validated bundle content changed before loading.')
    if not re.fullmatch('[0-9a-f]{64}', bundle.snapshot_id):
        raise ValueError('Invalid snapshot ID.')


def database_metadata(bundle):
    metadata = bundle.metadata()
    for key in ('reference_start', 'reference_end'):
        metadata[key] = date.fromisoformat(metadata[key])
    metadata['generated_at'] = datetime.fromisoformat(metadata['generated_at'])
    return metadata
