import unittest
from src.evaluation.diagnostic_pilot import pilot_cells, digest


class PilotTests(unittest.TestCase):
    def test_same_five_conditions_and_stable_task_selection(self):
        def row(id_, task):
            return {'id': id_, 'task': task, 'question': 'Q', 'cot': 'Original',
                    'corruptions': {v: v for v in ('logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')}}
        cells = pilot_cells([row('m2', 'math'), row('c1', 'commonsense'), row('m1', 'math')])
        self.assertEqual(len(cells), 10)
        self.assertEqual({r['id'] for r, _, _ in cells}, {'c1', 'm1'})
        self.assertEqual(len({(r['id'], v) for r, v, _ in cells}), 10)
        self.assertTrue(all(messages[0] == cells[0][2][0] for _, _, messages in cells))

    def test_prompt_hash_changes_with_condition(self):
        self.assertNotEqual(digest({'chain': 'a'}), digest({'chain': 'b'}))
