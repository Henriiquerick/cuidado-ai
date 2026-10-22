"""Artificial data only: mathematical, leakage, hierarchy and output invariants."""

from contextlib import redirect_stdout
from copy import deepcopy
from datetime import date, datetime, time, timedelta
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import h3
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from discovery.analyze_cellphones import fingerprint
from normalization.schemas import event_schema
from risk.evaluation import evaluate
from risk.math_utils import average_ranks, decayed_weight, fractional_band, log_positions, percentile_positions, smoothed_share, spearman
from risk.model import fit_model, load_config, summarize, temporal_context
from risk.run_v0 import ROOT, assign_split, digest_json, run
from risk.schemas import assessment_schema, scenario_schema
from spatial.h3_foundation import prepare_event, spatial_row


def artificial_events():
    parent=h3.latlng_to_cell(-23.55,-46.63,8)
    children=sorted(h3.cell_to_children(parent,9))
    other=h3.latlng_to_cell(-23.70,-46.70,9)
    rows=[]
    for i in range(104):
        day=date(2026,1,1)+timedelta(days=2*(i%60))
        cell=children[0] if i<60 else children[1] if i<64 else other
        if i>=64:
            day=date(2026,3,1)
        rows.append({'event_id':f'artificial-{i}','h3_cell':cell,'occurrence_date':day,
                     'report_date':day,'crime_category':'phone_theft' if i<30 else 'phone_robbery',
                     'criminal_risk_excluded':False,'time_precision':'EXACT',
                     'occurrence_time':time(12),'occurrence_period':None})
    return rows


class RiskMathTests(unittest.TestCase):
    def test_rank_ties_and_constant_input(self):
        self.assertEqual(average_ranks([2,1,2]),[2.5,1,2.5])
        self.assertEqual(percentile_positions([7,7]),[50,50])
        self.assertEqual(spearman([1,2,3],[9,4,1]),-1)
        self.assertIsNone(spearman([1,1],[1,2]))
        self.assertIsNone(spearman([],[]))
        self.assertAlmostEqual(spearman([1,2,2],[1,3,2]),0.8660254037844387)

    def test_tie_fraction_has_no_outcome_tiebreak(self):
        self.assertEqual(fractional_band([50,50],[2,18],0,.1),{'weighted_cells':.2,'future_events':2.0})
        counts=[3,8,2,17]
        bands=[fractional_band([4,3,3,1],counts,i/10,(i+1)/10)['future_events'] for i in range(10)]
        self.assertAlmostEqual(sum(bands),sum(counts))
        self.assertEqual(fractional_band([50,50],[18,2],0,.1)['future_events'],2)

    def test_composition_prior_contracts_small_samples(self):
        self.assertEqual(smoothed_share(0,0,.4,20),.4)
        self.assertAlmostEqual(smoothed_share(1,1,.4,20),9/21)
        self.assertGreater(smoothed_share(100,100,.4,20),smoothed_share(1,1,.4,20))
        with self.assertRaises(ValueError):
            smoothed_share(3,2,.4,20)

    def test_recency_and_log_bounds(self):
        self.assertEqual(decayed_weight(0,30),1)
        self.assertEqual(decayed_weight(30,30),.5)
        with self.assertRaises(ValueError):
            decayed_weight(-1,30)
        values=log_positions([1,10,100,100000],.75)
        self.assertEqual(values,sorted(values))
        self.assertTrue(all(0<=v<=100 for v in values))
        self.assertEqual(values[-1],100)


