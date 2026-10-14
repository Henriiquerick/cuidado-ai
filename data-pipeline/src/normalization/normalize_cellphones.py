"""CLI: read SSP XLSX, write local canonical Parquet layers and an aggregate report."""

from __future__ import annotations

import argparse
from collections import Counter
from itertools import groupby
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

# Supports both the documented direct-file CLI and package imports in tests.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook
import pyarrow as pa
import pyarrow.parquet as pq

from discovery.analyze_cellphones import DiscoveryError, REQUIRED, fingerprint, is_missing, table
from normalization.cellphones import (
    PIPELINE_VERSION, RAW_FIELDS, TEXT_FIELDS, aggregate_event, normalize_record,
)
from normalization.schemas import event_schema, record_schema

PIPELINE_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_NAMES = ("cellphone_records.parquet", "cellphone_events.parquet", "cellphone_events_sp_capital.parquet")
BATCH_SIZE = 5000


class Statistics:
    def __init__(self):
        self.records = 0
        self.events = 0
        self.linked_records = 0
        self.ambiguous = 0
        self.multirecord = 0
        self.record_categories = Counter()
        self.event_categories = Counter()
        self.location = Counter()
        self.event_location_sets = Counter()
        self.precision = Counter()
        self.event_precision_sets = Counter()
        self.time_presence = Counter()
        self.vehicle_records = Counter()
        self.vehicle_events = Counter()
        self.capital = Counter()
        self.occurrence_years = Counter()
        self.registration_years = Counter()
        self.issues = Counter()
        self.conflicts = Counter()
        self.excluded_records = 0
        self.excluded_events = 0
        self.auxiliary_sheets = []
        self.blank_rows = 0
        self.sheets = Counter()
        self.missing_columns = {}

    def add_record(self, record):
        self.records += 1
        self.sheets[record["source_sheet"]] += 1
        self.record_categories[record["crime_category"]] += 1
        self.location[record["location_quality"]] += 1
        self.precision[record["time_precision"]] += 1
        self.time_presence[(record["hour_present"], record["period_present"])] += 1
        self.vehicle_records[record["vehicle_context"]] += 1
        self.occurrence_years[str(record["occurrence_year"])] += 1
        self.registration_years[str(record["registration_year"])] += 1
        self.issues.update(record["normalization_issues"])
        self.excluded_records += record["criminal_risk_excluded"]

    def add_event(self, event):
        self.events += 1
        self.linked_records += event["record_count"]
        self.ambiguous += event["crime_ambiguous"]
        self.multirecord += event["record_count"] > 1
        self.event_categories[event["crime_category"]] += 1
        self.capital[event["capital_status"]] += 1
        self.event_location_sets[", ".join(event["location_quality_values"])] += 1
        self.event_precision_sets[", ".join(event["time_precision_values"])] += 1
        self.vehicle_events[event["vehicle_context"]] += 1
        self.conflicts.update(event["conflict_fields"])
        self.excluded_events += event["criminal_risk_excluded"]


def write_batch(writer, rows, schema):
    if rows:
        writer.write_table(pa.Table.from_pylist(rows, schema=schema), row_group_size=BATCH_SIZE)
        rows.clear()


def create_records(source, target, source_hash, stats):
    schema = record_schema()
    workbook = load_workbook(source, read_only=True, data_only=False)
    try:
        with pq.ParquetWriter(target, schema, compression="zstd") as writer:
            batch = []
            for sheet in workbook:
                iterator = sheet.iter_rows(values_only=True)
                header = next(iterator, None)
                if header is None:
                    stats.auxiliary_sheets.append(sheet.title)
                    continue
                columns = [str(v).strip() if not is_missing(v) else f"UNNAMED_{i}" for i, v in enumerate(header)]
                if not any(c in columns for c in REQUIRED):
                    stats.auxiliary_sheets.append(sheet.title)
                    continue
                absent = sorted(set(REQUIRED) - set(columns))
                if absent or len(columns) != len(set(columns)):
                    raise DiscoveryError(f"Aba {sheet.title}: esquema inválido; colunas principais ausentes: {', '.join(absent)}; verifique nomes duplicados.")
                optional = set(RAW_FIELDS.values()) | set(TEXT_FIELDS.values())
                stats.missing_columns[sheet.title] = sorted(optional - set(columns))
                for row_number, values in enumerate(iterator, 2):
                    if all(is_missing(v) for v in values):
                        stats.blank_rows += 1
                        continue
                    record = normalize_record(dict(zip(columns, values)), source.name, source_hash, sheet.title, row_number)
                    batch.append(record)
                    stats.add_record(record)
                    if len(batch) == BATCH_SIZE:
                        write_batch(writer, batch, schema)
                    if stats.records % 50000 == 0:
                        print(f"Registros normalizados: {stats.records}", flush=True)
            write_batch(writer, batch, schema)
    finally:
        workbook.close()
    if not stats.records:
        raise DiscoveryError("Nenhum registro encontrado em abas de dados.")


