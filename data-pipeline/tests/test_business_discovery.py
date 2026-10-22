"""SQL/business discovery tests using artificial events only."""

from collections import Counter
from contextlib import closing
from datetime import date, time
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint
from normalization.cellphones import normalize_record, aggregate_event
from normalization.schemas import event_schema
from spatial.h3_foundation import prepare_event, spatial_row
from spatial.analyze_h3 import spatial_schema
from spatial.business_discovery import initialize, analyze, validate, run


def sql_rows():
    rows = []
    for i in range(20):
        rows.append((f'a{i}', 'direct-a', 'r9-a', 'parent-a', '2026-01-01', 2026, 0,
                     'phone_theft', 'EXACT', 0))
    for i in range(20):
        rows.append((f'b{i}', 'direct-b', f'r9-b{i%2}', 'parent-b', f'2026-{1+i//10:02d}-{1+i%10:02d}',
                     2026, 0, 'phone_robbery', 'PERIOD_ONLY', 1))
    for i in range(10):
        rows.append((f'c{i}', 'direct-c', 'r9-c', 'parent-c', f'2026-02-{i+1:02d}', 2026, 0,
                     'phone_theft', 'UNKNOWN', 0))
    rows.extend([
        ('old', 'other', 'other', 'other', '2025-01-01', 2025, 0, 'phone_theft', 'EXACT', 0),
        ('excluded', 'other', 'other', 'other', '2026-01-01', 2026, 1, 'phone_theft', 'EXACT', 0),
        ('lost', 'other', 'other', 'other', '2026-01-01', 2026, 0, 'lost_or_misplaced', 'EXACT', 0),
    ])
    return rows


class BusinessSQLTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(':memory:')
        initialize(self.connection, sql_rows())
        self.results = analyze(self.connection)

    def tearDown(self):
        self.connection.close()

    def test_population_filter_and_reconciliation(self):
        pop = self.results['population']
        self.assertEqual(pop['events'], 50)
        self.assertEqual((pop['theft'],pop['robbery']), (30,20))
        self.assertEqual((pop['exact'],pop['period_only'],pop['unknown']), (20,20,10))
        validate(self.connection, self.results)

    def test_temporal_concentration_despite_volume(self):
        a = dict(self.connection.execute("SELECT * FROM cell_metrics WHERE layer='r8_direct' AND h3_cell='direct-a'").fetchone())
        b = dict(self.connection.execute("SELECT * FROM cell_metrics WHERE layer='r8_direct' AND h3_cell='direct-b'").fetchone())
        self.assertEqual(a['total_events'],b['total_events'])
        self.assertEqual((a['active_days'],a['active_months'],a['max_events_single_day']),(1,1,20))
        self.assertEqual(a['events_per_active_day'],20)
        self.assertEqual(a['temporal_screen_pass'],0)
        self.assertEqual(a['concentrated_in_few_days'],1)
        self.assertEqual((b['active_days'],b['active_months'],b['max_events_single_day']),(20,2,1))
        self.assertEqual(b['events_per_active_day'],1)
        self.assertEqual(b['temporal_screen_pass'],1)
        self.assertEqual(b['robbery_share'],1)

    def test_quantiles_strict_cutoffs_and_sample_boundaries(self):
        q = {r['label']:r['events_per_cell'] for r in self.results['distribution'] if r['layer']=='r8_direct'}
        self.assertEqual((q['min'],q['p25'],q['median'],q['max']),(10,15,20,20))
        sparse = next(r for r in self.results['sparse_cells'] if r['layer']=='r8_direct' and r['strictly_below']==20)
        self.assertEqual(sparse['cells'],1)
        self.assertEqual(sparse['events'],10)
        sample = next(r for r in self.results['sample_sizes'] if r['layer']=='r8_direct' and r['minimum_sample_size']==20)
        self.assertEqual(sample['retained_cells'],2)
        self.assertEqual(sample['events_percentage'],80)
        self.assertEqual(sample['temporal_pass_cells'],1)
        self.assertEqual(sample['temporal_events_percentage'],40)

    def test_hierarchy_uses_true_parent_not_direct_cell(self):
        rows = [r for r in self.results['hierarchy'] if r['minimum_sample_size']==20 and r['scenario']=='with_temporal_screen']
        by_choice = {r['choice']:r for r in rows}
        self.assertEqual(by_choice['parent_r8']['events'],20)
        self.assertEqual(by_choice['parent_r8']['r9_cells'],2)
        self.assertEqual(by_choice['insufficient_support']['events'],30)
        self.assertEqual(sum(r['events'] for r in rows),50)

    def test_single_cell_quantiles_and_empty_selection(self):
        with closing(sqlite3.connect(':memory:')) as con:
            initialize(con,[sql_rows()[0]])
            result = analyze(con)
            self.assertTrue(all(r['events_per_cell']==1 for r in result['distribution']))
        with closing(sqlite3.connect(':memory:')) as con:
            initialize(con,[])
            with self.assertRaisesRegex(ValueError,'No eligible'):
                analyze(con)

    def test_sql_is_deterministic_under_reordering(self):
        with closing(sqlite3.connect(':memory:')) as other:
            initialize(other,list(reversed(sql_rows())))
            self.assertEqual(self.results,analyze(other))


