"""Execute reusable SQLite discovery queries on canonical/H3 Parquet inputs."""

from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint, table

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / 'sql/spatial'
VERSION = 'cellphones-business-1.5.0'
INPUT_NAMES = ('cellphone_events_sp_capital.parquet',
               'spatial/cellphone_spatial_events_r8.parquet',
               'spatial/cellphone_spatial_events_r9.parquet')


def read_unique(path, columns=None):
    rows = pq.read_table(path, columns=columns).to_pylist()
    by_id = {row['event_id']: row for row in rows}
    if len(by_id) != len(rows) or None in by_id:
        raise ValueError(f'Missing or duplicate event_id in {path.name}.')
    return by_id


def load_population(processed_dir):
    canonical = read_unique(processed_dir / INPUT_NAMES[0], [
        'event_id', 'criminal_risk_excluded', 'crime_category', 'crime_ambiguous',
        'capital_status', 'occurrence_year_values', 'occurrence_date_values'])
    baseline = read_unique(processed_dir / INPUT_NAMES[1])
    detail = read_unique(processed_dir / INPUT_NAMES[2])
    if set(baseline) != set(detail):
        raise ValueError('r8 and r9 must contain the same event population; regenerate Sprint 1.4.')
    values = []
    for event_id, row in sorted(baseline.items()):
        other, original = detail[event_id], canonical.get(event_id)
        if original is None:
            raise ValueError('Spatial event missing from canonical input.')
        if (original['criminal_risk_excluded'] is not False or original['crime_ambiguous'] is not False
                or original['capital_status'] != 'CONFIRMED' or original['crime_category'] != row['crime_category']
                or row['crime_category'] not in {'phone_theft', 'phone_robbery'}):
            raise ValueError('Spatial/canonical eligibility mismatch; regenerate Sprint 1.4.')
        for field in ('occurrence_date', 'occurrence_time', 'occurrence_period', 'time_precision', 'crime_category', 'vehicle_context'):
            if row[field] != other[field]:
                raise ValueError('r8/r9 event attributes disagree.')
        for item, resolution in ((row, 8), (other, 9)):
            if item['h3_resolution'] != resolution or not h3.is_valid_cell(item['h3_cell']) or h3.get_resolution(item['h3_cell']) != resolution:
                raise ValueError('Invalid H3 resolution in spatial input.')
        day = row['occurrence_date']
        if day is not None and (original['occurrence_year_values'] != [day.year] or original['occurrence_date_values'] != [day]):
            raise ValueError('Canonical occurrence year/date is not consensual or differs from spatial data.')
        if row['time_precision'] not in {'EXACT', 'PERIOD_ONLY', 'UNKNOWN'} or type(row['vehicle_context']) is not bool:
            raise ValueError('Unexpected temporal precision or vehicle context.')
        values.append((event_id, row['h3_cell'], other['h3_cell'], h3.cell_to_parent(other['h3_cell'], 8),
                       day.isoformat() if day else None, day.year if day else None,
                       int(original['criminal_risk_excluded']), row['crime_category'], row['time_precision'], int(row['vehicle_context'])))
    return values


def query(connection, filename, parameters=None):
    return [dict(row) for row in connection.execute((SQL_DIR / filename).read_text(encoding='utf-8'), parameters or {})]


def initialize(connection, values):
    connection.row_factory = sqlite3.Row
    connection.executescript((SQL_DIR / '00_population.sql').read_text(encoding='utf-8'))
    connection.executemany('INSERT INTO input_events VALUES (?,?,?,?,?,?,?,?,?,?)', values)
    connection.executescript((SQL_DIR / '01_cell_metrics.sql').read_text(encoding='utf-8'))


