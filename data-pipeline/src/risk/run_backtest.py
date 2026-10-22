"""Offline rolling-origin backtest with immutable inputs and train-only fitting."""

import argparse
from collections import Counter
from importlib.metadata import version
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint
from risk.backtest_report import render_report
from risk.champion_selection import recommendations, summarize_candidates
from risk.rolling_evaluation import evaluate_spatial, evaluate_temporal, fit_time_profile, shrink_distribution
from risk.rolling_model import CONFIG_PATH, fit_origin, load_config, split_origin
from risk.run_v0 import INPUT_NAMES, ROOT, SQL_DIR, assign_split, canonical_json, digest_json, load_events, sql_audit


def evidence_schema():
    return pa.schema([(k,pa.string()) for k in ('window','train_end','target','view','h3_cell','confidence')]+
        [(k,pa.int64()) for k in ('sample_size','active_days','active_months')]+
        [(k,pa.float64()) for k in ('max_day_share','top3_day_share')]+[('sample_support',pa.bool_()),
        ('time_precision_coverage',pa.struct([(k,pa.float64()) for k in ('EXACT','PERIOD_ONLY','UNKNOWN')]))])


def score_schema():
    return pa.schema([(k,pa.string()) for k in ('window','train_end','target','view','candidate','h3_cell')]+[('historical_risk_index',pa.float64())])


def profile_schema():
    return pa.schema([(k,pa.string()) for k in ('window','train_end','target','view','h3_cell','precision','profile_kind','bucket')]+
                     [('predicted_share',pa.float64()),('sample_size',pa.int64()),('bucket_train_count',pa.int64())])


def export_model(model, origin, config):
    evidence,scores,profiles=[],[],[]
    window=origin['validation_start'][:7]
    for target,trained in model['targets'].items():
        for view,values in trained['views'].items():
            common={'window':window,'train_end':origin['train_end'],'target':target,'view':view}
            for cell in values['grid']:
                f=values['features'].get(cell,{})
                n=f.get('sample_size',0)
                supported=f.get('sample_support',False)
                evidence.append(common|{'h3_cell':cell,'sample_size':n,'active_days':f.get('active_days',0),'active_months':f.get('active_months',0),
                    'max_day_share':f.get('max_day_share'),'top3_day_share':f.get('top3_day_share'),'sample_support':supported,
                    'confidence':config['confidence_supported'] if supported else config['confidence_unsupported'],
                    'time_precision_coverage':{p:f['precision_counts'].get(p,0)/n if n else None for p in ('EXACT','PERIOD_ONLY','UNKNOWN')}})
            for candidate,cell_scores in values['scores'].items():
                scores.extend(common|{'candidate':candidate,'h3_cell':cell,'historical_risk_index':score} for cell,score in cell_scores.items())
            for precision in ('EXACT','PERIOD_ONLY'):
                reference=fit_time_profile(trained,precision,config)
                if reference is None:
                    continue
                for cell,f in values['features'].items():
                    stream=f['temporal'][precision]
                    if not stream['support']['sample_support']:
                        continue
                    predicted=shrink_distribution(stream['counts'],reference,config['temporal']['local_prior_strength'])
                    profiles.extend(common|{'h3_cell':cell,'precision':precision,'profile_kind':'local_shrunk','bucket':bucket,
                        'predicted_share':share,'sample_size':stream['support']['sample_size'],'bucket_train_count':stream['counts'].get(bucket,0)} for bucket,share in predicted.items())
        for precision in ('EXACT','PERIOD_ONLY'):
            reference=fit_time_profile(trained,precision,config)
            if reference is None:
                continue
            stream=trained['global']['temporal'][precision]
            profiles.extend({'window':window,'train_end':origin['train_end'],'target':target,'view':'GLOBAL','h3_cell':None,
                'precision':precision,'profile_kind':'global_train','bucket':bucket,'predicted_share':share,
                'sample_size':stream['support']['sample_size'],'bucket_train_count':stream['counts'].get(bucket,0)} for bucket,share in reference.items())
    return evidence,scores,profiles