class RiskModelTests(unittest.TestCase):
    def setUp(self):
        self.config=load_config()
        self.events=artificial_events()
        self.model=fit_model(self.events,self.config)

    def test_train_support_rejects_one_day_peak(self):
        self.assertTrue(summarize(self.events[:60],self.config)['sample_support'])
        self.assertFalse(summarize(self.events[64:],self.config)['sample_support'])

    def test_hierarchy_uses_logical_parent_and_conserves_allocation(self):
        parent=h3.cell_to_parent(self.events[0]['h3_cell'],8)
        rows=[r for r in self.model['views']['r9_hierarchy'] if h3.cell_to_parent(r['h3_cell'],8)==parent]
        self.assertEqual(len(rows),h3.cell_to_children_size(parent,9))
        fallback=[r for r in rows if r['fallback_used']]
        self.assertTrue(fallback)
        for row in fallback:
            self.assertEqual(row['source_cell'],parent)
            self.assertAlmostEqual(row['spatial_volume_signal'],64/len(rows))
            self.assertEqual(row['sample_size'],64)
            self.assertIn('USED_PARENT_CELL',row['reasons'])
        # This is a comparison proxy, not a spatial total: native children and
        # parent allocations must never be summed as predicted counts.

    def test_unsupported_is_null_and_confidence_independent_of_index(self):
        rows=self.model['views']['r9_hierarchy']
        self.assertTrue(any(r['historical_risk_index'] is None for r in rows))
        for row in rows:
            if row['sample_support']:
                self.assertEqual(row['confidence'],'MEDIUM')
                self.assertTrue(0<=row['historical_risk_index']<=100)
            else:
                self.assertIsNone(row['historical_risk_index'])
                self.assertEqual(row['confidence'],'LOW')
        self.assertTrue(any(r['train_event_count']==0 and r['fallback_used'] for r in rows))

    def test_temporal_streams_stay_separate(self):
        self.model=fit_model(self.events[:64],self.config)
        cell=self.events[0]['h3_cell']
        self.assertEqual(temporal_context(self.model,cell,'EXACT',12,self.config)['source'],'LOCAL')
        self.assertEqual(temporal_context(self.model,cell,'PERIOD_ONLY','A NOITE',self.config)['source'],'NEUTRAL')
        self.assertEqual(temporal_context(self.model,cell,'UNKNOWN',12,self.config)['modifier'],1)
        small=self.events[60]['h3_cell']
        self.assertEqual(temporal_context(self.model,small,'EXACT',12,self.config)['source'],'PARENT')
        self.assertEqual(temporal_context(self.model,cell,'EXACT',3,self.config)['source'],'NEUTRAL')
        for row in self.model['views']['r9_hierarchy']:
            self.assertEqual(row['temporal_modifier'],1)

    def test_fit_rejects_future_and_registration_leakage(self):
        for changes in ({'occurrence_date':date(2026,7,1)}, {'report_date':date(2026,7,1)}, {'report_date':None}, {'criminal_risk_excluded':True}):
            events=deepcopy(self.events)
            events[0].update(changes)
            with self.assertRaises(ValueError):
                fit_model(events,self.config)
        with self.assertRaises(ValueError):
            fit_model(self.events+[self.events[0]],self.config)

    def test_category_support_does_not_inherit_total_support(self):
        events=deepcopy(self.events[:30])
        events[-1]['crime_category']='phone_robbery'
        model=fit_model(events,self.config)
        row=next(r for r in model['views']['r9_native'] if r['h3_cell']==events[0]['h3_cell'])
        self.assertIsNotNone(row['historical_risk_index'])
        self.assertIsNotNone(row['theft_index'])
        self.assertIsNone(row['robbery_index'])

    def test_mixed_time_streams_and_unknown_never_invent_hours(self):
        events=deepcopy(self.events[:60])
        for event in events[:30]:
            event.update(time_precision='PERIOD_ONLY',occurrence_time=None,occurrence_period='A NOITE')
        events[-1].update(time_precision='UNKNOWN',occurrence_time=None)
        model=fit_model(events,self.config)
        feature=model['features'][events[0]['h3_cell']]
        self.assertEqual(feature['time_counts']['EXACT'],{'12':29})
        self.assertEqual(feature['time_counts']['PERIOD_ONLY'],{'A NOITE':30})
        self.assertEqual(feature['precision_support']['UNKNOWN']['sample_size'],1)
        self.assertEqual(temporal_context(model,events[0]['h3_cell'],'PERIOD_ONLY','A NOITE',self.config)['source'],'LOCAL')

    def test_all_unsupported_can_be_serialized_with_explicit_schema(self):
        model=fit_model(self.events[64:],self.config)
        rows=[r for values in model['views'].values() for r in values]
        self.assertTrue(all(r['historical_risk_index'] is None for r in rows))
        table=pa.Table.from_pylist(rows,schema=assessment_schema())
        with TemporaryDirectory() as directory:
            path=Path(directory)/'unsupported.parquet'
            pq.write_table(table,path)
            self.assertEqual(pq.read_table(path).num_rows,len(rows))
            pq.write_table(pa.Table.from_pylist([],schema=scenario_schema()),Path(directory)/'empty.parquet')

    def test_future_cells_cannot_expand_training_universe(self):
        outside=h3.latlng_to_cell(-22.8,-47.0,9)
        future=[self.events[0]|{'h3_cell':outside,'occurrence_date':date(2026,8,1)}]
        frozen=digest_json(self.model)
        results=evaluate(self.model,future,self.config)
        for coverage in results['coverage']:
            self.assertEqual(coverage['future_events_outside_training_grid'],1)
            self.assertEqual(coverage['future_events_supported'],0)
        self.assertEqual(frozen,digest_json(self.model))

    def test_validation_rejects_training_dates_and_duplicate_outcomes(self):
        with self.assertRaises(ValueError):
            evaluate(self.model,self.events,self.config)
        event=self.events[0]|{'occurrence_date':date(2026,7,1)}
        with self.assertRaises(ValueError):
            evaluate(self.model,[event,event],self.config)

    def test_split_boundaries_and_late_registration(self):
        event=self.events[0]|{'occurrence_date':date(2026,6,30),'report_date':date(2026,6,30)}
        self.assertEqual(assign_split(event,self.config),'train')
        self.assertEqual(assign_split(event|{'report_date':date(2026,7,1)},self.config),'train_late_registration')
        self.assertEqual(assign_split(event|{'report_date':None},self.config),'train_missing_registration')
        self.assertEqual(assign_split(event|{'occurrence_date':date(2026,7,1)},self.config),'validation')
        self.assertEqual(assign_split(event|{'occurrence_date':date(2026,8,31)},self.config),'validation')
        self.assertEqual(assign_split(event|{'occurrence_date':date(2026,9,1)},self.config),'outside_windows')

    def test_reordering_and_validation_mutation_cannot_change_model(self):
        frozen=digest_json(self.model)
        self.assertEqual(frozen,digest_json(fit_model(list(reversed(self.events)),self.config)))
        future=[e|{'occurrence_date':date(2026,7,1),'event_id':'future-'+e['event_id']} for e in self.events]
        a=evaluate(self.model,future,self.config)
        b=evaluate(self.model,future[:1],self.config)
        self.assertNotEqual(a,b)
        self.assertEqual(frozen,digest_json(self.model))

    def test_native_rank_matches_count_and_validation_zeros_stay(self):
        future=[self.events[0]|{'occurrence_date':date(2026,7,1)}]
        results=evaluate(self.model,future,self.config)
        for view in ('r8_parent','r9_native'):
            metrics={r['scenario']:r for r in results['metrics'] if r['view']==view and r['cohort']=='supported' and r['target']=='total'}
            for key in ('spearman','top_10_capture_percentage','top_20_capture_percentage','top_30_capture_percentage'):
                self.assertEqual(metrics['volume_rank'][key],metrics['train_event_count'][key])
        for coverage in results['coverage']:
            self.assertEqual(coverage['future_events_supported']+coverage['future_events_unsupported']+coverage['future_events_outside_training_grid'],1)