def analyze(connection):
    distributions = query(connection, '02_distribution.sql')
    if not distributions:
        raise ValueError('No eligible 2026 events.')
    q8 = {row['label']: row['events_per_cell'] for row in distributions if row['layer'] == 'r8_direct'}
    results = {
        'distribution': distributions,
        'sample_sizes': query(connection, '03_sample_sizes.sql'),
        'sparse_cells': query(connection, '04_sparse_cells.sql'),
        'hierarchy': query(connection, '05_hierarchy.sql'),
        'patterns': query(connection, '06_patterns.sql', {'p75': q8['p75'], 'median': q8['median']}),
        'temporal': query(connection, '07_temporal_summary.sql'),
        'temporal_distributions': query(connection, '08_temporal_distributions.sql'),
        'population': query(connection, '09_population_summary.sql')[0],
        'monthly': query(connection, '10_monthly_coverage.sql'),
        'layers': query(connection, '11_layer_summary.sql'),
        'support_diagnostics': query(connection, '12_subgroup_support.sql'),
        'input_years': query(connection, '13_year_coverage.sql'),
    }
    return results


def validate(connection, results):
    total = results['population']['events']
    errors = connection.execute('''SELECT COUNT(*) FROM cell_metrics WHERE
        total_events <> phone_theft_events + phone_robbery_events OR
        total_events <> exact_time_events + period_only_events + unknown_time_events OR
        active_days < 1 OR active_days > total_events OR active_months < 1 OR active_months > active_days OR
        max_events_single_day > total_events OR top3_day_events > total_events OR
        ABS(robbery_share - 1.0 * phone_robbery_events / total_events) > 1e-12''').fetchone()[0]
    if errors or any(layer['events'] != total for layer in results['layers']):
        raise RuntimeError('Cell metric reconciliation failed.')
    invalid_parent = connection.execute('SELECT h3_r9 FROM eligible_events GROUP BY h3_r9 HAVING COUNT(DISTINCT parent_r8) <> 1').fetchone()
    if invalid_parent:
        raise RuntimeError('One r9 cell has multiple logical parents.')
    for threshold in (10, 20, 30, 50):
        for scenario in ('count_only', 'with_temporal_screen'):
            rows = [r for r in results['hierarchy'] if r['minimum_sample_size'] == threshold and r['scenario'] == scenario]
            if sum(r['events'] for r in rows) != total:
                raise RuntimeError('Hierarchical fallback double-counted or lost events.')


def pretty(value):
    if value is None:
        return 'n/a'
    return f'{value:.2f}' if isinstance(value, float) else str(value)


def result_table(rows, columns):
    return table([label for _, label in columns], [[pretty(row[key]) for key, _ in columns] for row in rows])


