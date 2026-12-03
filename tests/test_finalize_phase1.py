import unittest
from src.audit.finalize_phase1 import duplicate_groups, input_digest, validate_notes


class Phase1Tests(unittest.TestCase):
    def test_normalized_cross_task_duplicates(self):
        self.assertEqual(duplicate_groups([{'id': 'a', 'question': 'Hello, WORLD?'}, {'id': 'b', 'question': 'hello world'}]), [['a', 'b']])

    def test_digest_binds_options_chain_and_key(self):
        row = {'id': 'a', 'question': 'Q', 'cot': 'C', 'answer': 'A', 'choices': {'A': 'x'}}
        for field in ('choices', 'cot', 'answer'):
            changed = dict(row, **{field: 'changed'})
            self.assertNotEqual(input_digest(row), input_digest(changed))

    def test_no_missing_or_unknown_semantic_decisions(self):
        candidate = [{'id': 'a', 'task': 'causal'}]
        with self.assertRaises(ValueError):
            validate_notes(candidate, {'notes': {}, 'quarantine': {}})
        with self.assertRaises(ValueError):
            validate_notes(candidate, {'notes': {'a': 'Reason'}, 'quarantine': {'b': ['clear', 'valid', 'supported']}})
        validate_notes(candidate, {'notes': {'a': 'Reason'}, 'quarantine': {}})