class RiskPipelineTests(unittest.TestCase):
    def test_artificial_parquet_pipeline_and_byte_determinism(self):
        with TemporaryDirectory(dir=ROOT/'data/processed') as data_dir, TemporaryDirectory(dir=ROOT/'reports') as report_dir:
            data=Path(data_dir)
            (data/'spatial').mkdir()
            originals=[]
            for i in range(64):
                day=date(2026,1,1)+timedelta(days=i*2) if i<60 else date(2026,7,1)+timedelta(days=i-60)
                originals.append({'event_id':f'fixture-{i}','capital_status':'CONFIRMED','city_normalized_values':['SAO PAULO'],
                    'criminal_risk_excluded':False,'crime_ambiguous':False,'crime_category':'phone_theft' if i%2 else 'phone_robbery',
                    'location_observations':[{'latitude':-23.55,'longitude':-46.63,'location_quality':'VALID','record_count':1}],
                    'field_null_counts':[('report_datetime',0)],'occurrence_date_values':[day],'occurrence_time_values':[time(12)],
                    'occurrence_period_values':[],'time_precision_values':['EXACT'],'vehicle_context':False,
                    'report_datetime_values':[datetime.combine(day,time(13))],'occurrence_year_values':[2026]})
            spatial=[spatial_row(prepare_event(e)[0],9) for e in originals]
            schema=pa.schema([event_schema().field(name) for name in originals[0]])
            pq.write_table(pa.Table.from_pylist(originals,schema=schema),data/'cellphone_events_sp_capital.parquet')
            pq.write_table(pa.Table.from_pylist(spatial),data/'spatial/cellphone_spatial_events_r9.parquet')
            source_hash=fingerprint(data/'cellphone_events_sp_capital.parquet')
            report=Path(report_dir)/'report.md'
            with redirect_stdout(io.StringIO()):
                result=run(data,data/'output',report)
            self.assertEqual(result['training_events'],60)
            self.assertEqual(result['validation_events'],4)
            before={p.name:fingerprint(p) for p in (data/'output').iterdir()}
            report_hash=fingerprint(report)
            with redirect_stdout(io.StringIO()):
                run(data,data/'output',report)
            self.assertEqual(before,{p.name:fingerprint(p) for p in (data/'output').iterdir()})
            self.assertEqual(report_hash,fingerprint(report))
            self.assertEqual(source_hash,fingerprint(data/'cellphone_events_sp_capital.parquet'))
            self.assertNotIn(spatial[0]['h3_cell'],report.read_text(encoding='utf-8'))
            self.assertNotIn('fixture-0',report.read_text(encoding='utf-8'))
            # Change held-out outcomes and check the frozen fitting artifact is identical.
            frozen=json.loads((data/'output/manifest.json').read_text(encoding='utf-8'))['frozen_training_model_sha256']
            originals[-1]['crime_category']='phone_robbery' if originals[-1]['crime_category']=='phone_theft' else 'phone_theft'
            spatial[-1]=spatial_row(prepare_event(originals[-1])[0],9)
            pq.write_table(pa.Table.from_pylist(originals,schema=schema),data/'cellphone_events_sp_capital.parquet')
            pq.write_table(pa.Table.from_pylist(spatial),data/'spatial/cellphone_spatial_events_r9.parquet')
            with redirect_stdout(io.StringIO()):
                changed=run(data,data/'output',report)
            self.assertNotEqual(result['composition_validation'],changed['composition_validation'])
            self.assertEqual(frozen,json.loads((data/'output/manifest.json').read_text(encoding='utf-8'))['frozen_training_model_sha256'])


if __name__=='__main__':
    unittest.main()