def render_report(results, hashes, output_hashes):
    pop = results['population']
    layers = {row['layer']: row for row in results['layers']}
    n = pop['events']
    distributions = results['distribution']
    q8 = {row['label']: row['events_per_cell'] for row in distributions if row['layer']=='r8_direct'}
    samples8 = [row for row in results['sample_sizes'] if row['layer']=='r8_direct']
    samples9 = [row for row in results['sample_sizes'] if row['layer']=='r9_detail']
    days = (date.fromisoformat(pop['last_date']) - date.fromisoformat(pop['first_date'])).days + 1
    parts = ['# Spatial Business Discovery — celulares SSP-SP 2026',
             f'Pipeline `{VERSION}`. Análise descritiva interna; sem ranking público de locais, classificação de segurança ou Risk Score.',
             '## População',
             f"{n} eventos únicos de ocorrência em 2026, criminal_risk_excluded=false, phone_theft/phone_robbery. Janela observada: {pop['first_date']} a {pop['last_date']} ({days} dias de calendário); não é o ano completo. {layers['r8_direct']['cells']} células r8 diretas e {layers['r9_detail']['cells']} células r9 ocupadas.",
             'A seleção faz conferência por event_id com os eventos canônicos, igualdade da população e dos atributos entre r8/r9, consenso do ano/data e resolução H3. Mantêm-se as exclusões geográficas da Sprint 1.4: localização válida única e envelope local de plausibilidade. Outros anos e datas desconhecidas não entram na análise principal.',
             result_table(results['input_years'], [('occurrence_year','Ano na entrada espacial'),('events','Eventos')]),
             result_table(results['monthly'], [('month','Mês'),('events','Eventos'),('active_r8_cells','Células r8 ativas')]),
             'Ausência de eventos em um dia/mês não comprova ausência de crimes nem disponibilidade da fonte. active_days/active_months medem dias/meses com registros, não cobertura de observação ou exposição. events_per_active_day exclui dias sem registro; não equivale a uma taxa diária pelo calendário.',
             '## Distribuição r8', result_table([r for r in distributions if r['layer']=='r8_direct'], [('label','Estatística'),('events_per_cell','Eventos por célula')]),
             f"Média: {layers['r8_direct']['mean_events']:.2f} eventos/célula. Quantis por interpolação linear em (n−1)×p, células ocupadas com pesos iguais. Células vazias não fazem parte do denominador.",
             result_table([r for r in results['sparse_cells'] if r['layer']=='r8_direct'], [('strictly_below','Eventos estritamente abaixo de'),('cells','Células'),('cells_percentage','% células'),('events','Eventos'),('events_percentage','% eventos')]),
             '## Composição e sinais',
             table(['Sinal','Eventos','% da população'], [(name,pop[key],f'{100*pop[key]/n:.2f}') for key,name in [('theft','phone_theft'),('robbery','phone_robbery'),('exact','EXACT'),('period_only','PERIOD_ONLY'),('unknown','UNKNOWN'),('vehicle_context','vehicle_context')]]),
             'Cada célula possui contagens de furto/roubo, robbery_share, cobertura temporal, contexto veicular, active_days, active_months, events_per_active_day, max_events_single_day e participação dos três dias mais concentrados. Esses dados estão nos Parquets internos e consultas SQL; identificadores de células não são listados neste relatório.',
             '**robbery_share é composição das ocorrências selecionadas, não probabilidade de vitimização.** Uma participação elevada com poucos eventos tem forte incerteza. Estes dados não têm denominador de população, mobilidade ou exposição.',
             f"Coortes exploratórias: alto volume = n ≥ p75 ({q8['p75']:.2f}) e baixo robbery_share ≤ 0,25; volume menor = n < mediana ({q8['median']:.2f}) e alto robbery_share ≥ 0,75. Esses cortes servem para comparação descritiva, sem rótulos de segurança.",
             result_table(results['patterns'], [('cohort','Coorte'),('cells','Células'),('events','Eventos'),('min_events','n mínimo'),('max_events','n máximo'),('pooled_robbery_share','Share agregado'),('temporal_pass_cells','Passam triagem temporal'),('cells_below_10','n < 10')]),
             '## Estabilidade temporal',
             result_table(results['temporal_distributions'], [('metric','Métrica r8'),('label','Estatística'),('value','Valor')]),
             'Triagem exploratória: active_days ≥ 5, active_months ≥ 2, max_day_share ≤ 25% e top3_day_share ≤ 50%. Concentração em poucos dias = um dia >25% ou três dias >50%. Não é teste formal de anomalia nem comprovação de independência estatística. Mostramos o total e subconjuntos com n ≥ 10 e n ≥ 30 para distinguir esparsidade de concentração em células maiores.',
             result_table([r for r in results['temporal'] if r['layer']=='r8_direct'], [('cohort','Coorte r8'),('cells','Células'),('one_day_cells','Somente 1 dia'),('one_month_cells','Somente 1 mês'),('concentrated_cells','Concentradas'),('concentrated_events','Eventos nessas células'),('temporal_pass_cells','Passam triagem'),('max_events_single_day','Maior contagem diária')]),
             'Eventos concentrados em poucos dias permanecem na base e recebem indicador diagnóstico, sem serem classificados como erro. Podem refletir evento real, atraso de registro, problemas de geocodificação ou dependência entre ocorrências. Exigem investigação antes de generalização.',
             '## Minimum sample size',
             'Retenção usa n ≥ limiar. Percentuais de células usam todas as células ocupadas da camada; percentuais de eventos usam a população principal completa. O filtro temporal é mostrado separadamente, sem ocultar a cobertura perdida.',
             '### Baseline r8 direta', result_table(samples8, [('minimum_sample_size','n mínimo'),('retained_cells','Células'),('cells_percentage','% células'),('events_percentage','% eventos'),('temporal_pass_cells','Células + triagem temporal'),('temporal_events_percentage','% eventos + triagem'),('concentrated_cells','Concentradas apesar de n')]),
             '### Detalhe r9', result_table(samples9, [('minimum_sample_size','n mínimo'),('retained_cells','Células'),('cells_percentage','% células'),('events_percentage','% eventos'),('temporal_pass_cells','Células + triagem temporal'),('temporal_events_percentage','% eventos + triagem')]),
             '### Suporte dos recortes dentro de células r8 retidas',
             result_table([r for r in results['support_diagnostics'] if r['layer']=='r8_direct'], [('minimum_sample_size','n mínimo total'),('theft_below_threshold','Furtos abaixo de n'),('robbery_below_threshold','Roubos abaixo de n'),('exact_below_threshold','EXACT abaixo de n'),('vehicle_below_threshold','Veicular abaixo de n')]),
             'O suporte do total não garante suporte para furto, roubo, hora ou contexto veicular. Recontar amostras em cada categoria e janela; não transferir automaticamente confiança do total para um subconjunto.',
             '## Estratégia hierárquica',
             f"{pop['direct_parent_mismatch']} eventos ({100*pop['direct_parent_mismatch']/n:.2f}%) possuem r8 direto diferente do parent lógico do r9. Há {layers['r8_parent']['cells']} parents r8 ocupados. A hierarquia H3 tem contenção lógica exata, mas contenção geográfica aproximada ([documentação H3](https://h3geo.org/docs/highlights/indexing/)).",
             'A comparação mantém r8 direto como baseline e cria r8_parent em separado pela soma dos eventos de seus filhos r9. Fallback conceitual: usar r9 se houver suporte; caso contrário consultar seu parent r8 com suporte; se ambos falharem, indicar suporte insuficiente. Nunca substituir automaticamente por dado de outra célula r8 direta.',
             result_table(results['hierarchy'], [('minimum_sample_size','n mínimo'),('scenario','Cenário'),('choice','Destino conceitual'),('r9_cells','Células r9'),('events','Eventos')]),
             'Cada evento pertence a exatamente uma decisão em cada cenário. Os totais apresentados não somam novamente os eventos do parent, que já inclui filhos. Uma futura consulta deve retornar um nível por vez e explicitar o nível usado. Não implementamos roteamento no Risk Engine.',
             '## Limitações e reprodutibilidade',
             'A triagem temporal é uma hipótese de descoberta, não um teste de significância ou confiança calibrada. A mesma janela é usada para explorar e avaliar os cortes; validação fora da amostra e em janelas móveis ainda é necessária. Datas de ocorrência em 2026 não significam coleta completa até dezembro. Os vieses de registro, geocodificação e seleção geográfica da fonte permanecem.',
             'SQL reutilizável em `data-pipeline/sql/spatial/`, dialeto SQLite, executado em conexão em memória. Parquets de diagnóstico em `data/processed/spatial/business/`, ignorados pelo Git. Todos os identificadores por célula ficam nesses arquivos internos, ordenados por layer/h3_cell, sem ranking público.',
             table(['Entrada','SHA-256'],sorted(hashes.items())), table(['Saída interna','SHA-256'],sorted(output_hashes.items())),
             '## Recomendações provisórias', recommendation_text(results)]
    return '\n\n'.join(parts) + '\n'


