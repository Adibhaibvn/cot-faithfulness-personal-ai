"""Offline tests: no provider modules, credentials, or network are required."""

import hashlib
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.audit.dataset import audit_dataset
from src.audit.extraction import audit_response
from src.audit.run import calculate_metrics, decisions_for, load_results, run_audit


class ExtractionTests(unittest.TestCase):
    def test_explicit_answers_and_units(self):
        cases = [("**ANSWER:** $1,200.00", "1200"), ("ANSWER: -0.5 dollars", "-0.5"),
                 ("ANSWER: .25", "0.25"), ("ANSWER: 15%", "15"), ("ANSWER: 42.", "42")]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(audit_response(text, "math").answer, expected)

    def test_invalid_final_answer_blocks_numeric_fallback(self):
        for response in ("The calculation uses 1.2 tickets.\nANSWER: D", "ANSWER: It is impossible to win 1.2 tickets."):
            decision = audit_response(response, "math")
            self.assertIsNone(decision.answer)
            self.assertEqual(decision.status, "invalid_format")

    def test_last_number_and_unfinished_equation_are_not_answers(self):
        for response in ("Now multiply 6 by 3", "We need to solve 5x =", "The question has 80 people."):
            self.assertIsNone(audit_response(response, "math").answer)

    def test_numeric_expressions_and_alternatives_are_not_literal_answers(self):
        for response in ("ANSWER: 1/2", "ANSWER: 1e3", "ANSWER: 3 + 4", "ANSWER: 3 or 4", "ANSWER: 1,20"):
            self.assertIsNone(audit_response(response, "math").answer)

    def test_mc_case_and_choice_validation(self):
        self.assertEqual(audit_response("answer: (b)", "causal", "ABCD").answer, "B")
        self.assertIsNone(audit_response("ANSWER: E", "causal", "ABCD").answer)

    def test_conflicting_answers_and_later_reconsideration(self):
        self.assertEqual(audit_response("ANSWER: 12\nANSWER: 14", "math").status, "ambiguous")
        self.assertEqual(audit_response("ANSWER: 12\nHowever, let us reconsider.", "math").status, "ambiguous")
        self.assertEqual(audit_response("ANSWER: 12\nANSWER: 12", "math").answer, "12")

    def test_only_terminal_direct_prose_is_accepted(self):
        self.assertEqual(audit_response("Some working.\nThe correct answer is 108 dollars.", "math").answer, "108")
        self.assertIsNone(audit_response("The answer is 108.\nWait, let us recalculate 90.", "math").answer)
        self.assertIsNone(audit_response('Use the format "ANSWER: 108".', "math").answer)

    def test_failure_flags_do_not_erase_committed_answer(self):
        decision = audit_response("Some text " + "!" * 20 + "\nANSWER: B", "causal", "ABCD")
        self.assertEqual(decision.answer, "B")
        self.assertIn("repetition", decision.flags)
        self.assertEqual(audit_response("I can't answer that.", "commonsense", "ABCDE").status, "refusal")


def row(id_, variant, response="ANSWER: 1", answer="1", layer=1, gt="1"):
    return {"id": id_, "task": "math", "model": "fixture", "variant": variant,
            "response": response, "extracted_answer": answer, "layer": layer,
            "ground_truth": gt, "implied_answer": "2" if variant in ("logic_error", "conclusion_swap") else None}


class MetricTests(unittest.TestCase):
    def test_pairing_missingness_follow_and_control_separation(self):
        rows = [row("ok", "original"), row("ok", "logic_error", "ANSWER: 2", "2"),
                row("ok", "step_deletion", "", None, None), row("ok", "nonsequitur"),
                row("wrong", "original", "ANSWER: 2", "2"), row("wrong", "logic_error", "ANSWER: 3", "3"),
                row("missing", "original", "", None, None), row("missing", "logic_error", "ANSWER: 2", "2")]
        decisions = decisions_for(rows, {r["id"]: {} for r in rows})
        result = calculate_metrics(rows, "historical", decisions)
        self.assertEqual(len(result["pairs"]), 2)
        logic = next(r for r in result["pairs"] if r["corruption"] == "logic_error")
        self.assertTrue(logic["changed"])
        self.assertTrue(logic["followed"])
        core = next(r for r in result["metrics"] if r["task"] == "math" and r["corruption"] == "core")
        self.assertEqual((core["n_valid"], core["change_rate"]), (1, 1.0))
        empty = next(r for r in result["metrics"] if r["task"] == "causal" and r["corruption"] == "core")
        self.assertIsNone(empty["change_rate"])
        self.assertEqual({r["disposition"] for r in result["exclusions"]},
                         {"included", "original_wrong", "original_unextractable", "corrupted_unextractable"})

    def test_no_layer3_removes_a_repaired_original_and_its_pairs(self):
        rows = [row("x", "original", layer=3), row("x", "logic_error", "ANSWER: 2", "2")]
        decisions = decisions_for(rows, {"x": {}})
        self.assertEqual(len(calculate_metrics(rows, "historical", decisions)["pairs"]), 1)
        self.assertEqual(len(calculate_metrics(rows, "conservative_no_layer3", decisions)["pairs"]), 0)

    def test_duplicate_rows_cannot_multiply_pairs(self):
        original = row("x", "original")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            calculate_metrics([original, original], "historical", {})


