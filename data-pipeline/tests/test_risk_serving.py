"""Artificial serving contract, leakage and reproducibility tests; no SSP fixtures."""

from contextlib import redirect_stdout
from copy import deepcopy
from datetime import date
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import h3
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from discovery.analyze_cellphones import fingerprint
from risk.run_serving import ROOT, SERVING_ROOT, model_identity, run
from risk.run_v0 import INPUT_NAMES, digest_json
from risk.serving import build_snapshot, load_config, project_model
from risk.serving_contract import (KEYWORDS, SCOPES, arrow_schema, from_table,
                                   load_schema, to_table, validate_row, validate_snapshot)


def fixtures():
    cells = [h3.latlng_to_cell(-23.5 - i * .05, -46.6, 9) for i in range(4)]
    events = []
    for cell_index, cell in enumerate(cells):
        for month in (1, 2):
            for day in (1, 6, 11, 16, 21, 26):
                # Cell 0 has supported theft and absent robbery. Cell 1 has a
                # supported total but each category independently lacks n >= 20.
                categories = (['phone_theft'] * 2 if cell_index == 0 else
                              ['phone_theft', 'phone_robbery'] if cell_index == 1 else
                              ['phone_theft'] * 3 + ['phone_robbery'] * 4)
                for index, category in enumerate(categories):
                    events.append({'event_id': f'artificial-{cell_index}-{month}-{day}-{index}',
                                   'h3_cell': cell, 'occurrence_date': date(2026, month, day),
                                   'report_date': date(2026, month, day), 'crime_category': category,
                                   'criminal_risk_excluded': False, 'time_precision': 'UNKNOWN',
                                   'occurrence_time': None, 'occurrence_period': None})
    events.append(events[0] | {'event_id': 'unsupported', 'h3_cell': h3.latlng_to_cell(-23.9, -46.7, 9)})
    return events


class ServingTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()
        self.metadata = {'reference_start': '2026-01-01', 'reference_end': '2026-02-28',
                         'generated_at': '2026-03-01T03:00:00Z',
                         'model_version': 'risk-serving-model-1.0.0+' + 'a' * 64,
                         'data_version': 'sha256:' + 'b' * 64}
        self.events = fixtures()
        self.rows, self.model, self.audit = build_snapshot(self.events, self.metadata, self.config)

    def test_indices_bounds_finite_and_null_not_zero(self):
        for row in self.rows:
            for scope in SCOPES:
                score = row[f'{scope}_index']
                self.assertTrue(score is None or 0 <= score <= 100)
                self.assertEqual(score is None, row[f'{scope}_confidence'] == 'LOW')
        supported = next(r for r in self.rows if r['overall_index'] is not None)
        for bad in (-1, 101, float('nan'), float('inf'), True, '50'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_row(supported | {'overall_index': bad})
        unavailable = next(r for r in self.rows if r['overall_index'] is None)
        with self.assertRaises(ValueError):
            validate_row(unavailable | {'overall_index': 0})
        # Zero is a legal available index, never an unavailability sentinel.
        validate_row(supported | {'overall_index': 0})

    def test_category_support_is_independent_and_no_fallback(self):
        cell = h3.cell_to_parent(self.events[24]['h3_cell'], 8)
        row = next(r for r in self.rows if r['h3_cell'] == cell)
        self.assertEqual(row['overall_confidence'], 'MEDIUM')
        self.assertIsNone(row['theft_index'])
        self.assertIsNone(row['robbery_index'])
        self.assertEqual(row['reasons']['theft'], ['INSUFFICIENT_CATEGORY_SUPPORT'])
        self.assertEqual(row['sample_size'], 24)

    def test_confidence_does_not_follow_index(self):
        changed = deepcopy(self.model)
        for scope, target in [('overall', 'total'), ('theft', 'phone_theft'), ('robbery', 'phone_robbery')]:
            scores = changed['targets'][target]['views']['r8_parent']['scores'][self.config['models'][scope]]
            for cell in scores:
                scores[cell] = 0
        rows = project_model(changed, self.metadata, self.config)
        self.assertEqual([[r[f'{s}_confidence'] for s in SCOPES] for r in rows],
                         [[r[f'{s}_confidence'] for s in SCOPES] for r in self.rows])
        for invalid in ('HIGH', 'low', 0.5, None):
            with self.assertRaises(ValueError):
                validate_row(self.rows[0] | {'overall_confidence': invalid})

    def test_schema_allowlist_and_no_internal_or_probability_fields(self):
        expected = {'contract_version', 'h3_cell', 'h3_resolution', 'generated_at', 'reference_start', 'reference_end',
                    'overall_index', 'overall_confidence', 'theft_index', 'theft_confidence', 'robbery_index',
                    'robbery_confidence', 'sample_size', 'active_days', 'active_months', 'model_version', 'data_version',
                    'reasons_version', 'reasons'}
        self.assertEqual(set(load_schema()['properties']), expected)
        self.assertEqual(set(load_schema()['required']), expected)
        self.assertEqual(set(arrow_schema().names), expected)
        for key in ('probability', 'victimization_probability', 'recency_90', 'weight', 'rank', 'event_id',
                    'latitude', 'r9_cell', 'temporal_modifier', 'spatial_volume_signal'):
            with self.assertRaises(ValueError):
                validate_row(self.rows[0] | {key: 0.5})

    def test_schema_keywords_types_and_reason_codes_are_supported(self):
        def walk(rule):
            self.assertLessEqual(set(rule), KEYWORDS)
            if rule['type'] == 'object':
                self.assertEqual(set(rule['required']), set(rule['properties']))
                self.assertIs(rule['additionalProperties'], False)
                for item in rule['properties'].values():
                    walk(item)
            elif rule['type'] == 'array':
                walk(rule['items'])
        walk(load_schema())
        for mutate in ('unknown', 'duplicate', 'wrong_scope', 'prose', 'missing'):
            row = deepcopy(self.rows[0])
            row['reasons']['overall'] = {'unknown': ['NEW_CODE'], 'duplicate': ['LIMITED_SAMPLE'] * 2,
                                         'wrong_scope': ['RECENT_THEFT_CONCENTRATION'], 'prose': ['Risco elevado'],
                                         'missing': None}[mutate]
            with self.assertRaises(ValueError):
                validate_row(row)

    def test_h3_resolution_and_invalid_cells(self):
        for cell in (self.events[0]['h3_cell'], '88fffffffffffff', 'not-h3'):
            with self.assertRaises(ValueError):
                validate_row(self.rows[0] | {'h3_cell': cell})
        with self.assertRaises(ValueError):
            validate_row(self.rows[0] | {'h3_resolution': 9})

    def test_versions_timestamps_and_evidence(self):
        for key, value in [('contract_version', '2.0.0'), ('reasons_version', '2.0.0'), ('model_version', ''),
                           ('data_version', 'latest'), ('generated_at', '2026-03-01T02:59:59Z'),
                           ('generated_at', '2026-03-01T03:00:00'), ('reference_start', '2027-01-01'),
                           ('reference_end', '2026-02-30'), ('active_days', 9999), ('active_months', 3),
                           ('sample_size', True)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_row(self.rows[0] | {key: value})

    def test_snapshot_metadata_unique_sorted_and_nonempty(self):
        for rows in ([], self.rows + [self.rows[0]], self.rows[::-1],
                     [self.rows[0] | {'data_version': 'sha256:' + 'c' * 64}] + self.rows[1:]):
            with self.assertRaises(ValueError):
                validate_snapshot(rows)

    def test_determinism_and_asof_cutoff(self):
        future = self.events[0] | {'event_id': 'future', 'occurrence_date': date(2026, 3, 1), 'report_date': date(2026, 3, 1)}
        late = self.events[0] | {'event_id': 'late', 'report_date': date(2026, 3, 1)}
        missing = self.events[0] | {'event_id': 'missing', 'report_date': None}
        inconsistent = self.events[0] | {'event_id': 'inconsistent', 'report_date': date(2025, 12, 31)}
        rows, model, audit = build_snapshot(list(reversed(self.events)) + [future, late, missing, inconsistent], self.metadata, self.config)
        self.assertEqual(rows, self.rows)
        self.assertEqual(digest_json(model), digest_json(self.model))
        for key in ('outside_reference_period', 'train_late_registration', 'train_missing_registration', 'train_inconsistent_registration'):
            self.assertEqual(audit[key], 1)
        changed, _, _ = build_snapshot(self.events, self.metadata | {'generated_at': '2026-03-02T03:00:00Z'}, self.config)
        self.assertEqual([r['overall_index'] for r in changed], [r['overall_index'] for r in self.rows])

    def test_parquet_roundtrip_preserves_nulls_and_types(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / 'artificial.parquet'
            pq.write_table(to_table(self.rows), path)
            self.assertEqual(from_table(pq.read_table(path)), self.rows)
            first = fingerprint(path)
            pq.write_table(to_table(self.rows), path)
            self.assertEqual(first, fingerprint(path))

    def test_model_identity_changes_with_configuration(self):
        version, _ = model_identity(self.config)
        changed = deepcopy(self.config)
        changed['support']['minimum_sample_size'] += 1
        self.assertNotEqual(version, model_identity(changed)[0])

    def test_immutable_runner_reproduction_and_input_protection(self):
        SERVING_ROOT.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=SERVING_ROOT) as temporary, TemporaryDirectory(dir=ROOT / 'reports') as reports:
            root = Path(temporary)
            inputs = root / 'inputs'
            for name in INPUT_NAMES:
                path = inputs / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'artificial fixture; loader mocked')
            before = {name: fingerprint(inputs / name) for name in INPUT_NAMES}
            args = (self.metadata['reference_start'], self.metadata['reference_end'], self.metadata['generated_at'])
            with patch('risk.run_serving.load_events', return_value=self.events), redirect_stdout(io.StringIO()):
                first = run(*args, processed_dir=inputs, output_root=root, report_path=Path(reports) / 'report.md')
                second = run(*args, processed_dir=inputs, output_root=root, report_path=Path(reports) / 'report.md')
                self.assertEqual(first, second)
                parquet = root / first['snapshot_id'] / 'risk_serving_snapshot.parquet'
                parquet.write_bytes(b'intentionally corrupted artificial output')
                with self.assertRaisesRegex(ValueError, 'refusing to overwrite'):
                    run(*args, processed_dir=inputs, output_root=root, report_path=Path(reports) / 'report.md')
            self.assertEqual(before, {name: fingerprint(inputs / name) for name in INPUT_NAMES})
            self.assertFalse(any(p.name.startswith('.staging-') for p in root.iterdir()))


if __name__ == '__main__':
    unittest.main()