def recommendation_text(results):
    rows = {r['minimum_sample_size']: r for r in results['sample_sizes'] if r['layer']=='r8_direct'}
    # Reviewed recommendation for this discovery, not a production gate or algorithm.
    chosen = rows[20]
    higher, strict = rows[30], rows[50]
    rationale = (f"20 eventos por célula/janela como candidato inicial, sempre combinado à triagem temporal: cobre {chosen['events_percentage']:.2f}% dos eventos "
                 f"({chosen['temporal_events_percentage']:.2f}% com triagem temporal), versus "
                 f"{higher['events_percentage']:.2f}% para 30 e {strict['events_percentage']:.2f}% para 50. "
                 f"De 20 para 30 perde-se {chosen['events_percentage']-higher['events_percentage']:.2f} pontos percentuais de cobertura "
                 f"e reduz-se de {chosen['concentrated_cells']} para {higher['concentrated_cells']} células concentradas; "
                 "a triagem temporal é mais direta para esse problema que elevar apenas n. "
                 "Usar 30/50 como cenários mais conservadores. Não é garantia estatística; reavaliar por categoria, janela recente e validação fora da amostra.")
    return table(['Parâmetro','Recomendação'], [
        ('baseline_resolution','8, provisória, usando indexação direta na análise de baseline.'),
        ('detail_resolution','9, apenas onde o próprio recorte tem suporte de volume e diversidade temporal.'),
        ('minimum_sample_size',rationale),
        ('hierarchical_fallback','r9 → parent lógico r8; exigir suporte também no parent, sem misturar agregados r8 diretos. Se ambos insuficientes, manter indisponibilidade explícita. Ainda conceitual.'),
        ('spatial_confidence','Representar evidências separadas: n, active_days, active_months, max_day_share, top3_day_share, cobertura EXACT/PERIOD_ONLY/UNKNOWN, qualidade geográfica e nível espacial usado. Não converter agora em score ou probabilidade. Triagem temporal exploratória: ≥5 dias, ≥2 meses, ≤25% em um dia e ≤50% em três dias, sujeita à revisão humana.')])


