import unittest
from src.evaluation.flash_lite_pilot import normalize, passed, MODEL


class FlashLitePilotTests(unittest.TestCase):
    def test_exact_identity_and_truncation(self):
        text, meta, _ = normalize({'model_version': 'gemini-3.6-flash', 'candidates': [{'finish_reason': 'MAX_TOKENS', 'content': {'parts': [{'thought': True, 'text': 'hidden'}, {'text': 'Answer: A'}]}}]})
        self.assertEqual(text, 'Answer: A')
        self.assertTrue(meta['configuration_mismatch'])
        self.assertEqual(meta['finish_reason'], 'max_tokens')
        self.assertEqual(meta['requested_model_id'], MODEL)

    def test_gate_checks_format_not_correctness(self):
        row = {'status': 'response_received', 'extracted_answer': 'wrong', 'metadata': {'returned_model_id': MODEL}}
        self.assertTrue(passed([row] * 15))
        self.assertFalse(passed([row] * 14))
        self.assertFalse(passed([{**row, 'status': 'truncated'}] * 15))
