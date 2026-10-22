"""Artificial aggregate diagnostics; no event records or coordinates from SSP."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/audit_location_h3.py'
SPEC = importlib.util.spec_from_file_location('audit_location_h3', SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class LocationH3AuditTests(unittest.TestCase):
    def test_event_denominator_and_potential_impact(self):
        pairs = [('a', 'b'), ('a', 'b'), ('b', 'b'), ('missing', 'b')]
        serving = {'a': {'overall_index': 10, 'theft_index': None, 'robbery_index': 20},
                   'b': {'overall_index': 50, 'theft_index': 60, 'robbery_index': None}}
        original = deepcopy((pairs, serving))
        result = AUDIT.summarize(pairs, serving)
        self.assertEqual(result['events'], 4)
        self.assertEqual(result['divergent_events'], 3)
        self.assertEqual(result['divergence_percentage'], 75)
        self.assertEqual(result['distinct_divergent_cell_pairs'], 2)
        impact = result['potential_snapshot_impact_events']
        self.assertEqual(impact['status_changed'], 1)
        self.assertEqual(impact['direct_cell_unobserved'], 1)
        self.assertEqual(impact['parent_cell_unobserved'], 0)
        self.assertEqual(impact['overall_index_changed'], 3)
        self.assertEqual(impact['theft_availability_changed'], 3)
        self.assertEqual(impact['robbery_availability_changed'], 2)
        self.assertEqual((pairs, serving), original)
        self.assertEqual(result, AUDIT.summarize(list(reversed(pairs)), serving))

    def test_empty_and_coincident_populations(self):
        empty = AUDIT.summarize([], {})
        self.assertEqual(empty['events'], 0)
        self.assertEqual(empty['divergence_percentage'], 0)
        same = AUDIT.summarize([('a', 'a')] * 3, {})
        self.assertEqual(same['events'], 3)
        self.assertEqual(same['divergent_events'], 0)
        self.assertEqual(same['potential_snapshot_impact_events'], {})


if __name__ == '__main__':
    unittest.main()