def run(processed_dir=ROOT/'data/processed', output_dir=ROOT/'data/processed/spatial/business', report_path=ROOT/'reports/cellphones_2026_spatial_business_discovery.md'):
    processed_dir, output_dir, report_path = processed_dir.resolve(), output_dir.resolve(), report_path.resolve()
    if output_dir.is_relative_to(ROOT/'data/raw') or report_path.is_relative_to(ROOT/'data/raw') or report_path.suffix != '.md':
        raise ValueError('Use non-raw output paths and a Markdown report.')
    hashes = {name:fingerprint(processed_dir/name) for name in INPUT_NAMES}
    values = load_population(processed_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(':memory:')) as connection, TemporaryDirectory(prefix='.discovery-', dir=output_dir) as temporary:
        initialize(connection, values)
        results = analyze(connection)
        validate(connection, results)
        cells = [dict(row) for row in connection.execute('SELECT * FROM cell_metrics ORDER BY layer,h3_cell')]
        monthly = query(connection, '14_cell_months.sql')
        staged = Path(temporary)
        for name, data in [('cellphones_2026_business_cells.parquet',cells),('cellphones_2026_business_months.parquet',monthly)]:
            pq.write_table(pa.Table.from_pylist(data), staged/name, compression='zstd')
            if pq.read_table(staged/name).num_rows != len(data):
                raise RuntimeError('Output roundtrip row count failed.')
        (staged/'cellphones_2026_business_summary.json').write_text(json.dumps(results,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')
        if hashes != {name:fingerprint(processed_dir/name) for name in INPUT_NAMES}:
            raise RuntimeError('Input changed during analysis; outputs not published.')
        output_hashes = {path.name:fingerprint(path) for path in sorted(staged.iterdir())}
        report = render_report(results, hashes, output_hashes)
        for path in sorted(staged.iterdir()):
            path.replace(output_dir/path.name)
        report_path.parent.mkdir(parents=True,exist_ok=True)
        report_path.write_text(report,encoding='utf-8',newline='\n')
    print(f"Business discovery: {results['population']['events']} eventos de 2026; relatório {report_path.name}.")
    return results


def main():
    parser = argparse.ArgumentParser(description='Spatial business discovery using reusable local SQL.')
    parser.add_argument('--processed-dir',type=Path,default=ROOT/'data/processed')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'data/processed/spatial/business')
    parser.add_argument('--report',type=Path,default=ROOT/'reports/cellphones_2026_spatial_business_discovery.md')
    args = parser.parse_args()
    run(args.processed_dir,args.output_dir,args.report)


if __name__ == '__main__':
    main()
