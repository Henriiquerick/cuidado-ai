"""Reproduce the offline train/validation experiment without editing source data."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import date
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import h3
import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint
from risk.evaluation import evaluate, future_counts
from risk.model import CONFIG_PATH, fit_model, load_config, temporal_context
from risk.report import render_report
from risk.schemas import assessment_schema, scenario_schema, temporal_profile_schema
from spatial.h3_foundation import prepare_event, spatial_row

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT/'sql/risk'
INPUT_NAMES = ('cellphone_events_sp_capital.parquet','spatial/cellphone_spatial_events_r9.parquet')
CANONICAL_COLUMNS = ['event_id','capital_status','city_normalized_values','criminal_risk_excluded','crime_ambiguous',
    'crime_category','location_observations','field_null_counts','occurrence_date_values','occurrence_time_values',
    'occurrence_period_values','time_precision_values','vehicle_context','report_datetime_values','occurrence_year_values']


def canonical_json(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n'


def digest_json(value):
    return hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()


def assign_split(event, config):
    day = event['occurrence_date']
    if day is None:
        return 'unknown_occurrence_date'
    if date.fromisoformat(config['train_start']) <= day <= date.fromisoformat(config['train_end']):
        if event['report_date'] is None:
            return 'train_missing_registration'
        if event['report_date'] < day:
            return 'train_inconsistent_registration'
        if event['report_date'] > date.fromisoformat(config['train_end']):
            return 'train_late_registration'
        return 'train'
    if date.fromisoformat(config['validation_start']) <= day <= date.fromisoformat(config['validation_end']):
        return 'validation'
    return 'outside_windows'


def load_events(processed_dir, config):
    originals = pq.read_table(processed_dir/INPUT_NAMES[0],columns=CANONICAL_COLUMNS).to_pylist()
    canonical = {e['event_id']:e for e in originals}
    spatial = pq.read_table(processed_dir/INPUT_NAMES[1]).to_pylist()
    if len(canonical)!=len(originals) or None in canonical:
        raise ValueError('Canonical event IDs must be unique and present.')
    seen, events = set(),[]
    for row in sorted(spatial,key=lambda r:r['event_id']):
        if row['event_id'] in seen or row['event_id'] not in canonical:
            raise ValueError('Duplicate or unmatched spatial event.')
        seen.add(row['event_id'])
        original=canonical[row['event_id']]
        prepared,reason=prepare_event(original)
        if reason or spatial_row(prepared,9)!=row:
            raise ValueError('Spatial/canonical eligibility or attribute mismatch; regenerate Sprint 1.4.')
        day=row['occurrence_date']
        if day and original['occurrence_year_values'] != [day.year]:
            raise ValueError('Non-consensual occurrence year.')
        reports=original['report_datetime_values']
        report_day=(max(reports).date() if reports and not dict(original['field_null_counts']).get('report_datetime',0) else None)
        event=row|{'report_date':report_day,'criminal_risk_excluded':False}
        event['split']=assign_split(event,config)
        events.append(event)
    return events


def sql_audit(events, config):
    with closing(sqlite3.connect(':memory:')) as connection:
        connection.row_factory=sqlite3.Row
        connection.executescript((SQL_DIR/'00_events.sql').read_text(encoding='utf-8'))
        connection.executemany('INSERT INTO events VALUES (?,?,?,?,?,?,?,?)',[
            (e['event_id'],e['h3_cell'],h3.cell_to_parent(e['h3_cell'],8),
             e['occurrence_date'].isoformat() if e['occurrence_date'] else None,
             e['report_date'].isoformat() if e['report_date'] else None,
             e['crime_category'],e['time_precision'],e['split']) for e in events])
        audit={name:[dict(row) for row in connection.execute((SQL_DIR/file).read_text(encoding='utf-8'),config)]
               for name,file in [('population','01_population.sql'),('future_cells','02_future_cells.sql'),
                                 ('precision','03_precision.sql'),('leakage','04_train_audit.sql')]}
        if audit['leakage'][0]['leakage_rows']:
            raise RuntimeError('SQL temporal leakage audit failed.')
    validation=[e for e in events if e['split']=='validation']
    for layer,resolution in [('r8_parent',8),('r9',9)]:
        for category in ('phone_theft','phone_robbery'):
            observed={r['h3_cell']:r['events'] for r in audit['future_cells'] if r['layer']==layer and r['crime_category']==category}
            if observed!=dict(future_counts(validation,resolution,category)):
                raise RuntimeError('SQL/Python validation counts disagree.')
    del audit['future_cells']
    return audit


def temporal_diagnostics(model, config):
    rows=[]
    for view,assessments in model['views'].items():
        for precision in ('EXACT','PERIOD_ONLY'):
            routing=Counter()
            # Routing depends on precision sample support, not on the selected bucket.
            bucket=next(iter(model['global_features']['time_counts'][precision]),None)
            if bucket is None:
                routing['NEUTRAL']=len(assessments)
            else:
                for assessment in assessments:
                    result=temporal_context(model,assessment['h3_cell'],precision,bucket,config)
                    routing[result['source']]+=1
            rows.append({'view':view,'precision':precision,**{level:routing[level] for level in ('LOCAL','PARENT','GLOBAL','NEUTRAL')}})
    profiles=[]
    for cell,f in model['features'].items():
        for precision in ('EXACT','PERIOD_ONLY'):
            for bucket,count in sorted(f['time_counts'][precision].items()):
                profiles.append({'h3_cell':cell,'resolution':h3.get_resolution(cell),'precision':precision,'bucket':bucket,
                                 'train_events':count,'precision_sample_size':f['precision_support'][precision]['sample_size'],
                                 'precision_sample_support':f['precision_support'][precision]['sample_support']})
    return rows,profiles


def validate_model(model, evaluation, config):
    for view,rows in model['views'].items():
        ids=[r['h3_cell'] for r in rows]
        if len(ids)!=len(set(ids)):
            raise RuntimeError('Duplicate assessment cell.')
        for row in rows:
            if (row['historical_risk_index'] is not None)!=row['sample_support']:
                raise RuntimeError('Unsupported cells must have null index.')
            for key in ('historical_risk_index','theft_index','robbery_index'):
                if row[key] is not None and not 0<=row[key]<=100:
                    raise RuntimeError('Relative index outside [0,100].')
            if row['fallback_used'] and row['source_cell']!=h3.cell_to_parent(row['h3_cell'],8):
                raise RuntimeError('Fallback did not use the logical parent.')
            if row['sample_support'] and abs(sum(row['time_precision_coverage'].values())-1)>1e-12:
                raise RuntimeError('Time coverage reconciliation failed.')
    for metric in evaluation['metrics']:
        if metric['cells'] and metric['spearman'] is not None and not -1.000000001<=metric['spearman']<=1.000000001:
            raise RuntimeError('Invalid rank correlation.')
    for coverage in evaluation['coverage']:
        if sum(coverage[key] for key in ('future_events_outside_training_grid','future_events_unsupported','future_events_supported'))!=evaluation['validation_events']:
            raise RuntimeError('Validation coverage lost or duplicated events.')


def run(processed_dir=ROOT/'data/processed', output_dir=ROOT/'data/processed/risk/v0',
        report_path=ROOT/'reports/cellphones_2026_risk_engine_v0.md', config_path=CONFIG_PATH):
    processed_dir,output_dir,report_path=map(lambda p:Path(p).resolve(),(processed_dir,output_dir,report_path))
    if not output_dir.is_relative_to((ROOT/'data/processed').resolve()):
        raise ValueError('Experimental outputs must remain under ignored data/processed/.')
    if not report_path.is_relative_to((ROOT/'reports').resolve()) or report_path.suffix!='.md':
        raise ValueError('Use a Markdown report under data-pipeline/reports/.')
    config=load_config(config_path)
    input_hashes={name:fingerprint(processed_dir/name) for name in INPUT_NAMES}
    events=load_events(processed_dir,config)
    audit=sql_audit(events,config)
    train=[e for e in events if e['split']=='train']
    validation=[e for e in events if e['split']=='validation']
    if not validation:
        raise ValueError('Validation population is empty.')
    model=fit_model(train,config)
    frozen_hash=digest_json(model)
    evaluation=evaluate(model,validation,config)
    if digest_json(model)!=frozen_hash:
        raise RuntimeError('Evaluation mutated the frozen training model.')
    evaluation['validation_events']=len(validation)
    evaluation['training_events']=len(train)
    evaluation['global_train_robbery_share']=model['global_robbery_share']
    evaluation['audit']=audit
    evaluation['temporal_routing'],profiles=temporal_diagnostics(model,config)
    validate_model(model,evaluation,config)
    source_paths=sorted([*Path(__file__).parent.glob('*.py'),*SQL_DIR.glob('*.sql'),
                         ROOT/'src/spatial/h3_foundation.py',ROOT/'src/normalization/cellphones.py'])
    manifest={'version':config['version'],'config':config,'config_sha256':fingerprint(config_path),
              'input_sha256':input_hashes,'frozen_training_model_sha256':frozen_hash,
              'training_event_ids_sha256':digest_json(sorted(e['event_id'] for e in train)),
              'source_sha256':{str(p.relative_to(ROOT)).replace('\\','/'):fingerprint(p) for p in source_paths},
              'dependencies':{name:version(name) for name in ('h3','pyarrow')},'python':sys.version.split()[0]}
    assessments=[row for rows in model['views'].values() for row in rows]
    scenarios=[{'view':view,'scenario':scenario,'h3_cell':cell,'risk_index_v0':score}
               for view,values in model['scenarios'].items() for scenario,scores in values.items() for cell,score in sorted(scores.items())]
    output_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.risk-',dir=output_dir) as temporary:
        staged=Path(temporary)
        for name,rows,schema in [('risk_assessments_v0',assessments,assessment_schema()),
                                 ('risk_scenarios_v0',scenarios,scenario_schema()),
                                 ('risk_temporal_profiles_v0',profiles,temporal_profile_schema())]:
            table=pa.Table.from_pylist(rows,schema=schema).replace_schema_metadata({'version':config['version'],'purpose':'internal_historical_index_not_probability'})
            pq.write_table(table,staged/(name+'.parquet'),compression='zstd')
            if pq.read_table(staged/(name+'.parquet')).num_rows!=len(rows):
                raise RuntimeError('Parquet roundtrip validation failed.')
        (staged/'validation_metrics.json').write_text(canonical_json(evaluation),encoding='utf-8',newline='\n')
        manifest['output_sha256']={p.name:fingerprint(p) for p in sorted(staged.iterdir())}
        (staged/'manifest.json').write_text(canonical_json(manifest),encoding='utf-8',newline='\n')
        report=render_report(evaluation,manifest)
        if input_hashes!={name:fingerprint(processed_dir/name) for name in INPUT_NAMES}:
            raise RuntimeError('Input changed; experimental outputs not published.')
        for path in sorted(staged.iterdir()):
            path.replace(output_dir/path.name)
        report_path.parent.mkdir(parents=True,exist_ok=True)
        report_path.write_text(report,encoding='utf-8',newline='\n')
    print(f"Risk Engine v0: train={len(train)}, validation={len(validation)}; {report_path.name}")
    return evaluation


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir',type=Path,default=ROOT/'data/processed')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'data/processed/risk/v0')
    parser.add_argument('--report',type=Path,default=ROOT/'reports/cellphones_2026_risk_engine_v0.md')
    parser.add_argument('--config',type=Path,default=CONFIG_PATH)
    args=parser.parse_args()
    run(args.processed_dir,args.output_dir,args.report,args.config)


if __name__=='__main__':
    main()
