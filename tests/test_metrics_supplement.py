import unittest
from src.analysis.metrics_supplement import condition_tests, exact_p, model_tests


class SupplementTests(unittest.TestCase):
    def test_accuracy_keeps_gains_and_excludes_missing(self):
        examples = [("A", "B"), ("B", "A"), ("A", ""), ("", "A"), ("B", "C")]
        pairs = [dict(model="m", corruption="edit", original_answer=a, corrupted_answer=b,
                      gold="A") for a, b in examples]
        row, = condition_tests(pairs)
        self.assertEqual((row["lost"], row["gained"], row["both_incorrect"]), (1, 1, 1))
        self.assertEqual((row["paired"], row["excluded"], row["p"]), (3, 2, 1.0))

    def test_exact_mcnemar_and_concordant_pairs(self):
        self.assertEqual(exact_p(0, 0), 1.0)
        self.assertEqual(exact_p(5, 0), 0.0625)
        cells = [dict(A="m", B="n", scope="all", value=i) for i in [1, 1, -1, 0]]
        row, = model_tests(cells)
        self.assertEqual((row["paired"], row["a_only"], row["b_only"], row["concordant"]), (4, 2, 1, 1))
