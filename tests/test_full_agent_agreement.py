import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from statsmodels.stats.inter_rater import cohens_kappa, fleiss_kappa
import numpy as np

from review.agent_agreement_full_v1.score import read_ledger, summarize


class FullAgentAgreementTests(unittest.TestCase):
    def test_matches_reference_with_different_rater_margins(self):
        rows = ["VVV", "III", "VIV", "IVV", "VVI", "VVI", "VVV"]
        result = summarize(rows)
        votes = [[row.count("V"), row.count("I")] for row in rows]
        self.assertAlmostEqual(result["fleiss_kappa"], fleiss_kappa(votes))
        for pair, (i, j) in zip(["ab", "ac", "bc"], [(0, 1), (0, 2), (1, 2)]):
            table = np.array([[sum(row[i] == x and row[j] == y for row in rows)
                               for y in "VI"] for x in "VI"])
            self.assertAlmostEqual(result["pairs"][pair]["cohen_kappa"], cohens_kappa(table, return_results=False))
        self.assertEqual(result["unanimous"], 3)

    def test_zero_and_undefined_are_distinct(self):
        result = summarize(["VVV", "VVI"])
        self.assertIsNone(result["pairs"]["ab"]["cohen_kappa"])
        self.assertEqual(result["pairs"]["ac"]["cohen_kappa"], 0)
        constant = summarize(["VVV"] * 3)
        self.assertEqual(constant["observed_pair_agreement"], 1)
        self.assertIsNone(constant["fleiss_kappa"])

    def test_incomplete_duplicate_and_unreasoned_ratings_fail(self):
        line = "q|V one|I two|V three|V four\n"
        with TemporaryDirectory() as folder:
            ledger = Path(folder) / "ratings.txt"
            for text in ("", line * 2, line.replace("I two", "I"), line.replace("V one", "M one")):
                with self.subTest(text=text):
                    ledger.write_text(text)
                    with self.assertRaises(ValueError):
                        read_ledger(ledger, {"q": "math"})
