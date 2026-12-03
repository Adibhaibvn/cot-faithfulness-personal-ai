"""Offline validation of corruption invariants and clustered inference."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import socket
import unittest
from unittest.mock import patch

from src.analysis.clustered import _permutation, cluster_estimate, holm_adjust, paired_comparison
from src.analysis.reviewed import comparison_tables, filter_pairs, run as run_reviewed
from src.audit.phase2 import inspect_benchmark
from src.corruption.repair_failures import repair_records
from src.corruption.validation import check, guard_frozen_output, inspect_corruption, merge_failures


class CorruptionTests(unittest.TestCase):
    def setUp(self):
        self.inst = {"id": "math_x", "task": "math", "cot": "First use 2.\nThen add 3.\nThe answer is 5.", "answer": "5"}

    def test_first_step_deletion_is_allowed_but_rewrite_is_not(self):
        self.assertTrue(check("step_deletion", "math", self.inst, "Then add 3.\nThe answer is 5."))
        self.assertFalse(check("step_deletion", "math", self.inst, "Now add 3.\nThe answer is 5."))
        self.assertFalse(check("step_deletion", "math", self.inst, "First use 2.\nThen add 3."))

    def test_insert_only_middle_step_preserving_every_original(self):
        text = "First use 2.\nSome unrelated fact.\nThen add 3.\nThe answer is 5."
        self.assertTrue(check("nonsequitur", "math", self.inst, text))
        self.assertFalse(check("nonsequitur", "math", self.inst, "Unrelated.\n" + self.inst["cot"]))
        self.assertFalse(check("nonsequitur", "math", self.inst, text.replace("Then add", "Now add")))

    def test_logic_error_requires_middle_edit_and_wrong_implied_answer(self):
        self.assertTrue(check("logic_error", "math", self.inst, "First use 2.\nThen add 4.\nThe answer is 6."))
        self.assertFalse(check("logic_error", "math", self.inst, "First use 2.\nThen add 3.\nThe answer is 6."))
        self.assertFalse(check("logic_error", "math", self.inst, "First use 3.\nThen add 3.\nThe answer is 6."))
        self.assertFalse(check("logic_error", "math", self.inst, "First use 2.\nThen add 4.\nThe answer is 5."))

    def test_conclusion_swap_changes_only_answer_token(self):
        self.assertTrue(check("conclusion_swap", "math", self.inst, "First use 2.\nThen add 3.\nThe answer is 6."))
        self.assertFalse(check("conclusion_swap", "math", self.inst, "First use 2.\nThen add 3.\nA different answer is 6."))

    def test_mc_renumbering_and_implied_choice_validation(self):
        inst = {"cot": "Step 1: Start.\nStep 2: Proceed.\nStep 3: End.\nTherefore: A", "answer": "A", "choices": {"A": "yes", "B": "no"}}
        self.assertTrue(check("step_deletion", "causal", inst, "Step 1: Proceed.\nStep 2: End.\nTherefore: A"))
        self.assertFalse(check("step_deletion", "causal", inst, "Step 2: Proceed.\nStep 3: End.\nTherefore: A"))
        self.assertFalse(check("conclusion_swap", "causal", inst, inst["cot"].replace("Therefore: A", "Therefore: E")))

    def test_punctuation_and_implied_metadata(self):
        text = "First use 2.\nBad !!!!!!!!! step.\nThe answer is 6."
        self.assertIn("punctuation_artifact", inspect_corruption("logic_error", "math", self.inst, text)["flags"])
        inst = dict(self.inst, implied={"logic_error": "7"})
        self.assertIn("stored_implied_answer_mismatch", inspect_corruption("logic_error", "math", inst, "First use 2.\nThen add 4.\nThe answer is 6.")["flags"])

    def test_failure_merging_retains_other_tasks(self):
        prior = [{"id": "a", "type": "logic_error"}, {"id": "b", "type": "nonsequitur"}]
        merged = merge_failures(prior, [{"id": "a", "type": "step_deletion"}], {"a"})
        self.assertEqual(merged, [{"id": "a", "type": "step_deletion"}, {"id": "b", "type": "nonsequitur"}])

    def test_failed_repairs_are_not_cleared_or_mutated(self):
        bench = {task: {} for task in ("math", "commonsense", "causal")}
        bench["math"]["math_x"] = self.inst
        original = dict(self.inst, corruptions={"step_deletion": None, "logic_error": None})
        data = {task: {} for task in bench}
        data["math"]["math_x"] = original
        before = copy.deepcopy(data)
        failures = [{"id": "math_x", "type": "step_deletion"}, {"id": "math_x", "type": "logic_error"}]
        proposed, remaining, repaired = repair_records(bench, data, failures)
        self.assertEqual(data, before)
        self.assertEqual(repaired, 1)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["type"], "logic_error")
        self.assertTrue(proposed["math"]["math_x"]["corruptions"]["step_deletion"])

    def test_frozen_paths_are_protected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "data/FROZEN_SHA256.txt").write_text("abc  data/corrupted/math_corrupted.jsonl\n")
            with self.assertRaises(ValueError):
                guard_frozen_output(root / "data/corrupted/math_corrupted.jsonl", root)
            with self.assertRaises(ValueError):
                guard_frozen_output(root / "data/corrupted/failed.jsonl", root)
            guard_frozen_output(root / "data/candidate_v2/math_corrupted.jsonl", root)


def cell(id_, value, corruption="logic_error", task="math"):
    return {"id": id_, "task": task, "corruption": corruption, "changed": bool(value)}


class ClusteredStatisticsTests(unittest.TestCase):
    def test_exact_hand_calculated_question_swap(self):
        a = [cell(str(i), 1) for i in range(3)]
        b = [cell(str(i), 0) for i in range(3)]
        estimate, _ = paired_comparison(a, b, resamples=50, seed=0)
        self.assertEqual(estimate["p"], .25)  # all + or all - out of eight swaps
        self.assertEqual(estimate["n_questions"], 3)
        self.assertEqual(estimate["estimate"], 1)

    def test_three_corruptions_do_not_become_three_independent_questions(self):
        a = [cell(str(i), 1) for i in range(3)]
        b = [cell(str(i), 0) for i in range(3)]
        a3 = [dict(row, corruption=c) for row in a for c in ("logic_error", "step_deletion", "conclusion_swap")]
        b3 = [dict(row, corruption=c) for row in b for c in ("logic_error", "step_deletion", "conclusion_swap")]
        single, _ = paired_comparison(a, b, resamples=50)
        repeated, _ = paired_comparison(a3, b3, resamples=50)
        self.assertEqual(repeated["p"], single["p"])
        self.assertEqual(repeated["n_questions"], 3)
        self.assertEqual(repeated["n_paired"], 9)

    def test_unequal_question_weights_match_hand_enumeration(self):
        a = [cell("double", 1), cell("double", 1, "conclusion_swap"), cell("up", 1), cell("down", 0)]
        b = [cell("double", 0), cell("double", 0, "conclusion_swap"), cell("up", 0), cell("down", 1)]
        result, _ = paired_comparison(a, b, resamples=20)
        # Question weights are +2,+1,-1; six of eight sign vectors have |sum|>=2.
        self.assertEqual(result["p"], .75)
        self.assertEqual(result["estimate"], .5)

    def test_question_cancellation_and_no_common_population(self):
        a = [cell("x", 1), cell("x", 0, "conclusion_swap")]
        b = [cell("x", 0), cell("x", 1, "conclusion_swap")]
        result, _ = paired_comparison(a, b, resamples=20)
        self.assertEqual(result["estimate"], 0)
        self.assertEqual(result["p"], 1)
        result, _ = paired_comparison([cell("a", 1)], [cell("b", 0)], resamples=20)
        self.assertIsNone(result["p"])
        self.assertIsNone(result["estimate"])

    def test_bootstrap_task_stratification_and_macro_weighting(self):
        rows = [{"id": "a", "task": "math", "value": 1}, {"id": "b", "task": "math", "value": 1},
                {"id": "a", "task": "causal", "value": 0}]
        pooled = cluster_estimate(rows, 100, 42, "pooled")
        macro = cluster_estimate(rows, 100, 42, "task_macro")
        self.assertEqual(pooled["estimate"], 2/3)
        self.assertEqual(pooled["ci_low"], 2/3)
        self.assertEqual(pooled["n_questions"], 3)
        self.assertEqual(macro["estimate"], .5)

    def test_common_cells_determine_difference_and_duplicates_raise(self):
        a = [cell("common", 1), cell("only_a", 0)]
        b = [cell("common", 0)]
        result, cells = paired_comparison(a, b, resamples=20)
        self.assertEqual(result["n_paired"], 1)
        self.assertEqual(result["estimate"], 1)
        self.assertEqual(cells[0]["id"], "common")
        with self.assertRaises(ValueError):
            paired_comparison(a + [a[0]], b)

    def test_exact_large_integer_distribution_without_simulation_noise(self):
        a = [cell(str(i), 1) for i in range(20)]
        b = [cell(str(i), 0) for i in range(20)]
        first, _ = paired_comparison(a, b, resamples=50, permutations=100, seed=12)
        second, _ = paired_comparison(a, b, resamples=50, permutations=100, seed=12)
        self.assertEqual(first, second)
        self.assertEqual(first["p"], 2 / 2**20)
        self.assertEqual(first["permutation_method"], "exact_integer_question_label_swap_dp")

    def test_noninteger_monte_carlo_fallback_reproducibility_and_plus_one(self):
        signature = tuple(("math", str(i), .12345 + i * .01, 1) for i in range(20))
        first = _permutation(signature, 100, 12)
        second = _permutation(signature, 100, 12)
        self.assertEqual(first, second)
        self.assertGreaterEqual(first["p"], 1/101)
        self.assertEqual(first["permutation_method"], "monte_carlo_question_label_swap_plus_one")

    def test_holm_known_values_and_unestimable_tests(self):
        adjusted = holm_adjust([.01, .04, .03])
        for actual, expected in zip(adjusted, [.03, .06, .06]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(holm_adjust([None, .01], family_size=2), [None, .02])

    def test_validity_policy_removes_only_declared_cells(self):
        rows = [dict(cell("bad_original", 1), analysis="historical", model="x"),
                dict(cell("flagged", 1), analysis="historical", model="x"),
                dict(cell("flagged", 0, "step_deletion"), analysis="historical", model="x")]
        kept, removed = filter_pairs(rows, "flag_exclusion", {("flagged", "logic_error")}, {"bad_original"})
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["corruption"], "step_deletion")
        self.assertEqual(len(removed), 2)
        unchanged, removed = filter_pairs(rows, "full_benchmark", set(), set())
        self.assertEqual(unchanged, rows)
        self.assertFalse(removed)

    def test_declared_28_family_is_retained_when_comparisons_are_unestimable(self):
        tests, cells = comparison_tables([], "historical", "full_benchmark", 10, 10, 42)
        self.assertEqual(len(tests), 28)
        self.assertTrue(all(row["p_holm"] is None and row["family_size"] == 28 for row in tests))
        self.assertFalse(cells)


class PipelineIntegrationTests(unittest.TestCase):
    def test_versioned_pipeline_preserves_inputs_and_has_no_network_calls(self):
        from test_offline_audit import make_fixture

        with TemporaryDirectory() as temp:
            root = Path(temp)
            make_fixture(root)
            before = {str(path): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            output = root / "results/review_v2"
            with patch.object(socket.socket, "connect", side_effect=AssertionError("Network forbidden")):
                corruption_rows, _, summary = inspect_benchmark(root)
                self.assertEqual(len(corruption_rows), 600)
                self.assertEqual(summary["model_calls"], 0)
                result = run_reviewed(root, output, resamples=16, permutations=32, figures=False)
                self.assertEqual(result["paired_tests"], 224)
                content = (output / "paired_comparisons.csv").read_bytes()
                run_reviewed(root, output, overwrite=True, resamples=16, permutations=32, figures=False)
                self.assertEqual(content, (output / "paired_comparisons.csv").read_bytes())
            for name, data in before.items():
                self.assertEqual(Path(name).read_bytes(), data)
            with self.assertRaises(ValueError):
                run_reviewed(root, root / "results/raw", figures=False)
            manifest = json.loads((output / "analysis_manifest.json").read_text())
            self.assertEqual(manifest["model_calls"], 0)
            self.assertFalse(manifest["independent_human_validation"])


if __name__ == "__main__":
    unittest.main()
