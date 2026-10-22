"""Build an immutable, reproducible offline serving snapshot. No API/database."""

import argparse
from datetime import datetime
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint
from risk.run_v0 import INPUT_NAMES, ROOT, canonical_json, digest_json, load_events
from risk.serving import CONFIG_PATH, build_snapshot, load_config, summarize_snapshot, training_settings
from risk.serving_contract import SCHEMA_PATH, from_table, to_table

SERVING_ROOT = ROOT / 'data/processed/risk/serving'
REPORT_PATH = ROOT / 'reports/cellphones_2026_risk_serving.md'


def model_identity(config):
    # Conservative identity: any pipeline implementation change changes the model
    # build identifier, including upstream eligibility rules and math helpers.
    hashes = {p.relative_to(ROOT).as_posix(): fingerprint(p) for p in sorted((ROOT / 'src').rglob('*.py'))}
    hashes[SCHEMA_PATH.relative_to(ROOT).as_posix()] = fingerprint(SCHEMA_PATH)
    build = digest_json({'config': config, 'source_sha256': hashes})
    return config['version'] + '+' + build, hashes


def render_report(manifest):
    m, s = manifest['metadata'], manifest['summary']
    lines = ['# Risk Serving v1 — snapshot experimental', '',
             'Sprint 2.0. Contrato estável entre Risk Engine e futura persistência/API. Nenhuma integração de produto.', '',
             f"Período inclusivo: {m['reference_start']} a {m['reference_end']}. Gerado em {m['generated_at']}.",
             f"Células exportadas: **{s['cells']}**. Eventos elegíveis disponíveis: **{s['sample_events']}**.", '',
             'Índices 0–100 representam posições relativas internas, não probabilidade de crime, percentual de risco ou chance de vitimização.', '',
             '| Escopo | Modelo aprovado (interno) | LOW | MEDIUM | Índices NULL |', '| --- | --- | --- | --- | --- |']
    for scope, candidate in manifest['configuration']['models'].items():
        counts = s['confidence'][scope]
        lines.append(f"| {scope} | r8_parent / {candidate} | {counts.get('LOW', 0)} | {counts.get('MEDIUM', 0)} | {s['null_counts'][scope + '_index']} |")
    lines += ['', 'HIGH não é emitido. Suporte e confidence são calculados separadamente por categoria, sem depender do valor do índice.', '',
              '## Contrato e disponibilidade', '',
              'Schema: [risk-serving-v1.schema.json](../schemas/risk-serving-v1.schema.json). Semântica e versões: [risk-serving-v1.md](../../docs/data/risk-serving-v1.md).', '',
              'Uma linha por parent r8 ocupado no período, inclusive sem suporte. Células ausentes não significam zero ocorrências ou segurança. Nenhuma linha r9 é exportada; modificador temporal permanece desativado.', '',
              'Índice indisponível é NULL e confidence LOW no respectivo escopo. Índice disponível tem confidence MEDIUM. O total não substitui categorias sem suporte. sample_size, active_days e active_months descrevem somente o total.', '',
              '| Campo | Nulos |', '| --- | --- |']
    lines += [f'| {key} | {count} |' for key, count in s['null_counts'].items()]
    lines += ['', '## Auditoria de disponibilidade', '', '| Destino | Eventos |', '| --- | --- |']
    lines += [f'| {key} | {count} |' for key, count in sorted(manifest['availability_audit'].items())]
    lines += ['', 'Os eventos são revalidados contra a camada canônica; ocorrência e maior data de registro devem estar dentro dos cortes aplicáveis. Registros ausentes, posteriores ao corte ou anteriores à ocorrência não participam do ajuste.', '',
              '## Reasons versionados', '', '| Escopo | Código | Células |', '| --- | --- | --- |']
    for scope, counts in s['reasons'].items():
        lines += [f'| {scope} | {code} | {count} |' for code, count in counts.items()]
    lines += ['', 'Reasons não contêm frases. As razões de concentração são explicações de componentes históricos; não afirmam tendência de crescimento nem perigo.', '',
              '## Reprodutibilidade e validação', '',
              f"- contract_version: `{manifest['contract_version']}`; reasons_version: `{manifest['reasons_version']}`.",
              f"- model_version: `{m['model_version']}`.", f"- data_version: `{m['data_version']}`.",
              f"- snapshot_id: `{manifest['snapshot_id']}`.",
              f"- Parquet SHA-256: `{manifest['parquet_sha256']}`.", '',
              f"Saída ignorada: `data/processed/risk/serving/{manifest['snapshot_id']}/risk_serving_snapshot.parquet`, acompanhada de `manifest.json` interno.", '',
              'O timestamp é argumento explícito. Reproduzir exige os mesmos dados, parâmetros, código, versões de bibliotecas e timestamp. O manifest guarda hashes, configuração e ambiente; os detalhes internos não são colunas do serving.', '',
              'Validação executada: campos e tipos do schema, H3 r8 válido, unicidade, metadados uniformes, limites finitos 0–100, consistência NULL/confidence/reasons, reconciliação de eventos, leitura de retorno do Parquet e hashes das entradas antes/depois.', '',
              '```bash', f"python data-pipeline/src/risk/run_serving.py --reference-start {m['reference_start']} --reference-end {m['reference_end']} --generated-at {m['generated_at']}", '```', '',
              '## Limitações e warnings', '',
              '- Reajuste do modelo aprovado usando janeiro–agosto; este snapshot não é uma nova validação fora da amostra. Resultados retrospectivos das Sprints 1.6/1.7 permanecem válidos apenas no seu protocolo.',
              '- Não existem snapshots históricos de revisões de BO/geocodificação; corte por registro não reconstrói integralmente a disponibilidade histórica.',
              '- Agosto pode ter registros tardios ainda não observados. O período não representa todo o ano de 2026; generated_at não comprova atualização da fonte até esse instante.',
              '- Persistem subnotificação, seleção geográfica aproximada, dependência entre eventos e ausência de denominador de exposição.',
              '- LOW inclui insuficiência de quantidade ou diversidade temporal. Nulos não devem ser convertidos em zero, interpolados ou preenchidos com outra categoria.',
              '- Índices relativos têm universos próprios por escopo/snapshot; não são aditivos ou diretamente comparáveis entre categorias/períodos.',
              '- O contrato de apresentação atual exige score não nulo, níveis e confidence numérica; não é compatível diretamente. Um futuro adaptador exige decisão explícita, sem inventar tradução LOW/MEDIUM para percentuais.',
              '- Validação local cobre o vocabulário usado neste schema; não é um validador JSON Schema genérico. Nenhuma dependência foi adicionada.', '',
              'Sem commit automático. Snapshot experimental aguardando revisão humana.', '']
    return '\n'.join(lines)


