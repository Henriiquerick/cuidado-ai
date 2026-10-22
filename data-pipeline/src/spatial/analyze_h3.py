"""Compare configurable H3 resolutions on an identical canonical event population."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h3
import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint, table
from normalization.schemas import event_schema
from spatial.h3_foundation import CAPITAL_ENVELOPE, TIME_FIELDS, aggregate_cells, prepare_event, resolution_metrics, spatial_row, validate_resolution

ROOT = Path(__file__).resolve().parents[2]
VERSION = "cellphones-h3-1.4.0"
INPUT_COLUMNS = ["event_id", "capital_status", "city_normalized_values", "criminal_risk_excluded", "crime_ambiguous",
                 "crime_category", "location_observations", "field_null_counts", "time_precision_values", "vehicle_context"] + [field + "_values" for field in TIME_FIELDS]


def spatial_schema():
    return pa.schema([("event_id", pa.string()), ("h3_cell", pa.string()), ("h3_resolution", pa.int32()),
                      ("crime_category", pa.string()), ("occurrence_date", pa.date32()),
                      ("occurrence_time", pa.time64("us")), ("occurrence_period", pa.string()),
                      ("time_precision", pa.string()), ("vehicle_context", pa.bool_()), ("temporal_conflict", pa.bool_())],
                     metadata={"pipeline_version": VERSION})


def cell_schema():
    return pa.schema([("h3_cell", pa.string()), ("h3_resolution", pa.int32())] +
                     [(name, pa.int64()) for name in ("total_events", "phone_theft_events", "phone_robbery_events", "exact_time_events", "period_only_events", "vehicle_context_events")] +
                     [(name, pa.float64()) for name in ("robbery_share", "center_latitude", "center_longitude", "area_km2")],
                     metadata={"pipeline_version": VERSION})


def select_events(source, capital_envelope):
    accepted, exclusions, seen = [], Counter(), set()
    with pq.ParquetFile(source) as file:
        expected = event_schema()
        for name in INPUT_COLUMNS:
            if name not in file.schema_arrow.names or file.schema_arrow.field(name).type != expected.field(name).type:
                raise ValueError("Missing or incompatible canonical field: " + name)
        for batch in file.iter_batches(columns=INPUT_COLUMNS, batch_size=5000):
            for event in batch.to_pylist():
                if not event["event_id"] or event["event_id"] in seen:
                    raise ValueError("Missing or duplicate event_id in input.")
                seen.add(event["event_id"])
                prepared, reason = prepare_event(event, capital_envelope)
                if reason:
                    exclusions[reason] += 1
                else:
                    accepted.append(prepared)
    if not accepted:
        raise ValueError("No spatially eligible events after selection.")
    return sorted(accepted, key=lambda event: event["event_id"]), exclusions, len(seen)


def distribution_svg(all_cells):
    """Local descriptive map; polygons only, no external basemap or risk labels."""
    points = [point for cells in all_cells.values() for cell in cells for point in h3.cell_to_boundary(cell["h3_cell"])]
    lat_min, lat_max = min(p[0] for p in points), max(p[0] for p in points)
    lon_min, lon_max = min(p[1] for p in points), max(p[1] for p in points)
    cosine = math.cos(math.radians((lat_min + lat_max) / 2))
    count_max = max(cell["total_events"] for cells in all_cells.values() for cell in cells)
    width = 460 * len(all_cells)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="590" viewBox="0 0 {width} 590">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="20" y="25" font-family="sans-serif" font-size="17">Eventos por célula H3 — população e escala comuns</text>']
    for index, (resolution, cells) in enumerate(sorted(all_cells.items())):
        left = 460 * index + 30
        scale = min(400 / max((lon_max - lon_min) * cosine, 1e-9), 430 / max(lat_max - lat_min, 1e-9))
        parts += [f'<text x="{left}" y="55" font-family="sans-serif" font-size="16">Resolução {resolution}: {len(cells)} células</text>']
        for cell in cells:
            vertices = " ".join(f"{left + (lon-lon_min)*cosine*scale:.2f},{80 + (lat_max-lat)*scale:.2f}" for lat, lon in h3.cell_to_boundary(cell["h3_cell"]))
            tone = math.log1p(cell["total_events"]) / math.log1p(count_max)
            color = f"rgb({round(225-195*tone)},{round(239-144*tone)},{round(250-110*tone)})"
            parts.append(f'<polygon points="{vertices}" fill="{color}" stroke="#7893a5" stroke-width="0.15"><title>{cell["h3_cell"]}: {cell["total_events"]} eventos</title></polygon>')
        parts.append(f'<text x="{left}" y="530" font-family="sans-serif" font-size="11">Norte acima; contagens em escala logarítmica comum.</text>')
    parts += [f'<text x="20" y="555" font-family="sans-serif" font-size="12">Azul claro: 1 evento; azul escuro: {count_max} eventos. Branco: sem célula ocupada representada; não indica segurança.</text>',
              '<text x="20" y="576" font-family="sans-serif" font-size="12">Recorte pela cidade declarada na SSP; sem validação de limite municipal. Mapa analítico interno, sem mapa-base.</text>', '</svg>']
    return "\n".join(parts)


def report_text(source, source_hash, population, exclusions, input_count, metrics, all_cells, hashes, capital_envelope):
    headers = ["Resolução", "Células", "Média", "Mediana", "p90", "p95", "1 evento", "1–5 eventos", "Máximo", "MB Parquet"]
    rows = [(m["h3_resolution"], m["occupied_cells"], f'{m["mean"]:.2f}', m["median"], f'{m["p90"]:.2f}', f'{m["p95"]:.2f}',
             m["singleton_cells"], f'{m["few_cells"]} ({100*m["few_cells"]/m["occupied_cells"]:.2f}%)', m["maximum"], f'{m["parquet_bytes"]/1e6:.2f}') for m in metrics]
    years = Counter(e["occurrence_date"].year if e["occurrence_date"] else "unknown" for e in population)
    parts = ["# H3 Spatial Foundation — celulares SSP-SP 2026", f"Pipeline `{VERSION}`; h3-py `{h3.__version__}`. Entrada: `{source.name}`; SHA-256 `{source_hash}`.",
             "## População e exclusões", table(["Etapa", "Eventos"], [("Entrada", input_count), *sorted(exclusions.items()), ("Espacialmente elegíveis", len(population))]),
             "As exclusões são mutuamente exclusivas, na ordem: capital, exclusão criminal, categoria/ambiguidade, ausência de localização válida, múltiplas localizações válidas, fora do envelope local. Cada evento conta uma vez por resolução. A população é idêntica em todas as resoluções; nenhum BO é ponderado pelo número de records.",
             f"Envelope local configurável (sul, norte, oeste, leste): {tuple(capital_envelope)}. Padrão baseado no retângulo de distritos publicado no [DataGEO](https://datageo.ambiente.sp.gov.br/geoportal/catalog/search/resource/details.page?uuid=%7B10787319-DEDC-42F7-BB0A-36CA918C4B82%7D): latitude [-24.00,-23.36], longitude [-46.84,-46.36], acrescido de margem analítica de 0,05° por lado. Fonte histórica (2011, metadado 2014); margem é decisão desta análise, não limite oficial atual. A checagem remove incoerências espaciais evidentes e não prova pertença municipal.",
             "Somente capital_status=CONFIRMED, city_normalized_values=[SAO PAULO], criminal_risk_excluded=false, crime_ambiguous=false e phone_theft/phone_robbery. Observações exigem location_quality=VALID e revalidação numérica finita/global/envelope brasileiro. Observações de outras qualidades são ignoradas, nunca corrigidas. Exige-se exatamente um par válido distinto; pontos divergentes não são fundidos mesmo se caírem na mesma célula.",
             f"Eventos aceitos com observações adicionais ignoradas: {sum(e['ignored_location_observations'] > 0 for e in population)}. Conflitos temporais preservados como nulos/UNKNOWN: {sum(e['temporal_conflict'] for e in population)}.",
             "## Comparação", table(headers, rows),
             "Métricas sobre células ocupadas, não sobre todas as células do município. Poucos eventos = 1 a 5 (inclui singletons); limiar apenas descritivo. p90/p95 usam interpolação linear em (n−1)×p. Total acumulado de todos os anos presentes, sem denominador populacional ou ajuste por exposição. robbery_share = roubos/(furtos+roubos); é composição das ocorrências selecionadas, não probabilidade de vitimização.",
             table(["Resolução", "Área média global km²", "Aresta média global m", "% eventos em células com 1–5", "% eventos na maior célula"],
                   [(m['h3_resolution'], f"{m['average_area_km2']:.4f}", f"{m['average_edge_m']:.1f}", f"{100*m['few_event_share']:.2f}", f"{100*m['largest_cell_share']:.2f}") for m in metrics]),
             "Áreas e arestas médias globais são calculadas pela biblioteca; células locais variam. Fonte: [tabelas oficiais H3](https://h3geo.org/docs/core-library/restable/).",
             "## Distribuição espacial", "Mapa interno em `data/processed/spatial/cellphones_h3_distribution.svg`, com mesma extensão e escala de contagem nas três resoluções. Os Parquets de células incluem centros e área; o índice H3 permite obter o polígono. Não são exibidos pontos de eventos individuais.",
             "A capital é identificada pelo campo de cidade da camada canônica e pelo envelope local de plausibilidade. VALID sozinho verifica apenas um envelope brasileiro. Nenhuma dessas verificações comprova fronteira municipal nem precisão de geocodificação. Concentrações devem ser auditadas antes de uso operacional; não foi introduzida uma malha territorial externa."]
    for resolution, cells in sorted(all_cells.items()):
        bands = Counter()
        for cell in cells:
            count = cell['total_events']
            bands['1' if count == 1 else '2–5' if count <= 5 else '6–20' if count <= 20 else '21–100' if count <= 100 else '>100'] += 1
        parts += [f"### Resolução {resolution}", table(["Faixa de eventos", "Células"], [(band, bands[band]) for band in ('1','2–5','6–20','21–100','>100')]),
                  table(["Top célula", "Eventos", "Furtos", "Roubos"], [(c['h3_cell'], c['total_events'], c['phone_theft_events'], c['phone_robbery_events']) for c in sorted(cells, key=lambda c: (-c['total_events'], c['h3_cell']))[:10]]),
                  f"Extensão dos centros ocupados: latitude {min(c['center_latitude'] for c in cells):.3f} a {max(c['center_latitude'] for c in cells):.3f}; longitude {min(c['center_longitude'] for c in cells):.3f} a {max(c['center_longitude'] for c in cells):.3f}."]
    parts += ["## Tempo e contexto", table(["Ano de ocorrência", "Eventos"], sorted(years.items(), key=lambda p: str(p[0]))),
              table(["Precisão temporal", "Eventos"], sorted(Counter(e['time_precision'] for e in population).items())),
              f"Eventos com contexto veicular: {sum(e['vehicle_context'] is True for e in population)}. Datas/horas/períodos só são escalares quando consensuais e sem ausência parcial; divergências ficam nulas, com temporal_conflict=true e precisão UNKNOWN. As listas originais seguem na camada canônica pelo event_id.",
              "## Trade-offs e recomendação", reviewed_recommendation(source_hash, metrics, capital_envelope),
              "- Precisão espacial: resolução mais fina localiza a célula com maior detalhe, mas não melhora a precisão da coordenada SSP. Resolução 10 pode dar aparência de precisão superior à fonte.",
              "- Estabilidade: subdividir a mesma população aumenta a quantidade de células esparsas. Recortes futuros por hora, categoria e janela recente reduzirão mais o suporte; estas métricas acumuladas não comprovam estabilidade nesses recortes.",
              "- Privacidade: células menores e combinação com data/hora facilitam singularização. H3 não anonimiza eventos. Parquets por evento são internos, ignorados pelo Git; publicação exigirá regras adicionais de agregação/supressão.",
              "- Volume: os eventos exportados têm a mesma contagem por resolução; a quantidade de agregados e polígonos cresce. A tabela mede os bytes reais dos dois Parquets por nível.",
              "- Geofencing: células maiores reduzem o número de regiões candidatas, mas antecipam/ampliam a área de alerta. Células menores exigem atualização mais frequente. Hexágonos não são geofences circulares nativas; adaptação e limites do sistema operacional continuam pendentes.",
              "- Mapa: resolução 8 facilita visão geral, 9 pode oferecer detalhe intermediário, 10 exige zoom e tratamento de esparsidade. Ausência de dados ou poucas ocorrências não indica segurança.",
              "## Warnings e integridade", "Nenhum Risk Score, rótulo de segurança, API, banco ou serviço externo foi implementado. Recorte sem malha municipal oficial; lacunas geográficas e exclusões podem enviesar a cobertura. A recomendação permanece provisória e revisável.",
              table(["Saída", "SHA-256"], sorted(hashes.items()))]
    return "\n\n".join(parts) + "\n"


def reviewed_recommendation(source_hash, metrics, capital_envelope):
    review_path = ROOT / 'src/spatial/resolution_review.json'
    if review_path.is_file():
        review = json.loads(review_path.read_text(encoding='utf-8'))
        if (review['source_sha256'] == source_hash and review['capital_envelope'] == list(capital_envelope)
                and review['occupied_cells'] == {str(m['h3_resolution']): m['occupied_cells'] for m in metrics}
                and review['total_events'] == metrics[0]['total_events']):
            return review['recommendation'] + ' A recomendação é revisável, não seleciona nem altera as saídas; --resolutions mantém todos os níveis solicitados.'
    return 'Não há recomendação revisada compatível com este snapshot/configuração. Compare as métricas antes de selecionar um nível. Nenhuma resolução de produção é escolhida automaticamente.'


def run(source, output_dir, report_path, resolutions=(8, 9, 10), capital_envelope=CAPITAL_ENVELOPE):
    south, north, west, east = capital_envelope
    if not all(math.isfinite(v) for v in capital_envelope) or not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError('Invalid capital envelope: expected south north west east.')
    resolutions = sorted(set(resolutions))
    if len(resolutions) < 3:
        raise ValueError("Compare at least three distinct resolutions.")
    for resolution in resolutions:
        validate_resolution(resolution)
    source, output_dir, report_path = source.resolve(), output_dir.resolve(), report_path.resolve()
    if not source.is_file():
        raise ValueError("Canonical input Parquet not found.")
    if output_dir.is_relative_to(ROOT / 'data/raw') or report_path.is_relative_to(ROOT / 'data/raw'):
        raise ValueError("Outputs cannot be inside raw data.")
    if report_path.suffix != '.md' or report_path == source:
        raise ValueError("Report must be a separate Markdown file.")
    before = fingerprint(source)
    population, exclusions, input_count = select_events(source, capital_envelope)
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics, all_cells, hashes = [], {}, {}
    with TemporaryDirectory(prefix='.h3-', dir=output_dir) as temporary:
        staged = Path(temporary)
        for resolution in resolutions:
            rows = [spatial_row(event, resolution) for event in population]
            cells = aggregate_cells(rows, resolution)
            all_cells[resolution] = cells
            names = (f'cellphone_spatial_events_r{resolution}.parquet', f'cellphone_h3_cells_r{resolution}.parquet')
            for name, data, schema in zip(names, (rows, cells), (spatial_schema(), cell_schema())):
                if output_dir / name == source:
                    raise ValueError('Output overlaps canonical input.')
                pq.write_table(pa.Table.from_pylist(data, schema=schema), staged / name, compression='zstd')
                check = pq.read_table(staged / name)
                if check.num_rows != len(data) or not check.schema.equals(schema):
                    raise RuntimeError('Parquet verification failed.')
                hashes[name] = fingerprint(staged / name)
            if sum(c['total_events'] for c in cells) != len(population):
                raise RuntimeError('Cell counts do not reconcile with eligible events.')
            metric = resolution_metrics(cells, resolution)
            metric['parquet_bytes'] = sum((staged / name).stat().st_size for name in names)
            metrics.append(metric)
            print(f"H3 {resolution}: {len(population)} eventos, {len(cells)} células, mediana {metric['median']}, p95 {metric['p95']:.2f}", flush=True)
        (staged / 'cellphones_h3_distribution.svg').write_text(distribution_svg(all_cells), encoding='utf-8', newline='\n')
        hashes['cellphones_h3_distribution.svg'] = fingerprint(staged / 'cellphones_h3_distribution.svg')
        if fingerprint(source) != before:
            raise RuntimeError('Canonical input changed during analysis; outputs not published.')
        report = report_text(source, before, population, exclusions, input_count, metrics, all_cells, hashes, capital_envelope)
        for path in sorted(staged.iterdir()):
            path.replace(output_dir / path.name)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding='utf-8', newline='\n')
    return metrics


def main():
    parser = argparse.ArgumentParser(description='Compare H3 resolutions for canonical São Paulo cellphone events.')
    parser.add_argument('file', type=Path)
    parser.add_argument('--resolutions', nargs='+', type=int, default=[8, 9, 10])
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/processed/spatial')
    parser.add_argument('--report', type=Path, default=ROOT / 'reports/cellphones_2026_h3_analysis.md')
    parser.add_argument('--capital-envelope', nargs=4, type=float, default=CAPITAL_ENVELOPE, metavar=('SOUTH', 'NORTH', 'WEST', 'EAST'))
    args = parser.parse_args()
    run(args.file, args.output_dir, args.report, args.resolutions, args.capital_envelope)


if __name__ == '__main__':
    main()
