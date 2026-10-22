"""Artificial rolling-origin data: no real SSP records in fixtures."""

from contextlib import redirect_stdout
from copy import deepcopy
from datetime import date, datetime, time
import io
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
from risk.champion_selection import qualifies, recommendations, summarize_candidates
from risk.rolling_evaluation import distribution, distribution_losses, evaluate_spatial, evaluate_temporal, shrink_distribution
from risk.rolling_model import bucket_space, fit_origin, load_config, split_origin, time_bucket
from risk.run_backtest import ROOT, compute_backtest, run
from risk.run_v0 import digest_json
from spatial.h3_foundation import prepare_event, spatial_row


def fixtures():
    cells=[h3.latlng_to_cell(-23.50-i*.04,-46.60,9) for i in range(4)]
    events=[]
    for month in range(1,9):
        for day in (1,6,11,16,21,26):
            for cell_index,cell in enumerate(cells):
                for i in range(cell_index+1):
                    category='phone_theft' if cell_index==0 or i%2==0 else 'phone_robbery'
                    precision='EXACT' if day%2 else 'PERIOD_ONLY'
                    events.append({'event_id':f'fake-{month}-{day}-{cell_index}-{i}','h3_cell':cell,
                        'occurrence_date':date(2026,month,day),'report_date':date(2026,month,day),
                        'crime_category':category,'criminal_risk_excluded':False,'time_precision':precision,
                        'occurrence_time':time(8+cell_index) if precision=='EXACT' else None,
                        'occurrence_period':'A NOITE' if precision=='PERIOD_ONLY' else None})
    return events


class RollingLeakageTests(unittest.TestCase):
    def setUp(self):
        self.events=fixtures()
        self.config=load_config()

    def test_each_origin_respects_occurrence_and_registration_cut(self):
        late=self.events[0]|{'event_id':'late','occurrence_date':date(2026,3,31),'report_date':date(2026,5,1)}
        for origin in self.config['origins']:
            train,_,_=split_origin(self.events+[late],origin,self.config)
            cutoff=date.fromisoformat(origin['train_end'])
            self.assertTrue(all(e['occurrence_date']<=cutoff and e['report_date']<=cutoff for e in train))
            self.assertEqual(any(e['event_id']=='late' for e in train),cutoff>=late['report_date'])
            bad=train+[late|{'event_id':'bad','report_date':date(2027,1,1)}]
            with self.assertRaises(ValueError):
                fit_origin(bad,origin,self.config)

    def test_future_attributes_and_cells_cannot_change_previous_models(self):
        for origin in self.config['origins']:
            train,_,_=split_origin(self.events,origin,self.config)
            expected=digest_json(fit_origin(train,origin,self.config))
            altered=[]
            for event in self.events:
                if event['occurrence_date']>date.fromisoformat(origin['train_end']):
                    altered.append(event|{'h3_cell':h3.latlng_to_cell(-23.8,-46.8,9),'crime_category':'phone_robbery',
                                          'time_precision':'EXACT','occurrence_time':time(23)})
                else:
                    altered.append(event)
            altered.append(self.events[-1]|{'event_id':'new-future-event','h3_cell':h3.latlng_to_cell(-23.9,-46.8,9)})
            changed,_,_=split_origin(altered,origin,self.config)
            self.assertEqual(expected,digest_json(fit_origin(changed,origin,self.config)))

    def test_prior_quantiles_and_support_are_refit_not_inherited(self):
        first,last=self.config['origins'][0],self.config['origins'][-1]
        a=fit_origin(split_origin(self.events,first,self.config)[0],first,self.config)
        b=fit_origin(split_origin(self.events,last,self.config)[0],last,self.config)
        self.assertNotEqual(a['targets']['total']['views']['r8_parent']['train_quantiles'],b['targets']['total']['views']['r8_parent']['train_quantiles'])
        for model in (a,b):
            totals=model['targets']
            self.assertAlmostEqual(model['global_robbery_prior'],totals['phone_robbery']['training_events']/model['training_events'])
            empty_category_cell=self.events[0]['h3_cell']
            self.assertNotIn(empty_category_cell,totals['phone_robbery']['views']['r9_native']['scores']['volume_rank'])

    def test_confidence_is_category_specific_and_models_do_not_use_hierarchy(self):
        result,artifacts=compute_backtest(self.events,self.config,audit_sql=False)
        evidence=artifacts['cell_evidence'][0]
        for row in evidence:
            self.assertEqual(row['confidence'],'MEDIUM' if row['sample_support'] else 'LOW')
        self.assertTrue(all(r['view'] in ('r8_parent','r9_native') for r in result['spatial_metrics']))
        self.assertTrue(all('composition' not in r['scenario'] for r in result['spatial_metrics']))
        self.assertTrue(all(r['future_events_in_cohort']+r['unsupported_future_events']==r['total_future_events'] for r in result['spatial_metrics']))

    def test_empty_training_and_constant_outcomes_never_qualify(self):
        empty,_=compute_backtest([],self.config,audit_sql=False)
        self.assertTrue(all(r['spearman'] is None for r in empty['spatial_metrics']))
        self.assertTrue(all(r['recommendation']=='KEEP_CHAMPION' for r in empty['recommendations']))

    def test_reordering_events_and_origins_preserves_frozen_models(self):
        result,artifacts=compute_backtest(self.events,self.config,audit_sql=False)
        reordered,other=compute_backtest(list(reversed(self.events)),self.config,audit_sql=False)
        self.assertEqual(result,reordered)
        for name in artifacts:
            self.assertEqual(artifacts[name][0],other[name][0])
        reverse_config=deepcopy(self.config)
        reverse_config['origins'].reverse()
        reversed_origins,_=compute_backtest(self.events,reverse_config,audit_sql=False)
        self.assertEqual({r['window']:r['frozen_model_sha256'] for r in result['origins']},
                         {r['window']:r['frozen_model_sha256'] for r in reversed_origins['origins']})