def run(reference_start, reference_end, generated_at, processed_dir=ROOT / 'data/processed',
        output_root=SERVING_ROOT, report_path=REPORT_PATH):
    settings = training_settings(reference_start, reference_end)
    if datetime.strptime(generated_at, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y-%m-%dT%H:%M:%SZ') != generated_at:
        raise ValueError('generated_at must be canonical UTC YYYY-MM-DDTHH:MM:SSZ.')
    processed_dir, output_root, report_path = (Path(p).resolve() for p in (processed_dir, output_root, report_path))
    if not output_root.is_relative_to(SERVING_ROOT.resolve()):
        raise ValueError('Snapshots must stay under ignored data/processed/risk/serving/.')
    if not report_path.is_relative_to((ROOT / 'reports').resolve()) or report_path.suffix != '.md':
        raise ValueError('Use a Markdown report under data-pipeline/reports/.')
    config = load_config()
    input_hashes = {name: fingerprint(processed_dir / name) for name in INPUT_NAMES}
    model_version, source_hashes = model_identity(config)
    metadata = {'reference_start': reference_start, 'reference_end': reference_end, 'generated_at': generated_at,
                'model_version': model_version, 'data_version': 'sha256:' + digest_json(input_hashes)}
    environment = {'python': platform.python_version(), **{p: version(p) for p in ('h3', 'pyarrow', 'openpyxl')}}
    snapshot_id = digest_json({'metadata': metadata, 'environment': environment})
    rows, model, audit = build_snapshot(load_events(processed_dir, settings), metadata, config)
    summary = summarize_snapshot(rows)
    if summary['sample_events'] != model['training_events']:
        raise RuntimeError('Snapshot event count reconciliation failed.')
    output_root.mkdir(parents=True, exist_ok=True)
    destination = output_root / snapshot_id
    with TemporaryDirectory(prefix='.staging-', dir=output_root) as temporary:
        staging = Path(temporary)
        parquet = staging / 'risk_serving_snapshot.parquet'
        table = to_table(rows).replace_schema_metadata({b'contract_version': config['contract_version'].encode(),
                                                       b'snapshot_id': snapshot_id.encode()})
        pq.write_table(table, parquet, compression='zstd', version='2.6')
        if from_table(pq.read_table(parquet)) != rows:
            raise RuntimeError('Serving Parquet round-trip mismatch.')
        if input_hashes != {name: fingerprint(processed_dir / name) for name in INPUT_NAMES}:
            raise RuntimeError('Source datasets changed while building snapshot.')
        if (model_version, source_hashes) != model_identity(load_config()):
            raise RuntimeError('Implementation changed while building snapshot.')
        manifest = {'snapshot_id': snapshot_id, 'metadata': metadata, 'contract_version': config['contract_version'],
                    'reasons_version': config['reasons_version'], 'configuration': config, 'summary': summary,
                    'availability_audit': audit, 'input_sha256': input_hashes, 'source_sha256': source_hashes,
                    'schema_sha256': fingerprint(SCHEMA_PATH), 'environment': environment,
                    'training_ids_sha256': model['training_ids_sha256'],
                    'frozen_model_sha256': digest_json(model), 'parquet_sha256': fingerprint(parquet)}
        (staging / 'manifest.json').write_text(canonical_json(manifest), encoding='utf-8', newline='\n')
        if destination.exists():
            if any(not (destination / p.name).is_file() or fingerprint(p) != fingerprint(destination / p.name) for p in staging.iterdir()):
                raise ValueError('Existing snapshot differs; refusing to overwrite immutable artifacts.')
        else:
            # Directory rename publishes the validated Parquet and manifest together.
            staging.rename(destination)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_report(manifest), encoding='utf-8', newline='\n')
    print(json.dumps({'snapshot_id': snapshot_id, **summary}, ensure_ascii=False, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-start', required=True)
    parser.add_argument('--reference-end', required=True)
    parser.add_argument('--generated-at', required=True, help='Fixed UTC timestamp, YYYY-MM-DDTHH:MM:SSZ.')
    parser.add_argument('--processed-dir', type=Path, default=ROOT / 'data/processed')
    args = parser.parse_args()
    try:
        run(args.reference_start, args.reference_end, args.generated_at, args.processed_dir)
    except (ValueError, FileNotFoundError) as exc:
        parser.exit(2, f'Risk serving error: {exc}\n')


if __name__ == '__main__':
    main()
