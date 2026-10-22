"""Synthetic spatial fixtures; no SSP records copied into tests."""

from datetime import date, time
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import h3
import pyarrow as pa
import pyarrow.parquet as pq

from normalization.cellphones import aggregate_event, normalize_record
from normalization.schemas import event_schema
from spatial.h3_foundation import coordinates_to_cell, prepare_event, spatial_row, aggregate_cells, resolution_metrics, percentile
from spatial.analyze_h3 import run
from discovery.analyze_cellphones import fingerprint


def fixture(number=1, **changes):
    raw = {'NOME_DELEGACIA': 'SYNTHETIC', 'ANO_BO': 2026, 'NUM_BO': str(number),
           'CIDADE': 'S.PAULO', 'LATITUDE': -23.55, 'LONGITUDE': -46.63,
           'RUBRICA': 'Furto (art. 155)', 'DATA_OCORRENCIA_BO': date(2025, 1, 1),
           'HORA_OCORRENCIA': time(10), 'ANO_REGISTRO_BO': 2026}
    raw.update(changes)
    return aggregate_event([normalize_record(raw, 'synthetic.xlsx', 'test-hash', 'DATA', number+1)])


class SpatialTests(unittest.TestCase):
    def test_conversion_known_reference_and_resolution(self):
        # Official h3-py example coordinate / index, tested directly because wrapper targets Brazil.
        self.assertEqual(h3.latlng_to_cell(37.769377, -122.388903, 9), '89283082e73ffff')
        for resolution in (8, 9, 10):
            cell = coordinates_to_cell(-23.55, -46.63, resolution)
            self.assertTrue(h3.is_valid_cell(cell))
            self.assertEqual(h3.get_resolution(cell), resolution)
            self.assertEqual(cell, coordinates_to_cell(-23.55, -46.63, resolution))

    def test_invalid_coordinates_and_quality(self):
        for lat, lon in ((91, -46), (-23, 181), (None, -46), (float('nan'), -46),
                         (-23, float('inf')), (0, 0), (True, -46)):
            with self.assertRaises(ValueError):
                coordinates_to_cell(lat, lon, 9)
        event = fixture()
        event['location_observations'][0]['latitude'] = 100
        self.assertEqual(prepare_event(event)[1], 'no_valid_location')
        event = fixture()
        event['location_observations'][0]['location_quality'] = 'OUTSIDE_EXPECTED_REGION'
        self.assertEqual(prepare_event(event)[1], 'no_valid_location')

    def test_exclusions_and_multi_location(self):
        self.assertEqual(prepare_event(fixture(RUBRICA='Perda/Extravio'))[1], 'criminal_risk_excluded')
        self.assertEqual(prepare_event(fixture(CIDADE='Santos'))[1], 'not_confirmed_capital')
        self.assertEqual(prepare_event(fixture(LATITUDE=-20.5))[1], 'outside_capital_envelope')
        event = fixture()
        event['criminal_risk_excluded'] = None
        self.assertEqual(prepare_event(event)[1], 'criminal_risk_excluded')
        event = fixture()
        event['location_observations'].append(dict(event['location_observations'][0], latitude=-23.551))
        self.assertEqual(prepare_event(event)[1], 'conflicting_valid_locations')
        event = fixture()
        event['location_observations'].append(dict(event['location_observations'][0]))
        self.assertIsNone(prepare_event(event)[1])
        event['location_observations'].append({'latitude': None, 'longitude': None, 'location_quality': 'MISSING', 'record_count': 1})
        self.assertEqual(prepare_event(event)[0]['ignored_location_observations'], 1)

    def test_temporal_conflict_does_not_choose_first(self):
        event = fixture()
        event['occurrence_time_values'] = [time(10), time(11)]
        result, reason = prepare_event(event)
        self.assertIsNone(reason)
        self.assertTrue(result['temporal_conflict'])
        self.assertIsNone(result['occurrence_time'])
        self.assertEqual(result['time_precision'], 'UNKNOWN')

    def test_aggregation_and_categories(self):
        events = [fixture(1), fixture(2, RUBRICA='Roubo (art. 157)', HORA_OCORRENCIA=None, DESCR_PERIODO='A noite', DESCR_CONDUTA='Veículo')]
        rows = [spatial_row(prepare_event(e)[0], 9) for e in events]
        cells = aggregate_cells(rows, 9)
        self.assertEqual(cells, aggregate_cells(list(reversed(rows)), 9))
        self.assertEqual(len(cells), 1)
        self.assertEqual(cells[0]['total_events'], 2)
        self.assertEqual(cells[0]['phone_theft_events'], 1)
        self.assertEqual(cells[0]['phone_robbery_events'], 1)
        self.assertEqual(cells[0]['robbery_share'], .5)
        self.assertEqual(cells[0]['exact_time_events'], 1)
        self.assertEqual(cells[0]['period_only_events'], 1)
        self.assertEqual(cells[0]['vehicle_context_events'], 1)
        with self.assertRaises(ValueError):
            aggregate_cells(rows + [rows[0]], 9)

    def test_metrics(self):
        metrics = resolution_metrics([{'total_events': n} for n in (1, 2, 5, 12)], 9)
        self.assertEqual(metrics['occupied_cells'], 4)
        self.assertEqual(metrics['median'], 3.5)
        self.assertEqual(metrics['singleton_cells'], 1)
        self.assertEqual(metrics['few_cells'], 3)
        self.assertAlmostEqual(metrics['p90'], 9.9)
        self.assertAlmostEqual(metrics['p95'], 10.95)
        self.assertEqual(percentile([1], .95), 1)
        for resolution in (-1, 16, True):
            with self.assertRaises(ValueError):
                coordinates_to_cell(-23, -46, resolution)

    def test_parquet_roundtrip_and_determinism(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source, output, report = root/'canonical.parquet', root/'spatial', root/'report.md'
            pq.write_table(pa.Table.from_pylist([fixture(1), fixture(2, RUBRICA='Roubo (art. 157)'), fixture(3, LATITUDE=None)], schema=event_schema()), source)
            before = fingerprint(source)
            run(source, output, report)
            hashes = {p.name: fingerprint(p) for p in output.iterdir()}
            initial_report = report.read_bytes()
            populations = []
            for resolution in (8,9,10):
                rows = pq.read_table(output/f'cellphone_spatial_events_r{resolution}.parquet').to_pylist()
                populations.append({r['event_id'] for r in rows})
                self.assertEqual(len(rows), 2)
                self.assertTrue(all(h3.get_resolution(r['h3_cell']) == resolution for r in rows))
            self.assertEqual(populations[0], populations[1])
            self.assertEqual(populations[1], populations[2])
            run(source, output, report)
            self.assertEqual(hashes, {p.name: fingerprint(p) for p in output.iterdir()})
            self.assertEqual(initial_report, report.read_bytes())
            self.assertEqual(before, fingerprint(source))


if __name__ == '__main__':
    unittest.main()
