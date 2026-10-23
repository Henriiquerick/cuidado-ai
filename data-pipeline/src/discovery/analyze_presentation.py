"""Read-only analysis of published serving indices, independent of model fitting."""
import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import pyarrow.parquet as pq

PIPELINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PIPELINE / 'src'))
from risk.serving_contract import from_table
from location_query.postgres import open_reader

SCOPES = ('overall', 'theft', 'robbery')
FIXED = [20, 40, 60, 80]
PERCENTILES = (0, 5, 10, 20, 25, 40, 50, 60, 75, 80, 90, 95, 99, 100)


def percentile(values, percent):
    if not values or not 0 <= percent <= 100:
        raise ValueError('Percentile needs a nonempty population and a percent in [0, 100].')
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def band_counts(values, cuts):
    if len(cuts) != 4 or list(cuts) != sorted(set(cuts)) or not 0 < cuts[0] < cuts[-1] < 100:
        raise ValueError('Four strictly increasing interior thresholds required.')
    counts = [0] * 5
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError('Indices must be finite numbers in [0, 100]; exclude null explicitly.')
        counts[bisect_right(cuts, value)] += 1
    return counts


def analyze_scope(rows, scope):
    values = [row[scope + '_index'] for row in rows if row[scope + '_index'] is not None]
    if not values:
        return {'available': 0, 'null': len(rows), 'percentiles': {}, 'candidates': {}}
    percentiles = {str(p): percentile(values, p) for p in PERCENTILES}
    candidates = {'equal_width': FIXED, 'published_quintiles': [percentiles[str(p)] for p in (20, 40, 60, 80)],
                  'wider_middle': [10, 30, 70, 90]}
    results = {}
    for name, cuts in candidates.items():
        # Tied quantiles cannot define five distinct bands. Report, never jitter.
        if len(set(cuts)) != 4 or cuts[0] <= 0 or cuts[-1] >= 100:
            results[name] = {'cuts': cuts, 'unavailable': 'Tied or endpoint quantiles'}
            continue
        counts = band_counts(values, cuts)
        results[name] = {'cuts': cuts, 'counts': counts,
                         'percent_available': [100 * n / len(values) for n in counts],
                         'percent_all_cells': [100 * n / len(rows) for n in counts],
                         'changed_from_equal_width': sum(bisect_right(cuts, v) != bisect_right(FIXED, v) for v in values)}
    frequencies = Counter(values)
    tied = max(frequencies.values())
    return {'available': len(values), 'null': len(rows) - len(values),
            'percentiles': percentiles, 'mean': sum(values) / len(values),
            'histogram_10': [sum(lo <= v < lo + 10 or (lo == 90 and v == 100) for v in values) for lo in range(0, 100, 10)],
            'distinct_values': len(frequencies), 'largest_tie_count': tied,
            'largest_tie_indices': sorted(v for v, n in frequencies.items() if n == tied),
            'exact_zero': frequencies[0], 'exact_100': frequencies[100], 'candidates': results}


def verify_active(rows, snapshot_id):
    dsn = os.environ.get('RISK_READER_DATABASE_URL')
    if not dsn:
        raise ValueError('RISK_READER_DATABASE_URL is required for active snapshot verification.')
    with open_reader(dsn) as reader:
        for row in rows:
            published = reader.lookup(row['h3_cell'])
            if published is None or published['snapshot_id'] != snapshot_id:
                raise ValueError('The artifact is not the currently active snapshot.')
            for key in ('model_version', 'data_version', 'reference_start', 'reference_end',
                        *(f'{scope}_{suffix}' for scope in SCOPES for suffix in ('index', 'confidence'))):
                value = published[key]
                if key.startswith('reference_'):
                    value = value.isoformat()
                if value != row[key]:
                    raise ValueError('Published content differs from the serving artifact.')


