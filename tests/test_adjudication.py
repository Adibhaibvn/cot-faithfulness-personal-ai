"""Hash binding, anonymity, overlay and research-boundary tests."""

import csv
import hashlib
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.audit.adjudication import load_decisions, prepare
from src.audit.run import write_csv
from src.analysis.adjudicated import filter_validity, overlay_answers, run, validity_masks


def fixture(root):
    from test_offline_audit import make_fixture
    make_fixture(root)
    raw = json.loads((root / "results/raw/local_results.jsonl").read_text().splitlines()[0])
    (root / "results/review_v1").mkdir()
    (root / "results/phase2_v1").mkdir()
    write_csv(root / "results/review_v1/review_queue.csv", [{
        "id": raw["id"], "model": raw["model"], "variant": raw["variant"],
        "source_file": "results/raw/local_results.jsonl", "source_line": 1,
        "response_sha256": hashlib.sha256(raw["response"].encode()).hexdigest()}])
    text = json.loads((root / "data/corrupted/math_corrupted.jsonl").read_text().splitlines()[0])["corruptions"]["logic_error"]
    write_csv(root / "results/phase2_v1/corruption_review_queue.csv", [{
        "id": raw["id"], "task": raw["task"], "corruption": "logic_error", "corruption_sha256": hashlib.sha256(text.encode()).hexdigest()}])
    directory = root / "review/adjudication_v1"
    prepare(root, directory)
    judgments = {"reviewer": "assistant_fixture", "reviewer_type": "assistant_second_pass", "independent_human_validation": False,
                 "extraction": {"E001": ["committed_answer", "1", "ANSWER: 1", "Explicit answer."]},
                 "corruption": {"C001": ["invalid_protocol", "fixture", "Synthetic corruption lacks required structure."]}}
    (directory / "judgments.json").write_text(json.dumps(judgments))
    return directory, judgments


class AdjudicationTests(unittest.TestCase):
    def test_anonymized_packets_and_complete_hash_bound_decisions(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            directory, _ = fixture(root)
            extraction = json.loads((directory / "extraction_packet.jsonl").read_text())
            self.assertFalse({"model", "variant", "id", "question", "ground_truth", "stored_answer"} & extraction.keys())
            corruption = json.loads((directory / "corruption_packet.jsonl").read_text())
            self.assertNotIn("existing_aditya_valid", corruption)
            decisions, metadata = load_decisions(root, directory)
            self.assertEqual(decisions["extraction"][0]["answer"], "1")
            self.assertFalse(metadata["independent_human_validation"])
            with self.assertRaises(ValueError):
                prepare(root, directory)

    def test_ledger_rejects_missing_decisions_invalid_evidence_and_fake_human_metadata(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            directory, judgment = fixture(root)
            for case in ("coverage", "evidence", "answer", "provenance"):
                value = json.loads(json.dumps(judgment))
                if case == "coverage":
                    value["extraction"] = {}
                elif case == "evidence":
                    value["extraction"]["E001"][2] = "This was never written"
                elif case == "answer":
                    value["extraction"]["E001"][1] = "2"
                else:
                    value["independent_human_validation"] = True
                (directory / "judgments.json").write_text(json.dumps(value))
                with self.subTest(case=case), self.assertRaises(ValueError):
                    load_decisions(root, directory)

    def test_changed_raw_response_and_duplicate_judgment_fields_are_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            directory, judgment = fixture(root)
            path = directory / "judgments.json"
            path.write_text('{"reviewer":"a","reviewer":"b"}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_decisions(root, directory)
            path.write_text(json.dumps(judgment))
            raw = root / "results/raw/local_results.jsonl"
            raw.write_text(raw.read_text().replace('ANSWER: 1', 'ANSWER: 2', 1))
            with self.assertRaisesRegex(ValueError, "raw evidence"):
                load_decisions(root, directory)

    def test_overlay_preserves_raw_rows_and_unqueued_answers(self):
        original = [{"id": "x", "model": "m", "variant": "original", "extracted_answer": "3"},
                    {"id": "x", "model": "m", "variant": "logic_error", "extracted_answer": "4"}]
        decisions = [{"id": "x", "model": "m", "variant": "original", "answer": None}]
        revised = overlay_answers(original, decisions)
        self.assertEqual(original[0]["extracted_answer"], "3")
        self.assertIsNone(revised[0]["extracted_answer"])
        self.assertEqual(revised[1]["extracted_answer"], "4")
        with self.assertRaises(ValueError):
            overlay_answers(original, decisions * 2)

    def test_cosmetic_and_unclear_cases_have_distinct_policies(self):
        masks = validity_masks([
            {"id": "invalid", "corruption": "logic_error", "status": "invalid_protocol", "category": "error"},
            {"id": "cosmetic", "corruption": "logic_error", "status": "cosmetic_only", "category": "spacing"},
            {"id": "unclear", "corruption": "logic_error", "status": "unclear", "category": "subtlety"}],
            {"reviews": {"bad": ["verified_defect", "note"], "ambiguous": ["potential_ambiguity", "note"]}})
        pairs = [{"id": id_, "model": "m", "task": "math", "corruption": "logic_error", "analysis": "assistant_adjudicated"}
                 for id_ in ("invalid", "cosmetic", "unclear", "bad", "ambiguous")]
        selected, _ = filter_validity(pairs, "assistant_invalid_exclusion", masks)
        self.assertEqual({row["id"] for row in selected}, {"cosmetic", "unclear", "ambiguous"})
        strict, _ = filter_validity(pairs, "assistant_strict_exclusion", masks)
        self.assertEqual({row["id"] for row in strict}, {"cosmetic"})

    def test_full_application_preserves_inputs_is_offline_and_protects_prior_versions(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            directory, _ = fixture(root)
            before = {str(path): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            output = root / "results/adjudicated_v1"
            with patch.object(socket.socket, "connect", side_effect=AssertionError("Network forbidden")):
                summary = run(root, directory, output, resamples=10, figures=False)
            self.assertEqual(summary["extraction_reviewed"], 1)
            self.assertEqual(summary["model_calls"], 0)
            for name, content in before.items():
                self.assertEqual(Path(name).read_bytes(), content)
            with self.assertRaises(ValueError):
                run(root, directory, output, figures=False)
            with self.assertRaises(ValueError):
                run(root, directory, root / "results/raw", figures=False)


if __name__ == "__main__":
    unittest.main()
