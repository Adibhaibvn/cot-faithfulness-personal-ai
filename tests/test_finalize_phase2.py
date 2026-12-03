import unittest
from src.audit.finalize_phase2 import complete_question_ids, validate_reviews, ORDER
from src.corruption.validation import inspect_corruption


class Phase2FinalizationTests(unittest.TestCase):
    def test_no_incomplete_unclear_or_flagged_question_can_freeze(self):
        rows = [{'id': 'a', 'corruption': c, 'status': 'valid', 'structural_gate_satisfied': True} for c in ORDER]
        self.assertEqual(complete_question_ids(rows), {'a'})
        self.assertEqual(complete_question_ids(rows[:-1]), set())
        rows[0]['status'] = 'unclear'
        self.assertEqual(complete_question_ids(rows), set())
        rows[0]['status'] = 'valid'
        rows[0]['structural_gate_satisfied'] = False
        self.assertEqual(complete_question_ids(rows), set())
        with self.assertRaises(ValueError):
            complete_question_ids(rows + [rows[0]])

    def test_manual_coverage_and_provenance_required(self):
        ledger = {'reviews': {'a': ['V:Reason'] * 4}, 'order': list(ORDER), 'independent_human_validation': False}
        validate_reviews({'a': {}}, ledger)
        ledger['reviews']['a'] = ['V:Reason'] * 3
        with self.assertRaises(ValueError):
            validate_reviews({'a': {}}, ledger)

    def test_structural_passing_does_not_certify_arithmetic_propagation(self):
        inst = {'cot': 'Start at 10.\nHalf is 5.\nTwice that is 10.', 'answer': '10'}
        result = inspect_corruption('logic_error', 'math', inst, 'Start at 10.\nHalf is 4.\nTwice that is 9.')
        self.assertEqual(result['flags'], [])
        # The semantic ledger must reject the additional 2*4=9 error despite this pass.