def sorted_records(path):
    # Columnar sort in memory; avoids retaining all rows as Python dictionaries.
    records = pq.read_table(path).sort_by([("bo_key", "ascending"), ("record_id", "ascending")])
    for batch in records.to_batches(max_chunksize=BATCH_SIZE):
        yield from batch.to_pylist()


def create_events(records_path, events_path, capital_path, stats):
    schema = event_schema()
    with (pq.ParquetWriter(events_path, schema, compression="zstd") as writer,
          pq.ParquetWriter(capital_path, schema, compression="zstd") as capital_writer):
        batch, capital_batch = [], []
        for _, group in groupby(sorted_records(records_path), key=lambda record: record["bo_key"]):
            event = aggregate_event(list(group))
            stats.add_event(event)
            batch.append(event)
            if event["capital_status"] == "CONFIRMED":
                capital_batch.append(event)
            if len(batch) == BATCH_SIZE:
                write_batch(writer, batch, schema)
            if len(capital_batch) == BATCH_SIZE:
                write_batch(capital_writer, capital_batch, schema)
            if stats.events % 50000 == 0:
                print(f"Eventos agregados: {stats.events}", flush=True)
        write_batch(writer, batch, schema)
        write_batch(capital_writer, capital_batch, schema)


def verify_outputs(directory, stats):
    counts = [stats.records, stats.events, stats.capital["CONFIRMED"]]
    schemas = [record_schema(), event_schema(), event_schema()]
    for name, count, schema in zip(OUTPUT_NAMES, counts, schemas):
        with pq.ParquetFile(directory / name) as file:
            if file.metadata.num_rows != count or not file.schema_arrow.equals(schema):
                raise RuntimeError("Falha de validação de contagem ou schema Parquet: " + name)
    if stats.records != stats.linked_records:
        raise RuntimeError("Agregação perdeu registros: soma de record_count não confere.")


def counter_table(counts, denominator):
    return table(["Valor", "Quantidade", "%"],
                 [(key, count, f"{100 * count / denominator:.2f}" if denominator else "0.00")
                  for key, count in sorted(counts.items(), key=lambda pair: str(pair[0]))])


