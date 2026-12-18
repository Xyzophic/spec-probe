import json
import unittest

import run_coverage as coverage
from discovery.model import SIZE


class CoverageTests(unittest.TestCase):
    def test_uniform_probability(self):
        self.assertEqual(coverage.hit_probability(0, 4), 0)
        self.assertEqual(coverage.hit_probability(SIZE, 4), 1)
        self.assertEqual(coverage.hit_probability(1, 7), 7 / SIZE)
        self.assertEqual(coverage.hit_probability(SIZE // 4, 1), 0.25)

    def test_frozen_cases(self):
        report = coverage.measure()
        self.assertEqual(report, json.loads(coverage.RESULT.read_bytes()))
        self.assertEqual((report["cases"], report["defective"]), (8, 6))
        for item in report["records"]:
            choices = item["inputs"]
            self.assertLessEqual(len(choices), 13)
            self.assertEqual(len(choices), len(set(map(tuple, choices))))
            self.assertEqual(item["first_hit"], choices[0] in item["hits"])