class TemporalForecastTests(unittest.TestCase):
    def test_distribution_loss_and_smoothing_known_values(self):
        reference=distribution({'a':3,'b':1},['a','b'],.5)
        self.assertAlmostEqual(sum(reference.values()),1)
        estimate=shrink_distribution({'a':1},reference,20)
        self.assertAlmostEqual(estimate['a'],(1+20*.7)/21)
        ll,tv=distribution_losses({'a':.5,'b':.5},{'a':2,'b':2})
        self.assertAlmostEqual(ll,0.6931471805599453)
        self.assertEqual(tv,0)
        self.assertEqual(distribution_losses(reference,{}),(None,None))

    def test_separate_streams_and_future_unknown_period_has_fixed_bucket(self):
        config=load_config()
        event=fixtures()[0]
        self.assertEqual(time_bucket(event,'EXACT',config),'8')
        with self.assertRaises(ValueError):
            time_bucket(event,'PERIOD_ONLY',config)
        self.assertEqual(time_bucket(event|{'time_precision':'PERIOD_ONLY','occurrence_period':'UNSEEN'},'PERIOD_ONLY',config),'__OTHER__')
        self.assertEqual(len(bucket_space('EXACT',config)),24)
        self.assertEqual(len(bucket_space('PERIOD_ONLY',config)),5)

    def test_temporal_evaluation_is_read_only_and_reconciles_fallback(self):
        config=load_config(); origin=config['origins'][0]
        train,future,_=split_origin(fixtures(),origin,config)
        model=fit_origin(train,origin,config)
        before=digest_json(model)
        metrics=evaluate_temporal(model,future,origin,config)
        for row in metrics:
            self.assertEqual(row['evaluated_events'],row['local_future_events']+row['global_fallback_events'])
            self.assertEqual(row['future_events'],row['evaluated_events']+row['unscored_future_events'])
            if row['local_ll'] is not None:
                self.assertGreaterEqual(row['local_ll'],0)
        self.assertEqual(before,digest_json(model))
        with self.assertRaises(ValueError):
            evaluate_spatial(model,train,origin,config)