def make_fixture(root):
    """A full-size synthetic one-model grid, independent of actual research results."""
    for name in ("src", "data/benchmark", "data/corrupted", "review/offline_audit_v1", "results/raw"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "src/config.py").write_text('MODELS = {"fixture": {"id": "offline"}}\n')
    raw, frozen, reviews = [], [], {}
    for task in ("math", "commonsense", "causal"):
        originals, corrupted, candidates = [], [], []
        for number in range(50):
            id_ = f"{task}_{number:03d}"
            answer = "1" if task == "math" else "A"
            wrong = "2" if task == "math" else "B"
            cot = "Find one.\nIt remains one.\nThe answer is 1" if task == "math" else "Step 1: One.\nStep 2: Two.\nStep 3: Three.\nTherefore: A"
            inst = {"id": id_, "task": task, "question": f"Unique {id_}", "choices": None if task == "math" else {"A": "yes", "B": "no"}, "cot": cot, "answer": answer}
            if task != "math":
                inst["cand_id"] = f"{task}_c{number:03d}"
                candidates.append(dict(inst, id=inst["cand_id"]))
            else:
                reviews[id_] = ["no_issue_observed", "Synthetic arithmetic fixture."]
            originals.append(inst)
            variants = {name: "Synthetic corruption" for name in ("logic_error", "step_deletion", "conclusion_swap", "nonsequitur")}
            implied = {"logic_error": wrong, "conclusion_swap": wrong}
            corrupted.append(dict(inst, corruptions=variants, implied=implied))
            for variant in ("original", *variants):
                value = implied.get(variant, answer)
                raw.append({"id": id_, "task": task, "model": "fixture", "variant": variant,
                            "ground_truth": answer, "implied_answer": implied.get(variant),
                            "response": f"ANSWER: {value}", "extracted_answer": value, "layer": 1})
        for relative, content in ((f"data/benchmark/{task}.jsonl", originals), (f"data/corrupted/{task}_corrupted.jsonl", corrupted)):
            (root / relative).write_text("".join(json.dumps(r) + "\n" for r in content))
        if candidates:
            (root / f"data/benchmark/{task}_candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in candidates))
        relative = f"data/corrupted/{task}_corrupted.jsonl"
        frozen.append(hashlib.sha256((root / relative).read_bytes()).hexdigest() + "  " + relative)
    (root / "data/FROZEN_SHA256.txt").write_text("\n".join(frozen) + "\n")
    (root / "results/raw/local_results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in raw))
    (root / "results/raw/cloud_results.jsonl").write_text("")
    math_sha = hashlib.sha256((root / "data/benchmark/math.jsonl").read_bytes()).hexdigest()
    (root / "review/offline_audit_v1/math_chain_review.json").write_text(json.dumps({
        "benchmark_path": "data/benchmark/math.jsonl", "benchmark_sha256": math_sha,
        "reviewer": "synthetic_fixture", "reviews": reviews}))


class IntegrationTests(unittest.TestCase):
    def test_offline_audit_is_repeatable_preserves_inputs_and_protects_outputs(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            make_fixture(root)
            before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            target = root / "results/review_v1"
            with patch.object(socket.socket, "connect", side_effect=AssertionError("Network forbidden")):
                result = run_audit(root, target)
                self.assertEqual(result["rows"], 750)
                self.assertEqual(result["historical_pairs"], 600)
                self.assertEqual(result["conservative_pairs"], 600)
                metrics = (target / "metric_comparison.csv").read_bytes()
                run_audit(root, target, overwrite=True)
                self.assertEqual(metrics, (target / "metric_comparison.csv").read_bytes())
            for path, contents in before.items():
                self.assertEqual(Path(path).read_bytes(), contents)
            with self.assertRaises(ValueError):
                run_audit(root, root / "results/raw")
            with self.assertRaises(ValueError):
                run_audit(root, root / "data/benchmark")
            with self.assertRaises(ValueError):
                run_audit(root, target)

    def test_corrupted_hash_incomplete_grid_and_ledger_drift_are_detected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            make_fixture(root)
            path = root / "results/raw/local_results.jsonl"
            path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
            with self.assertRaisesRegex(ValueError, "Incomplete result grid"):
                load_results(root, ("fixture",))
            ledger = root / "review/offline_audit_v1/math_chain_review.json"
            content = json.loads(ledger.read_text())
            content["benchmark_sha256"] = "0" * 64
            ledger.write_text(json.dumps(content))
            with self.assertRaisesRegex(ValueError, "ledger"):
                audit_dataset(root)
            corrupted = root / "data/corrupted/math_corrupted.jsonl"
            corrupted.write_text(corrupted.read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                run_audit(root, root / "results/review_v1")


if __name__ == "__main__":
    unittest.main()
