"""Small checks that the statistics behave as expected. Run: python -m unittest test_stats.py"""
import unittest

from run_eval import combine, parse_verdict
from stats import cohen_kappa, sign_test_p, wilson_interval


class TestStats(unittest.TestCase):
    def test_wilson_contains_point_estimate(self):
        lo, hi = wilson_interval(7, 10)
        self.assertLess(lo, 0.7)
        self.assertGreater(hi, 0.7)

    def test_wilson_stays_in_bounds(self):
        self.assertEqual(wilson_interval(0, 5)[0], 0.0)
        self.assertEqual(wilson_interval(5, 5)[1], 1.0)

    def test_sign_test_even_split_is_not_significant(self):
        self.assertEqual(sign_test_p(5, 5), 1.0)

    def test_sign_test_known_value(self):
        # 9 wins, 1 loss: two-sided exact p = 22/1024
        self.assertAlmostEqual(sign_test_p(9, 1), 22 / 1024)

    def test_kappa_perfect_and_chance(self):
        self.assertEqual(cohen_kappa([("a", "a"), ("b", "b")]), 1.0)
        self.assertAlmostEqual(cohen_kappa([("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")]), 0.0)


class TestJudgeLogic(unittest.TestCase):
    def test_position_swap_consistent(self):
        self.assertEqual(combine("B", "A"), "candidate")
        self.assertEqual(combine("A", "B"), "baseline")

    def test_position_flip_becomes_tie(self):
        self.assertEqual(combine("A", "A"), "tie")
        self.assertEqual(combine("B", "B"), "tie")

    def test_parse_verdict(self):
        self.assertEqual(parse_verdict('{"reasoning": "x", "winner": "B"}'), "B")
        self.assertEqual(parse_verdict("not json"), "tie")


if __name__ == "__main__":
    unittest.main()
