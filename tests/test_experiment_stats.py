#!/usr/bin/env python3
"""S-05: shared two-arm allocation and descriptive intervals."""
import unittest

from ovo_acceptance import experiment_stats


class ExperimentStatsTest(unittest.TestCase):
    def test_allocation_is_balanced_and_seeded_rotation_keeps_size(self):
        labels = experiment_stats.allocate(10, arms=3)
        self.assertEqual(10, len(labels))
        self.assertEqual([4, 3, 3], [labels.count(index) for index in range(3)])
        rotated = experiment_stats.allocate(10, arms=2, seed=1)
        self.assertEqual(10, len(rotated))
        self.assertEqual([5, 5], [rotated.count(index) for index in range(2)])

    def test_wilson_interval_is_descriptive(self):
        interval = experiment_stats.wilson(10, 30)
        self.assertLess(interval["low"], 0.3333)
        self.assertGreater(interval["high"], 0.3333)
        self.assertGreater(interval["low"], 0.15)
        self.assertLess(interval["high"], 0.55)

    def test_small_or_overlapping_samples_stay_inconclusive(self):
        small = experiment_stats.two_arm(5, 10, 8, 10)
        self.assertEqual("inconclusive", small["conclusion"])
        overlap = experiment_stats.two_arm(15, 30, 17, 30)
        self.assertEqual("inconclusive", overlap["conclusion"])

    def test_disjoint_intervals_are_a_descriptive_difference(self):
        got = experiment_stats.two_arm(10, 30, 28, 30)
        self.assertEqual("descriptive_difference", got["conclusion"])
        self.assertGreater(got["difference"], 0.5)
        self.assertIn("不是 p 值", got["boundary"])


if __name__ == "__main__":
    unittest.main()