def report(result):
    lines = ['# Sprint 2.5 — Distribuição e presentation_policy v0.1', '',
             'Análise somente leitura dos índices já publicados; não ajusta ou recalcula o Risk Engine.', '',
             f"Snapshot: `{result['snapshot_id']}`. Células: **{result['cells']}**.",
             f"SHA-256 do Parquet: `{result['parquet_sha256']}`.",
             f"Verificação contra o snapshot ativo: **{result['active_verified']}**, via role reader, célula a célula.",
             f"Período: {result['reference_start']} a {result['reference_end']}.", '',
             '## População e distribuição', '',
             'Percentis por interpolação linear em (n−1)·p, somente índices disponíveis. NULL não entra no denominador dos percentis/faixas. Células têm peso igual; não são pessoas, área coberta ou eventos.', '',
             '| Escopo | Disponíveis | NULL | Valores distintos | Maior empate | Média |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for scope, data in result['scopes'].items():
        lines.append(f"| {scope} | {data['available']} | {data['null']} | {data.get('distinct_values', 0)} | {data.get('largest_tie_count', 0)} | {data.get('mean', 0):.3f} |")
    lines += ['', '| Percentil | overall | theft | robbery |', '| --- | ---: | ---: | ---: |']
    for p in PERCENTILES:
        lines.append('| ' + str(p) + ' | ' + ' | '.join(f"{result['scopes'][s]['percentiles'].get(str(p), float('nan')):.4f}" for s in SCOPES) + ' |')
    lines += ['', '### Histograma em intervalos de 10 pontos', '',
              '| Intervalo | overall | theft | robbery |', '| --- | ---: | ---: | ---: |']
    for i in range(10):
        lines.append(f"| [{i * 10}, {(i + 1) * 10}{']' if i == 9 else ')'} | " + ' | '.join(str(result['scopes'][s].get('histogram_10', [0]*10)[i]) for s in SCOPES) + ' |')
    lines += ['', '## Candidatos', '',
              'Intervalos fechados à esquerda e abertos à direita; a última faixa inclui 100. Um índice exatamente no corte entra na faixa superior. Não arredondar antes de classificar.', '',
              '| Escopo / candidato | Cortes | Contagens nas cinco faixas | Distribuição entre disponíveis | Células que mudam vs 20/40/60/80 |',
              '| --- | --- | --- | --- | ---: |']
    for scope, data in result['scopes'].items():
        for name, candidate in data['candidates'].items():
            if 'unavailable' in candidate:
                lines.append(f"| {scope} / {name} | {candidate['cuts']} | Indisponível: empates | — | — |")
            else:
                lines.append(f"| {scope} / {name} | " + ' / '.join(f'{n:.4f}' for n in candidate['cuts']) + ' | ' + ' / '.join(map(str, candidate['counts'])) + ' | ' + ' / '.join(f'{n:.2f}%' for n in candidate['percent_available']) + f" | {candidate['changed_from_equal_width']} |")
    lines += ['', '## Concentrações e limites da interpretação', '']
    for scope, data in result['scopes'].items():
        if data['available']:
            count = data['largest_tie_count']
            indices = data['largest_tie_indices']
            lines.append(f"- {scope}: maior massa empatada = {count} células ({100*count/data['available']:.2f}% das disponíveis); índice(s): " + ', '.join(f'{v:.4f}' for v in indices[:10]) + (' (saída limitada a 10 valores)' if len(indices)>10 else '') + f". Valores exatamente 0: {data['exact_zero']}; exatamente 100: {data['exact_100']}.")
    lines += ['', 'Distribuição quase uniforme é esperada para índices relativos baseados em ranks; não demonstra distribuição uniforme de ocorrências nem calibração. O total possui empates: não quebrá-los artificialmente para obter quintis iguais. Roubo é uma combinação aprovada de componentes e sua posição não é um percentil exato do volume. A massa de NULL é a limitação dominante de cobertura, sobretudo nas categorias. Ausentes não são uma sexta faixa baixa.', '',
              '## Proposta versionada — presentation_policy 0.1.0', '',
              'Adotar provisoriamente 20/40/60/80, com cinco faixas de concentração histórica relativa: VERY_LOW, LOW, MODERATE, HIGH, VERY_HIGH. Esses cortes foram confrontados com quintis empíricos publicados e com 10/30/70/90. Neste snapshot, as faixas de largura igual já ficam próximas dos quintis; cortes empíricos acrescentam casas decimais e dependência do snapshot, sem benefício de UX demonstrado. O candidato com faixa central larga comprime diferenças e perde resolução de apresentação. Nenhum teste estabelece limiares finais ou significado absoluto de segurança.', '',
              'A política vive exclusivamente em mobile/src/experience/presentation-policy-v0.1.ts, separada do modelo e do contrato HTTP. Não há recalibração, transformação do índice nem substituição de confidence. A proposta é aplicada ao MVP experimental para revisão humana; não é decisão irreversível de produto. Reavaliar as faixas por escopo quando o snapshot/modelo mudar; não refazer percentis no aparelho.', '',
              'Os rótulos comparam apenas o universo elegível de cada escopo. Não comparar numericamente furto e roubo, não afirmar crescimento e não apresentar faixas como probabilidades. Usar texto genérico sobre posição relativa da concentração; não afirmar que todo índice, particularmente o blend de roubo, ordena diretamente contagens.', '',
              'MEDIUM: “Há informações históricas suficientes para esta leitura.” LOW/NULL: “Ainda faltam informações históricas suficientes ou regulares nesta categoria.” Confidence não garante precisão geográfica, atualização da fonte ou cobertura completa.', '',
              'Percentuais neste relatório descrevem distribuição de células; não atravessam a interface como risco. Período limitado, subnotificação, exposição desconhecida e ausência de teste de compreensão com usuários permanecem limitações. Sem novos rótulos públicos de segurança.']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--verify-active', action='store_true')
    parser.add_argument('--report', type=Path, default=PIPELINE / 'reports/cellphones_2026_presentation_policy.md')
    parser.add_argument('--output', type=Path, default=PIPELINE / 'data/processed/presentation/distribution.json')
    args = parser.parse_args()
    if not args.snapshot.is_file():
        parser.error('Serving snapshot file does not exist.')
    manifest_path = args.manifest or args.snapshot.with_name('manifest.json')
    if not manifest_path.is_file():
        parser.error('Snapshot manifest does not exist.')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    digest = hashlib.sha256(args.snapshot.read_bytes()).hexdigest()
    if digest != manifest['parquet_sha256']:
        raise ValueError('Snapshot checksum differs from manifest.')
    rows = from_table(pq.read_table(args.snapshot))
    if args.verify_active:
        verify_active(rows, manifest['snapshot_id'])
    result = {'snapshot_id': manifest['snapshot_id'], 'parquet_sha256': digest, 'cells': len(rows),
              'reference_start': rows[0]['reference_start'], 'reference_end': rows[0]['reference_end'],
              'active_verified': args.verify_active, 'scopes': {s: analyze_scope(rows, s) for s in SCOPES}}
    if hashlib.sha256(args.snapshot.read_bytes()).hexdigest() != digest:
        raise ValueError('Snapshot changed during analysis.')
    for path in (args.report, args.output):
        if path.resolve() in (args.snapshot.resolve(), manifest_path.resolve()):
            raise ValueError('Output must not overwrite input.')
        path.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report(result), encoding='utf-8')
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({'cells': len(rows), 'active_verified': args.verify_active,
                      'fixed_bands': {s: result['scopes'][s]['candidates'].get('equal_width', {}) for s in SCOPES}}, indent=2))


if __name__ == '__main__':
    main()