class BusinessIntegrationTests(unittest.TestCase):
    def test_parquet_lineage_hashes_and_report_privacy(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            processed, output, report = root/'processed',root/'business',root/'report.md'
            (processed/'spatial').mkdir(parents=True)
            canonical, rows8, rows9 = [],[],[]
            for i,year in enumerate((2026,2026,2025)):
                raw = {'NOME_DELEGACIA':'SYNTHETIC','ANO_BO':2026,'NUM_BO':str(i),'CIDADE':'S.PAULO',
                       'RUBRICA':'Furto (art. 155)','DATA_OCORRENCIA_BO':date(year,1,i+1),
                       'HORA_OCORRENCIA':time(10),'LATITUDE':-23.55,'LONGITUDE':-46.63}
                event = aggregate_event([normalize_record(raw,'synthetic.xlsx','test-hash','DATA',i+2)])
                canonical.append(event)
                prepared,_ = prepare_event(event)
                rows8.append(spatial_row(prepared,8))
                rows9.append(spatial_row(prepared,9))
            pq.write_table(pa.Table.from_pylist(canonical,schema=event_schema()),processed/'cellphone_events_sp_capital.parquet')
            for resolution,rows in ((8,rows8),(9,rows9)):
                pq.write_table(pa.Table.from_pylist(rows,schema=spatial_schema()),processed/f'spatial/cellphone_spatial_events_r{resolution}.parquet')
            inputs = {p:fingerprint(p) for p in processed.rglob('*.parquet')}
            result = run(processed,output,report)
            self.assertEqual(result['population']['events'],2)
            first_report = report.read_bytes()
            self.assertNotIn(rows8[0]['h3_cell'],first_report.decode())
            self.assertNotIn(rows9[0]['event_id'],first_report.decode())
            self.assertTrue(first_report.decode().strip().endswith('|'))
            hashes = {p.name:fingerprint(p) for p in output.iterdir()}
            run(processed,output,report)
            self.assertEqual(first_report,report.read_bytes())
            self.assertEqual(hashes,{p.name:fingerprint(p) for p in output.iterdir()})
            self.assertEqual(inputs,{p:fingerprint(p) for p in inputs})
            # A stale/mismatched spatial layer must fail instead of silently intersecting IDs.
            pq.write_table(pa.Table.from_pylist(rows9[:-1],schema=spatial_schema()),processed/'spatial/cellphone_spatial_events_r9.parquet')
            with self.assertRaisesRegex(ValueError,'same event population'):
                run(processed,output,report)


if __name__ == '__main__':
    unittest.main()
