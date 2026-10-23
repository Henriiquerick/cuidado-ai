"""Synthetic published-index populations only; no actual SSP rows."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from discovery.analyze_presentation import analyze_scope, band_counts, percentile


class PresentationDiscoveryTests(unittest.TestCase):
    def test_linear_percentiles_and_input_not_mutated(self):
        values = [100, 0, 50]
        self.assertEqual(percentile(values, 25), 25)
        self.assertEqual(percentile(values, 100), 100)
        self.assertEqual(values, [100, 0, 50])

    def test_boundary_bins_include_zero_and_one_hundred(self):
        self.assertEqual(band_counts([0, 19.999, 20, 40, 60, 80, 100], [20, 40, 60, 80]), [2, 1, 1, 1, 2])
        for value in (None, True, float('nan'), float('inf'), -1, 101):
            with self.assertRaises(ValueError):
                band_counts([value], [20, 40, 60, 80])

    def test_null_exclusion_and_tied_quantiles_not_jittered(self):
        rows = [{'overall_index': v} for v in [None, 20, 20, 20, 20]]
        stats = analyze_scope(rows, 'overall')
        self.assertEqual((stats['available'], stats['null']), (4, 1))
        self.assertEqual(stats['largest_tie_count'], 4)
        self.assertIn('unavailable', stats['candidates']['published_quintiles'])
        self.assertEqual(stats['candidates']['equal_width']['counts'], [0, 4, 0, 0, 0])
        self.assertEqual(rows[0]['overall_index'], None)

    def test_all_null_is_not_zero_population(self):
        result = analyze_scope([{'theft_index': None}], 'theft')
        self.assertEqual(result['available'], 0)
        self.assertEqual(result['percentiles'], {})
        self.assertEqual(result['candidates'], {})


if __name__ == '__main__':
    unittest.main()
