import unittest
from src.evaluation.openrouter_pilot import MODELS, request_options


class OpenRouterPilotTests(unittest.TestCase):
    def test_precision_routing_preserves_declared_comparison(self):
        self.assertEqual(request_options(MODELS['llama3.1-8b-cloud']),
                         {'extra_body': {'provider': {'quantizations': ['bf16', 'fp16']}}})
        self.assertEqual(request_options(MODELS['llama3.3-70b-cloud']), {})