def render_report(source, source_hash, stats, output_hashes):
    both = stats.time_presence[(True, True)]
    neither = stats.time_presence[(False, False)]
    parts = ["# Canonicalização de celulares SSP-SP — Sprint 1.2",
             f"Fonte: `{source.name}`. Pipeline: `{PIPELINE_VERSION}`.",
             f"SHA-256 bruto: `{source_hash}`. Hash confirmado antes e depois da execução; arquivo aberto somente para leitura.",
             "## Contagens", table(["Métrica", "Quantidade"], [
                 ("Raw rows (linhas não vazias das abas de dados)", stats.records),
                 ("Canonical records", stats.records), ("Unique events (BOs)", stats.events),
                 ("Registros vinculados aos eventos (soma de record_count)", stats.linked_records),
                 ("Eventos com múltiplos registros", stats.multirecord),
                 ("Eventos ambíguos por rubrica", stats.ambiguous),
                 ("Capital events confirmados", stats.capital["CONFIRMED"]),
                 ("Eventos com referência à capital e cidade conflitante/ausente", stats.capital["CONFLICT_OR_MISSING"]),
                 ("Linhas completamente vazias", stats.blank_rows),
                 ("Registros excluídos de uso criminal futuro", stats.excluded_records),
                 ("Eventos excluídos de uso criminal futuro", stats.excluded_events)]),
             "## Crime category", "Contagens exclusivas. Eventos ambíguos não entram nas quatro categorias simples.",
             "### Records", counter_table(stats.record_categories, stats.records),
             "### Events", counter_table(stats.event_categories, stats.events),
             "## Qualidade das coordenadas", "### Records", counter_table(stats.location, stats.records),
             "### Events — conjuntos de qualidades presentes", counter_table(stats.event_location_sets, stats.events),
             "## Tempo", "### Coexistência dos campos preenchidos",
             table(["HORA_OCORRENCIA", "DESCR_PERIODO", "Registros"],
                   [(hour, period, stats.time_presence[(hour, period)]) for hour, period in
                    ((True, True), (True, False), (False, True), (False, False))]),
             f"Mutuamente exclusivos neste snapshot: {'sim' if both == 0 else 'não'}. Ambos preenchidos: {both}; ambos ausentes: {neither}. Esta observação não é imposta como regra a futuros datasets.",
             "### Time precision — records", counter_table(stats.precision, stats.records),
             "### Time precision — conjuntos por evento", counter_table(stats.event_precision_sets, stats.events),
             "### Ano de ocorrência — records", counter_table(stats.occurrence_years, stats.records),
             "### Ano de registro — records", counter_table(stats.registration_years, stats.records),
             "## Vehicle context", "True = ao menos uma evidência textual explicitamente mapeada; False = nenhuma evidência mapeada, sem afirmar ausência de veículo.",
             "### Records", counter_table(stats.vehicle_records, stats.records),
             "### Events", counter_table(stats.vehicle_events, stats.events),
             "## Conflitos por campo", "Quantidade de eventos com mais de um valor distinto não nulo; inclui diferenças de proveniência e objetos. Ausências ficam em field_null_counts. Não são todos conflitos criminais.",
             counter_table(stats.conflicts, stats.events),
             "## Decisões",
             "- Uma linha canônica por linha não vazia das abas de dados; sem deduplicação por BO, objeto ou conteúdo. Abas auxiliares: " + ", ".join(stats.auxiliary_sheets) + ".",
             "- bo_key usa SHA-256 de uma tupla JSON de NOME_DELEGACIA, ANO_BO e NUM_BO, com espaços externos removidos. Sem fusão aproximada de delegacias. Chaves incompletas recebem chave isolada por record_id e sinalização INCOMPLETE.",
             "- record_id usa hash do arquivo, nome da aba e número físico da linha: estável no mesmo snapshot, distinto para linhas idênticas em posições diferentes. Não é identidade entre revisões do XLSX. event_id depende de bo_key.",
             "- Campos *_raw retêm strings originais, inclusive NULL e espaços; escalares são serializados em texto com tipos em raw_cell_types. Datas/horas numéricas formatadas são interpretadas pelo leitor Excel. Nenhuma célula é regravada. Célula vazia e marcador NULL viram ausência apenas nas colunas normalizadas.",
             "- Cidades e bairros normalizados removem acentos, colapsam espaços e usam caixa alta. S.PAULO vira SAO PAULO. Não há geocodificação nem correção de endereço.",
             "- Geografia mantém coordenadas numéricas inclusive quando inválidas; texto não numérico vira null na coluna numérica e permanece no raw. INVALID_GLOBAL tem prioridade sobre MISSING. Envelope esperado aproximado do Brasil: latitude [-34,6], longitude [-74,-34]. VALID não comprova fronteira, endereço ou precisão.",
             "- EXACT exige hora interpretável; PERIOD_ONLY exige A tarde, A noite, Pela manhã ou De madrugada. Em hora incerta e períodos desconhecidos são UNKNOWN quando não há hora válida. Se hora e período coexistirem, ambos são preservados e a hora válida define EXACT; nenhuma coerência semântica é presumida.",
             "- occurrence_year vem de DATA_OCORRENCIA_BO; registration_year vem de ANO_REGISTRO_BO. Não se usa ano do nome do arquivo. report_datetime preserva horário local sem inventar fuso.",
             "- Somente Furto (art. 155), Roubo (art. 157) e Perda/Extravio são mapeados para phone_theft, phone_robbery e lost_or_misplaced; demais rubricas são other. Mapeamento ignora caixa, acentos e espaços repetidos, sem classificação por palavras parciais.",
             "- Evento com mais de uma rubrica normalizada recebe crime_ambiguous=true e crime_category=ambiguous, inclusive combinações que cairiam em other. Compatibilidade entre rubricas diferentes não é presumida nesta versão. category_counts e rubric_raw_values preservam a composição.",
             "- criminal_risk_excluded=true para lost_or_misplaced, other e eventos ambíguos. Eventos mistos com perda/extravio também são excluídos. False apenas não aciona esta exclusão taxonômica; não autoriza cálculo de risco, nem dispensa qualidade temporal/geográfica.",
             "- Cada evento preserva record_ids, record_count, conjuntos *_values, field_null_counts, conflict_fields e pares de coordenadas com contagens em location_observations. A associação completa dos atributos continua nos records ligados pelos IDs. Nenhum campo variável é resolvido pela primeira linha.",
             "- Capital confirmada exige que todos os registros do evento tenham cidade normalizada SAO PAULO. Eventos mistos ou parcialmente sem cidade ficam no arquivo geral. Classificação criminal ambígua não remove um evento geograficamente confirmado da capital.",
             "- vehicle_context usa igualdade textual normalizada em DESCR_CONDUTA, DESCR_TIPOLOCAL ou DESCR_SUBTIPOLOCAL com: Interior de Veículo, Interior de Veículo Particular, Interior de Veículo de Carga, Veículo em movimento ou Veículo. vehicle_evidence preserva campo e valor. Não se infere arrombamento.",
             "- Parquet tem schemas explícitos e compressão ZSTD. Escrita intermediária em pasta temporária dentro de processed; publicação após validação de schema, contagens e hash do bruto. O relatório contém apenas agregados. Os três Parquets são internos e ignorados pelo Git.",
             "## Warnings",
             f"- {stats.ambiguous} eventos têm rubricas distintas e classificação ambígua.",
             f"- {stats.location['INVALID_GLOBAL']} registros com coordenadas globalmente inválidas; {stats.location['OUTSIDE_EXPECTED_REGION']} fora do envelope esperado; {stats.location['MISSING']} com coordenadas ausentes. Todos preservados.",
             f"- {stats.precision['UNKNOWN']} registros com precisão temporal UNKNOWN.",
             f"- {stats.capital['CONFLICT_OR_MISSING']} eventos com menção à capital não foram incluídos no recorte por conflito/ausência de cidade.",
             "- phone_robbery é categoria desta camada canônica aprovada na Sprint 1.2; o contrato de risco existente permanece independente e exigirá mapeamento explícito em etapa futura.",
             "### Ocorrências de normalização", counter_table(stats.issues, stats.records),
             "### Colunas opcionais ausentes", table(["Aba", "Colunas"], [(name, ", ".join(fields) or "nenhuma") for name, fields in sorted(stats.missing_columns.items())]),
             "## Integridade das saídas", table(["Arquivo", "SHA-256"], sorted(output_hashes.items()))]
    return "\n\n".join(parts) + "\n"


