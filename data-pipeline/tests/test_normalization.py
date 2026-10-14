"""Artificial fixtures only: canonical rules, lineage, conflicts and Parquet roundtrip."""

from datetime import date, datetime, time
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openpyxl import Workbook
import pyarrow.parquet as pq

from discovery.analyze_cellphones import fingerprint
from normalization.cellphones import (
    aggregate_event, crime_category, location_quality, make_bo_key, make_record_id,
    normalize_city, normalize_neighborhood, normalize_record, normalize_text,
    normalize_time, time_precision,
)
from normalization.normalize_cellphones import run


def synthetic_row(**changes):
    row = {"NOME_DELEGACIA": "SYNTHETIC STATION", "ANO_BO": 2026, "NUM_BO": "BO-1",
           "DATA_OCORRENCIA_BO": datetime(2024, 12, 31), "HORA_OCORRENCIA": time(19, 30),
           "DESCR_PERIODO": "NULL", "DATAHORA_REGISTRO_BO": datetime(2026, 1, 2, 9, 15),
           "ANO_REGISTRO_BO": 2026, "CIDADE": "S.PAULO", "BAIRRO": " CONSOLAÇÃO ",
           "LOGRADOURO": "SYNTHETIC STREET", "LATITUDE": -23.5, "LONGITUDE": -46.6,
           "RUBRICA": "Furto (art. 155)", "DESCR_CONDUTA": "Interior de Veículo",
           "DESCR_TIPOLOCAL": "Via Pública", "DESCR_SUBTIPOLOCAL": "Via Pública",
           "DESCR_TIPO_OBJETO": "Telecomunicação", "DESCR_SUBTIPO_OBJETO": "Telefone Celular",
           "MARCA_OBJETO": "SYNTHETIC BRAND", "PERSON_NAME": "NEVER_EXPORT_ME"}
    row.update(changes)
    return row


def record(number=2, **changes):
    return normalize_record(synthetic_row(**changes), "synthetic.xlsx", "synthetic-hash", "DATA", number)


class CanonicalRulesTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(normalize_text("  AÇÃO   PúBLICA "), "ACAO PUBLICA")
        for value in (None, " ", " NULL "):
            self.assertIsNone(normalize_text(value))
        self.assertEqual(normalize_text(0), "0")

    def test_city(self):
        for value in ("São Paulo", " s.paulo ", "SAO   PAULO"):
            self.assertEqual(normalize_city(value), "SAO PAULO")
        self.assertEqual(normalize_city("São Bernardo do Campo"), "SAO BERNARDO DO CAMPO")

    def test_neighborhood(self):
        self.assertEqual(normalize_neighborhood("CONSOLAÇÃO"), normalize_neighborhood("CONSOLACAO"))
        self.assertEqual(normalize_neighborhood("República"), "REPUBLICA")
        self.assertEqual(record()["neighborhood_raw"], " CONSOLAÇÃO ")

    def test_time_precision(self):
        self.assertEqual(time_precision(time(0), None), "EXACT")
        self.assertEqual(time_precision("19:30", "A noite"), "EXACT")
        self.assertEqual(time_precision("NULL", "Pela manhã"), "PERIOD_ONLY")
        self.assertEqual(time_precision("25:00", "A tarde"), "PERIOD_ONLY")
        self.assertEqual(time_precision(None, "Em hora incerta"), "UNKNOWN")
        self.assertEqual(time_precision(None, "unmapped"), "UNKNOWN")
        self.assertEqual(normalize_time("1:02:03"), time(1, 2, 3))
        self.assertEqual(normalize_time(0.5), time(12))
        both = record(DESCR_PERIODO="A noite")
        self.assertTrue(both["hour_present"] and both["period_present"])
        self.assertEqual(both["occurrence_period"], "A noite")

    def test_crime_mapping(self):
        self.assertEqual(crime_category("Furto (art. 155)"), "phone_theft")
        self.assertEqual(crime_category("Roubo (art. 157)"), "phone_robbery")
        self.assertEqual(crime_category("Perda/Extravio"), "lost_or_misplaced")
        self.assertEqual(crime_category("Tentativa de furto"), "other")
        self.assertEqual(crime_category(None), "other")
        self.assertTrue(record(RUBRICA="Perda/Extravio")["criminal_risk_excluded"])
        self.assertTrue(record(RUBRICA="Other rubric")["criminal_risk_excluded"])

    def test_location_quality(self):
        cases = [((-23.5, -46.6), "VALID"), (("-23,5", "-46,6"), "VALID"),
                 ((None, -46), "MISSING"), ((0, 0), "OUTSIDE_EXPECTED_REGION"),
                 ((91, -46), "INVALID_GLOBAL"), ((None, 181), "INVALID_GLOBAL"),
                 (("bad", -46), "INVALID_GLOBAL"), ((-23, float("inf")), "INVALID_GLOBAL")]
        for values, expected in cases:
            self.assertEqual(location_quality(*values), expected)
        invalid = record(LATITUDE="bad", LONGITUDE=0)
        self.assertEqual(invalid["latitude_raw"], "bad")
        self.assertIsNone(invalid["latitude"])
        self.assertEqual(invalid["longitude"], 0)

    def test_bo_key(self):
        self.assertEqual(make_bo_key(" A ", 2026, "1", "x"), make_bo_key("A", 2026, "1", "y"))
        self.assertNotEqual(make_bo_key("A|B", "C", "D", "x"), make_bo_key("A", "B|C", "D", "x"))
        self.assertNotEqual(make_bo_key("A", 2026, "1", "x"), make_bo_key("B", 2026, "1", "x"))
        self.assertNotEqual(make_bo_key(None, 2026, "1", "x"), make_bo_key(None, 2026, "1", "y"))
        self.assertEqual(make_bo_key(None, 2026, "1", "x")[1], "INCOMPLETE")

    def test_ids(self):
        self.assertEqual(make_record_id("hash", "DATA", 2), make_record_id("hash", "DATA", 2))
        self.assertNotEqual(make_record_id("hash", "DATA", 2), make_record_id("hash", "DATA", 3))
        self.assertNotEqual(make_record_id("hash", "DATA", 2), make_record_id("new", "DATA", 2))

    def test_years_and_raw(self):
        r = record()
        self.assertEqual(r["occurrence_year"], 2024)
        self.assertEqual(r["registration_year"], 2026)
        self.assertEqual(r["occurrence_date"], date(2024, 12, 31))
        self.assertEqual(r["occurrence_period_raw"], "NULL")
        self.assertIsNone(r["occurrence_period"])
        self.assertNotIn("NEVER_EXPORT_ME", str(r))

    def test_vehicle_evidence(self):
        self.assertTrue(record()["vehicle_context"])
        self.assertFalse(record(DESCR_CONDUTA="Outros", RUBRICA="Localização de veículo")["vehicle_context"])
        self.assertTrue(record(DESCR_CONDUTA=None, DESCR_SUBTIPOLOCAL="Veículo em movimento")["vehicle_context"])
        self.assertNotIn("vehicle_break_in", str(record()))

    def test_aggregation_keeps_every_record(self):
        rows = [record(), record(3, MARCA_OBJETO="SECOND BRAND", LATITUDE=-22.5, LONGITUDE=-45.6)]
        event = aggregate_event(rows)
        self.assertEqual(event, aggregate_event(list(reversed(rows))))
        self.assertEqual(event["record_count"], 2)
        self.assertEqual(event["record_ids"], sorted(r["record_id"] for r in rows))
        self.assertEqual(len(event["object_brand_values"]), 2)
        self.assertIn("object_brand", event["conflict_fields"])
        self.assertEqual(len(event["location_observations"]), 2)
        self.assertFalse(event["crime_ambiguous"])
        self.assertEqual(event["crime_category"], "phone_theft")
        self.assertEqual(event["capital_status"], "CONFIRMED")
        identical = aggregate_event([record(), record(3)])
        self.assertEqual(identical["record_count"], 2)
        self.assertEqual(identical["location_observations"][0]["record_count"], 2)

    def test_rubric_conflicts(self):
        for second in ("Roubo (art. 157)", "Perda/Extravio", "Unmapped rubric"):
            event = aggregate_event([record(), record(3, RUBRICA=second)])
            self.assertTrue(event["crime_ambiguous"])
            self.assertTrue(event["criminal_risk_excluded"])
            self.assertEqual(event["crime_category"], "ambiguous")
        other = aggregate_event([record(RUBRICA="Other A"), record(3, RUBRICA="Other B")])
        self.assertTrue(other["crime_ambiguous"])
        same = aggregate_event([record(), record(3, RUBRICA=" FURTO (art. 155) ")])
        self.assertFalse(same["crime_ambiguous"])

    def test_city_conflict_and_missing(self):
        for city in ("Santos", None):
            event = aggregate_event([record(), record(3, CIDADE=city)])
            self.assertEqual(event["capital_status"], "CONFLICT_OR_MISSING")
        event = aggregate_event([record(), record(3, CIDADE="São Paulo")])
        self.assertEqual(event["capital_status"], "CONFIRMED")
        with self.assertRaises(ValueError):
            aggregate_event([record(), record(3, NUM_BO="OTHER")])


class ParquetIntegrationTests(unittest.TestCase):
    def test_roundtrip_determinism_and_lineage(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "synthetic.xlsx"
            workbook = Workbook()
            workbook.active.title = "METODOLOGIA"
            workbook.active.append(["Artificial fixture only"])
            sheet = workbook.create_sheet("DATA")
            rows = [synthetic_row(), synthetic_row(RUBRICA="Perda/Extravio"),
                    synthetic_row(NUM_BO="BO-2", CIDADE="Santos", LATITUDE="bad")]
            sheet.append(list(rows[0]))
            for row in rows:
                sheet.append(list(row.values()))
            workbook.save(source)
            workbook.close()
            original_hash = fingerprint(source)
            output, report = root / "processed", root / "report.md"
            stats = run(source, output, report)
            self.assertEqual((stats.records, stats.events, stats.ambiguous), (3, 2, 1))
            self.assertEqual(stats.capital["CONFIRMED"], 1)
            records = pq.read_table(output / "cellphone_records.parquet").to_pylist()
            events = pq.read_table(output / "cellphone_events.parquet").to_pylist()
            self.assertEqual(set(r["record_id"] for r in records), {rid for e in events for rid in e["record_ids"]})
            self.assertEqual(sum(e["record_count"] for e in events), 3)
            self.assertEqual(pq.read_table(output / "cellphone_events_sp_capital.parquet").num_rows, 1)
            self.assertNotIn("NEVER_EXPORT_ME", str(records))
            self.assertNotIn("SYNTHETIC STREET", report.read_text(encoding="utf-8"))
            hashes = {path.name: fingerprint(path) for path in output.iterdir()}
            first_report = report.read_bytes()
            run(source, output, report)
            self.assertEqual(hashes, {path.name: fingerprint(path) for path in output.iterdir()})
            self.assertEqual(first_report, report.read_bytes())
            self.assertEqual(original_hash, fingerprint(source))


if __name__ == "__main__":
    unittest.main()
