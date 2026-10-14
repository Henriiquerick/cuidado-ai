"""Synthetic-only unit tests for discovery rules."""

from collections import Counter
from datetime import datetime, time
import importlib.util
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO

from openpyxl import Workbook

SPEC = importlib.util.spec_from_file_location(
    "discovery", Path(__file__).resolve().parents[1] / "src/discovery/analyze_cellphones.py")
discovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(discovery)


class DiscoveryTests(unittest.TestCase):
    def test_missing_and_normalization(self):
        for value in (None, " ", "NULL", " null ", float("nan")):
            self.assertTrue(discovery.is_missing(value))
        self.assertFalse(discovery.is_missing(0))
        self.assertEqual(discovery.canonical("  SÃO   Paulo "), "sao paulo")

    def test_dates(self):
        self.assertEqual(discovery.parse_date("29/02/2024").year, 2024)
        self.assertIsNone(discovery.parse_date("29/02/2025"))
        self.assertIsNone(discovery.parse_date(46000))
        self.assertEqual(discovery.parse_date("2026-01-01T12:00:00").hour, 12)
        self.assertEqual(discovery.parse_date(datetime(2026, 1, 1)).year, 2026)

    def test_years(self):
        self.assertEqual(discovery.parse_year("2026"), 2026)
        for value in ("NULL", "oops", 2026.5, float("inf"), True):
            self.assertIsNone(discovery.parse_year(value))

    def test_hours(self):
        for value, expected in (("23:59:59", 23), (time(8, 30), 8), (0.5, 12), (0, 0)):
            self.assertEqual(discovery.parse_hour(value), expected)
        for value in ("24:00", "12:60", "12:00:60", 1, -0.5, float("inf")):
            self.assertIsNone(discovery.parse_hour(value))

    def test_coordinates(self):
        self.assertEqual(discovery.coordinate("-23,55", True), (True, True))
        self.assertEqual(discovery.coordinate(91, True), (False, False))
        self.assertEqual(discovery.coordinate(0, False), (True, False))
        self.assertEqual(discovery.coordinate("oops", False), (False, False))
        self.assertEqual(discovery.coordinate(None, True), (None, None))

    def test_duplicates_and_incomplete_keys(self):
        result = discovery.key_summary(Counter({("A", "2026", "1"): 3, ("B", "2026", "1"): 1}), 1)
        self.assertEqual(result["unique"], 2)
        self.assertEqual(result["duplicates"], 2)
        self.assertEqual(result["duplicate_group_rows"], 3)
        self.assertEqual(result["duplicate_percentage"], 40)

    def test_profile_denominators_and_privacy(self):
        columns = list(discovery.REQUIRED) + ["BAIRRO", "DESCR_TIPOLOCAL", "HORA_OCORRENCIA", "PERSON_NAME"]
        p = discovery.Profile(columns)
        row = {"NOME_DELEGACIA": "Synthetic", "ANO_BO": 2026, "NUM_BO": 1,
               "DATA_OCORRENCIA_BO": "01/01/2026", "CIDADE": "S.PAULO",
               "LATITUDE": -23, "LONGITUDE": -46, "RUBRICA": "Synthetic category",
               "BAIRRO": "Synthetic neighborhood", "DESCR_TIPOLOCAL": "Interior de Veículo",
               "HORA_OCORRENCIA": "24:00", "PERSON_NAME": "NEVER_PUBLISH_THIS"}
        p.add([row.get(c) for c in columns])
        p.add([row.get(c) for c in columns])
        row["NUM_BO"] = None
        row["LONGITUDE"] = 0
        p.add([row.get(c) for c in columns])
        p.add([None] * len(columns))
        report, summary, warnings = discovery.sheet_report("Synthetic", p)
        self.assertEqual(p.rows, 3)
        self.assertEqual(p.blank_rows, 1)
        self.assertEqual(summary["unique"], 1)
        self.assertEqual(summary["duplicates"], 1)
        self.assertEqual(p.geography["anomalous_pairs"], 1)
        self.assertEqual(p.geography["capital"], 3)
        self.assertEqual(p.vehicle_rows["veiculo"], 3)
        self.assertEqual(p.invalid["HORA_OCORRENCIA"], 3)
        self.assertNotIn("NEVER_PUBLISH_THIS", report)
        self.assertTrue(warnings)

    def test_empty_and_deterministic_distribution(self):
        self.assertEqual(discovery.percent(0, 0), 0)
        self.assertEqual(discovery.distribution(Counter({"b": 1, "a": 1}), 2),
                         discovery.distribution(Counter({"a": 1, "b": 1}), 2))

    def test_workbook_auxiliary_sheet_and_source_preservation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.xlsx"
            workbook = Workbook()
            workbook.active.title = "METODOLOGIA"
            workbook.active.append(["Synthetic documentation"])
            sheet = workbook.create_sheet("DATA")
            sheet.append(list(discovery.REQUIRED))
            sheet.append(["Synthetic", 2026, 1, "01/01/2026", "São Paulo", -23, -46, "Synthetic"])
            workbook.save(path)
            workbook.close()
            before = discovery.fingerprint(path)
            profiles, metadata = discovery.analyze(path)
            self.assertEqual(len(profiles), 1)
            self.assertEqual(profiles[0][1].rows, 1)
            self.assertIn("auxiliar", metadata[0][3])
            self.assertEqual(before, discovery.fingerprint(path))
            first, second = Path(directory) / "first.md", Path(directory) / "second.md"
            with redirect_stdout(StringIO()):
                discovery.main([str(path), "--output", str(first)])
                discovery.main([str(path), "--output", str(second)])
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertNotIn(str(Path(directory)), first.read_text(encoding="utf-8"))

    def test_partial_schema_fails_clearly(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.xlsx"
            workbook = Workbook()
            workbook.active.append(["ANO_BO"])
            workbook.save(path)
            workbook.close()
            with self.assertRaisesRegex(ValueError, "colunas principais ausentes"):
                discovery.analyze(path)


if __name__ == "__main__":
    unittest.main()
