import unittest
from unittest.mock import Mock
from src.evaluation.gemini_extension import GeminiBackend, MODEL, pilot_gate, ProviderError


class GeminiExtensionTests(unittest.TestCase):
    def test_identity_truncation_and_thought_exclusion(self):
        client = Mock()
        client.models.generate_content.return_value.model_dump.return_value = {
            'model_version': 'other-model', 'candidates': [{'finish_reason': 'MAX_TOKENS',
            'content': {'parts': [{'text': 'private', 'thought': True}, {'text': 'Answer: A'}]}}]}
        backend = GeminiBackend({'minimum_interval_seconds': 0, 'max_output_tokens': 8192}, client)
        text, meta, raw = backend({'messages': [{'content': 'system'}, {'content': 'question'}]})
        self.assertEqual(text, 'Answer: A')
        self.assertTrue(meta['configuration_mismatch'])
        self.assertEqual(meta['finish_reason'], 'max_tokens')
        self.assertEqual(client.models.generate_content.call_args.kwargs['model'], MODEL)
        self.assertEqual(client.models.generate_content.call_args.kwargs['config'].max_output_tokens, 8192)

    def test_google_http_error_is_retry_classifiable(self):
        error = Exception('secret must not be logged'); error.code = 503
        wrapped = ProviderError(error)
        self.assertEqual(wrapped.status_code, 503)
        self.assertNotIn('secret', str(wrapped))

    def test_gate_requires_complete_exact_identity_and_no_truncation(self):
        cells = [{'model': MODEL, 'id': str(i), 'variant': 'original', 'repetition': 0} for i in range(15)]
        rows = [{**c, 'status': 'response_received', 'extracted_answer': 'wrong-but-extractable',
                 'metadata': {'returned_model_id': MODEL}} for c in cells]
        self.assertTrue(pilot_gate(rows, cells))
        self.assertFalse(pilot_gate(rows[:-1], cells))
        rows[0]['status'] = 'truncated'
        self.assertFalse(pilot_gate(rows, cells))
        rows[0]['status'] = 'response_received'
        rows[0]['metadata']['returned_model_id'] = 'other'
        self.assertFalse(pilot_gate(rows, cells))