def run(source, output_dir, report_path):
    source, output_dir, report_path = source.resolve(), output_dir.resolve(), report_path.resolve()
    if not source.is_file():
        raise DiscoveryError("Arquivo de entrada não encontrado.")
    raw_dir = PIPELINE_ROOT / "data" / "raw"
    if output_dir.is_relative_to(raw_dir) or report_path.is_relative_to(raw_dir):
        raise DiscoveryError("Saídas não podem ficar no diretório bruto.")
    targets = [output_dir / name for name in OUTPUT_NAMES] + [report_path]
    if source in targets or len(set(targets)) != len(targets) or report_path.suffix.lower() != ".md":
        raise DiscoveryError("Caminhos de saída inválidos ou sobrepostos à entrada.")
    source_hash = fingerprint(source)
    stats = Statistics()
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".normalization-", dir=output_dir) as temporary:
        staged = Path(temporary)
        create_records(source, staged / OUTPUT_NAMES[0], source_hash, stats)
        create_events(*(staged / name for name in OUTPUT_NAMES), stats)
        verify_outputs(staged, stats)
        if fingerprint(source) != source_hash:
            raise RuntimeError("Arquivo bruto mudou durante a execução. Saídas não publicadas.")
        hashes = {name: fingerprint(staged / name) for name in OUTPUT_NAMES}
        report = render_report(source, source_hash, stats, hashes)
        for name in OUTPUT_NAMES:
            (staged / name).replace(output_dir / name)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8", newline="\n")
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description="Canonicaliza celulares SSP-SP sem alterar a fonte.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--output-dir", type=Path, default=PIPELINE_ROOT / "data" / "processed")
    parser.add_argument("--report", type=Path, default=PIPELINE_ROOT / "reports" / "cellphones_2026_normalization.md")
    args = parser.parse_args(argv)
    try:
        stats = run(args.file, args.output_dir, args.report)
    except DiscoveryError as exc:
        parser.error(str(exc))
    print(f"Concluído: {stats.records} records; {stats.events} events; {stats.ambiguous} ambíguos; {stats.capital['CONFIRMED']} eventos da capital.")
    print(f"Hora e período simultâneos: {stats.time_presence[(True, True)]}. Bruto preservado por SHA-256.")
    print(f"Relatório: {args.report.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
