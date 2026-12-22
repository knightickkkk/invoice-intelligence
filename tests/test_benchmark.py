import unittest

from benchmarks.run_benchmark import equivalent


class BenchmarkComparisonTests(unittest.TestCase):
    def test_text_is_case_and_whitespace_insensitive(self):
        self.assertTrue(equivalent("  Meridian   Office Supplies ", "meridian office supplies"))

    def test_numeric_values_allow_currency_and_grouping(self):
        self.assertTrue(equivalent("INR 51,360.00", "51360.00"))

    def test_distinct_values_do_not_match(self):
        self.assertFalse(equivalent("INV-101", "INV-100"))


if __name__ == "__main__":
    unittest.main()
