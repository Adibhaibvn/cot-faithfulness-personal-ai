import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from src.evaluation.phase3 import (MODELS, append, build_cells, cell_key, coverage,
                                    execute_cells, verify_files)


def fixture():
    row = {'id': 'q', 'task': 'math', 'question': 'One plus one?', 'cot': 'One plus one is2.',
           'answer': '2', 'corruptions': {v: 'Wrong3.' for v in ('logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')}}
    cells = build_cells([row])
    spec = {'run_id': 'test', 'benchmark_id': 'test-benchmark', 'identity_sha256': 'identity',
            'models': MODELS, 'blockers': [], 'ready_for_inference': True, 'max_attempts_per_cell': 2,
            'transient_http_statuses': [429, 503]}
    return spec, cells


class TransientError(Exception):
    status_code = 503


class Phase3RunnerTests(unittest.TestCase):
    def test_benchmark_failure_prevents_any_inference(self):
        spec, cells = fixture()
        spec['blockers'] = ['missing_task_coverage']
        call = Mock()
        with TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            execute_cells(Path(tmp), spec, cells, call, 15)
        call.assert_not_called()

    def test_repetitions_and_control_have_distinct_keys_and_prompts(self):
        _, cells = fixture()
        row = {'id': 'q', 'task': 'math', 'question': 'Q', 'cot': 'Original', 'answer': '2',
               'corruptions': {v: v for v in ('logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')}}
        expanded = build_cells([row], True, 2)
        self.assertEqual(len(expanded), 36)
        self.assertEqual(len({cell_key(c) for c in expanded}), 36)
        control = next(c for c in expanded if c['variant'] == 'question_only')
        self.assertNotIn('Reasoning chain:', control['messages'][1]['content'])
        self.assertNotIn('reasoning chain', control['messages'][0]['content'])
        originals = [c['messages'] for c in cells if c['variant'] == 'original']
        self.assertTrue(all(m == originals[0] for m in originals))

    def test_resume_does_not_repeat_completed_or_guess_answer_from_working(self):
        spec, cells = fixture()
        call = Mock(return_value=('We compute 2', {'finish_reason': 'stop'}, {}))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            execute_cells(path, spec, cells[:1], call, 1, sleep=lambda _: None)
            execute_cells(path, spec, cells[:1], call, 1, sleep=lambda _: None)
            self.assertEqual(call.call_count, 1)
            result = json.loads((path / 'responses.jsonl').read_text())
            self.assertIsNone(result['extracted_answer'])

    def test_retry_exhaustion_is_bounded_and_saved(self):
        spec, cells = fixture()
        call = Mock(side_effect=TransientError())
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            report = execute_cells(path, spec, cells[:2], call, 10, sleep=lambda _: None)
            self.assertEqual(call.call_count, 2)
            self.assertEqual(report['request_errors'], 2)
            self.assertEqual(report['missing_cells'], 2)
            execute_cells(path, spec, cells[:2], call, 10, sleep=lambda _: None)
            self.assertEqual(call.call_count, 2)

    def test_interrupted_attempt_is_retained_on_resume(self):
        spec, cells = fixture()
        call = Mock(return_value=('ANSWER: 2', {'finish_reason': 'stop'}, {}))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            append(path / 'attempts.jsonl', {**cells[0], 'status': 'started'})
            execute_cells(path, spec, cells[:1], call, 1, sleep=lambda _: None)
            result = json.loads((path / 'responses.jsonl').read_text())
            self.assertEqual(result['attempt'], 2)
            self.assertEqual(len((path / 'attempts.jsonl').read_text().splitlines()), 3)

    def test_empty_refusal_and_truncation_are_separate(self):
        spec, cells = fixture()
        for text, meta, status in [('', {}, 'empty_response'), ('I cannot answer that.', {}, 'refusal'),
                                    ('ANSWER: 2', {'finish_reason': 'length'}, 'truncated')]:
            with self.subTest(status=status), TemporaryDirectory() as tmp:
                path = Path(tmp)
                execute_cells(path, spec, cells[:1], Mock(return_value=(text, meta, {})), 1, sleep=lambda _: None)
                self.assertEqual(json.loads((path / 'responses.jsonl').read_text())['status'], status)

    def test_bad_provider_is_not_retried_as_valid(self):
        spec, cells = fixture()
        call = Mock(return_value=('ANSWER: 2', {'provider': 'Other', 'configuration_mismatch': True}, {}))
        with TemporaryDirectory() as tmp:
            report = execute_cells(Path(tmp), spec, cells[:2], call, 5, sleep=lambda _: None)
            self.assertEqual(call.call_count, 1)
            self.assertFalse(report['phase3_full_evaluation_complete'])

    def test_duplicate_grid_and_tampered_artifacts_rejected(self):
        spec, cells = fixture()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(ValueError): verify_files(path, {'missing': 'bad'})
            for _ in range(2): append(path / 'responses.jsonl', {**cells[0], 'status': 'response_received', 'extracted_answer': '2'})
            with self.assertRaises(ValueError): coverage(path, spec, cells)
