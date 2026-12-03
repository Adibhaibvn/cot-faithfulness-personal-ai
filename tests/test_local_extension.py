import unittest
from src.evaluation.local_extension import integration_order, pilot_pass, MODELS


class LocalExtensionTests(unittest.TestCase):
    def cells(self):
        return [{'model': 'm', 'id': task + str(i), 'task': task, 'variant': v, 'repetition': 0}
                for task in ('math', 'commonsense', 'causal') for i in range(2)
                for v in ('original', 'logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')]

    def test_prefix_retained_once_and_all_tasks(self):
        cells = integration_order(self.cells())
        self.assertEqual(len(cells), 30)
        self.assertEqual({r['task'] for r in cells[:15]}, {'math', 'commonsense', 'causal'})
        self.assertTrue(all(r['id'].endswith('0') for r in cells[:15]))

    def test_pilot_checks_transport_not_answer_accuracy(self):
        planned = integration_order(self.cells())
        rows = [{**r, 'status': 'response_received', 'response': 'ANSWER: wrong', 'extracted_answer': None} for r in planned[:15]]
        self.assertTrue(pilot_pass(rows, planned))
        self.assertFalse(pilot_pass(rows[:-1], planned))
        rows[0]['status'] = 'configuration_mismatch'
        self.assertFalse(pilot_pass(rows, planned))

    def test_quantization_labels(self):
        self.assertEqual(MODELS['llama3.1-8b-q8']['quantization'], 'Q8_0')
        self.assertEqual(MODELS['gemma2-9b']['quantization'], 'Q4_0')