def compute_backtest(events, config, audit_sql=True):
    metrics,temporal,origins,evidence,scores,profiles=[],[],[],[],[],[]
    for origin in config['origins']:
        train,future,audit=split_origin(events,origin,config)
        if audit_sql:
            settings={'train_start':config['train_start'],**origin}
            sql=sql_audit([e|{'split':assign_split(e,settings)} for e in events],settings)
            if {row['split']:row['events'] for row in sql['population']}!=audit:
                raise RuntimeError('Rolling SQL/Python population audit failed.')
        model=fit_origin(train,origin,config)
        frozen=digest_json(model)
        metrics.extend(evaluate_spatial(model,future,origin,config))
        temporal.extend(evaluate_temporal(model,future,origin,config))
        if frozen!=digest_json(model):
            raise RuntimeError('Held-out evaluation changed the trained model.')
        exported=export_model(model,origin,config)
        evidence.extend(exported[0]); scores.extend(exported[1]); profiles.extend(exported[2])
        origins.append({'window':origin['validation_start'][:7],**origin,'split_counts':audit,
            'training_events':len(train),'validation_events':len(future),'frozen_model_sha256':frozen,
            'training_ids_sha256':model['training_ids_sha256'],'latest_training_report':model['latest_training_report'],
            'global_robbery_prior':model['global_robbery_prior'],
            'train_precision_counts':dict(sorted(Counter(e['time_precision'] for e in train).items())),
            'validation_precision_counts':dict(sorted(Counter(e['time_precision'] for e in future).items())),
            'validation_registered_after_horizon':sum(e['report_date'] is not None and e['report_date'].isoformat()>origin['validation_end'] for e in future),
            'targets':{t:{'training_events':m['training_events'],'views':{v:{'universe_cells':len(f['grid']),
                'supported_cells':len(f['scores']['volume_rank']),'train_quantiles':f['train_quantiles']} for v,f in m['views'].items()}} for t,m in model['targets'].items()}})
    summaries=summarize_candidates(metrics,config)
    result={'version':config['version'],'origins':origins,'spatial_metrics':metrics,'temporal_metrics':temporal,
            'candidate_summaries':summaries,'recommendations':recommendations(summaries,config)}
    return result,{'cell_evidence':(evidence,evidence_schema()),'candidate_scores':(scores,score_schema()),'temporal_profiles':(profiles,profile_schema())}


def run(processed_dir=ROOT/'data/processed', output_dir=ROOT/'data/processed/risk/backtest',
        report_path=ROOT/'reports/cellphones_2026_risk_engine_backtest.md', config_path=CONFIG_PATH):
    processed_dir,output_dir,report_path=(Path(p).resolve() for p in (processed_dir,output_dir,report_path))
    if not output_dir.is_relative_to((ROOT/'data/processed').resolve()) or output_dir==(ROOT/'data/processed/risk/v0').resolve():
        raise ValueError('Backtest outputs must use an ignored processed directory separate from v0.')
    if not report_path.is_relative_to((ROOT/'reports').resolve()) or report_path.suffix!='.md':
        raise ValueError('Use a Markdown report under data-pipeline/reports/.')
    config=load_config(config_path)
    hashes={name:fingerprint(processed_dir/name) for name in INPUT_NAMES}
    source_paths=sorted([*Path(__file__).parent.glob('*.py'),*SQL_DIR.glob('*.sql'),ROOT/'src/spatial/h3_foundation.py',
                         ROOT/'src/normalization/cellphones.py',ROOT/'src/discovery/analyze_cellphones.py'])
    source_hashes={p.relative_to(ROOT).as_posix():fingerprint(p) for p in source_paths}
    config_hash=fingerprint(config_path)
    events=load_events(processed_dir,{'train_start':config['train_start'],**config['origins'][0]})
    result,artifacts=compute_backtest(events,config)
    manifest={'version':config['version'],'config':config,'config_sha256':config_hash,'input_sha256':hashes,
              'source_sha256':source_hashes,'dependencies':{p:version(p) for p in ('h3','pyarrow')},'python':sys.version.split()[0],
              'origin_model_sha256':{o['window']:o['frozen_model_sha256'] for o in result['origins']}}
    output_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.backtest-',dir=output_dir) as temporary:
        staged=Path(temporary)
        for name,(rows,schema) in artifacts.items():
            table=pa.Table.from_pylist(rows,schema=schema).replace_schema_metadata({'version':config['version'],'purpose':'internal_rolling_backtest'})
            path=staged/(name+'.parquet')
            pq.write_table(table,path,compression='zstd')
            if pq.read_table(path).num_rows!=len(rows):
                raise RuntimeError('Backtest Parquet roundtrip failed.')
        (staged/'backtest_results.json').write_text(canonical_json(result),encoding='utf-8',newline='\n')
        manifest['output_sha256']={p.name:fingerprint(p) for p in sorted(staged.iterdir())}
        (staged/'manifest.json').write_text(canonical_json(manifest),encoding='utf-8',newline='\n')
        report=render_report(result,manifest)
        if hashes!={name:fingerprint(processed_dir/name) for name in INPUT_NAMES} or config_hash!=fingerprint(config_path):
            raise RuntimeError('Inputs/config changed; backtest not published.')
        if source_hashes!={p.relative_to(ROOT).as_posix():fingerprint(p) for p in source_paths}:
            raise RuntimeError('Source code changed during execution; rerun the backtest.')
        for path in sorted(staged.iterdir()):
            path.replace(output_dir/path.name)
        report_path.parent.mkdir(parents=True,exist_ok=True)
        report_path.write_text(report,encoding='utf-8',newline='\n')
    print(f"Rolling backtest: {len(result['origins'])} origins, {len(result['spatial_metrics'])} spatial comparisons; {report_path.name}")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir',type=Path,default=ROOT/'data/processed')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'data/processed/risk/backtest')
    parser.add_argument('--report',type=Path,default=ROOT/'reports/cellphones_2026_risk_engine_backtest.md')
    parser.add_argument('--config',type=Path,default=CONFIG_PATH)
    args=parser.parse_args()
    run(args.processed_dir,args.output_dir,args.report,args.config)


if __name__=='__main__':
    main()