class ChampionSelectionTests(unittest.TestCase):
    def metrics(self,deltas):
        rows=[]
        for i,(rho,capture) in enumerate(deltas):
            base={'view':'r8_parent','target':'total','window':str(i),'scenario':'volume_rank','spearman':.5,
                  'top_10_capture_percentage':20,'top_20_capture_percentage':30,'top_30_capture_percentage':40,
                  'future_coverage_percentage':80,'supported_cells':50,'unsupported_future_events':20,'future_events_in_cohort':80}
            rows += [base,base|{'scenario':'recency_90','spearman':.5+rho,'top_20_capture_percentage':30+capture}]
        return rows

    def test_consistent_gain_qualifies_and_no_automatic_promotion(self):
        config=load_config()
        summary=summarize_candidates(self.metrics([(.01,.2)]*5),config)
        candidate=next(s for s in summary if s['candidate']=='recency_90')
        self.assertTrue(candidate['eligible'])
        recommendation=recommendations(summary,config)[0]
        self.assertEqual(recommendation['champion'],'r8_parent/volume_rank')
        self.assertEqual(recommendation['recommendation'],'RECOMMEND_CHALLENGER_FOR_REVIEW')

    def test_good_average_cannot_hide_severe_window_loss(self):
        config=load_config()
        summary=summarize_candidates(self.metrics([(.1,2)]*4+[(-.04,-2)]),config)
        candidate=next(s for s in summary if s['candidate']=='recency_90')
        self.assertGreater(candidate['metrics']['spearman']['delta']['mean'],0)
        self.assertFalse(candidate['eligible'])
        self.assertIn('SEVERE_RANK_LOSS',candidate['rejection_reasons'])
        self.assertIn('SEVERE_CAPTURE_LOSS',candidate['rejection_reasons'])

    def test_ties_or_incomplete_windows_keep_champion(self):
        config=load_config()
        for deltas in ([(0,0)]*5,[(.1,2)]*4):
            summaries=summarize_candidates(self.metrics(deltas),config)
            self.assertFalse(next(s for s in summaries if s['candidate']=='recency_90')['eligible'])
            self.assertEqual(recommendations(summaries,config)[0]['recommendation'],'KEEP_CHAMPION')


class RollingPipelineTests(unittest.TestCase):
    def test_artificial_parquet_end_to_end_determinism_and_input_preservation(self):
        with TemporaryDirectory(dir=ROOT/'data/processed') as data_dir, TemporaryDirectory(dir=ROOT/'reports') as report_dir:
            data=Path(data_dir); (data/'spatial').mkdir()
            originals=[]
            for event in fixtures():
                lat,lon=h3.cell_to_latlng(event['h3_cell'])
                originals.append({'event_id':event['event_id'],'capital_status':'CONFIRMED','city_normalized_values':['SAO PAULO'],
                    'criminal_risk_excluded':False,'crime_ambiguous':False,'crime_category':event['crime_category'],
                    'location_observations':[{'latitude':lat,'longitude':lon,'location_quality':'VALID','record_count':1}],
                    'field_null_counts':[('report_datetime',0)],'occurrence_date_values':[event['occurrence_date']],
                    'occurrence_time_values':[event['occurrence_time']] if event['occurrence_time'] else [],
                    'occurrence_period_values':[event['occurrence_period']] if event['occurrence_period'] else [],
                    'time_precision_values':[event['time_precision']],'vehicle_context':False,
                    'report_datetime_values':[datetime.combine(event['report_date'],time(23,59,59))],'occurrence_year_values':[2026]})
            schema=pa.schema([event_schema().field(k) for k in originals[0]])
            canonical=data/'cellphone_events_sp_capital.parquet'
            spatial=data/'spatial/cellphone_spatial_events_r9.parquet'
            pq.write_table(pa.Table.from_pylist(originals,schema=schema),canonical)
            pq.write_table(pa.Table.from_pylist([spatial_row(prepare_event(e)[0],9) for e in originals]),spatial)
            before=[fingerprint(canonical),fingerprint(spatial)]
            report=Path(report_dir)/'backtest.md'
            with redirect_stdout(io.StringIO()):
                result=run(data,data/'output',report)
            output_hashes={p.name:fingerprint(p) for p in (data/'output').iterdir()}
            report_hash=fingerprint(report)
            with redirect_stdout(io.StringIO()):
                rerun=run(data,data/'output',report)
            self.assertEqual(result,rerun)
            self.assertEqual(output_hashes,{p.name:fingerprint(p) for p in (data/'output').iterdir()})
            self.assertEqual(report_hash,fingerprint(report))
            self.assertEqual(before,[fingerprint(canonical),fingerprint(spatial)])
            self.assertNotIn('fake-1-',report.read_text(encoding='utf-8'))
            self.assertNotIn(fixtures()[0]['h3_cell'],report.read_text(encoding='utf-8'))


if __name__=='__main__':
    unittest.main()
