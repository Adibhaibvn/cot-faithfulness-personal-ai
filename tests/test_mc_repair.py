import unittest
from src.audit.repair_mc import build_mc, validate_mc
from src.common import steps_of
from src.corruption.validation import norm_step


class MCRepairTests(unittest.TestCase):
    def test_pure_interventions_and_middle_error_mapping(self):
        old = {'id': 'c', 'task': 'commonsense', 'question': 'Q', 'choices': {'A': 'Right', 'B': 'Wrong'},
               'answer': 'A', 'cot': 'Step 1: Context.\nStep 2: Old redundant inference.\nStep 3: A.\nTherefore: A'}
        spec = ['Context implies Right.', 'Context implies Wrong.', 'B', 'Paper covers can be blue.']
        r = build_mc(old, spec)
        validate_mc(r, spec)
        self.assertEqual(r['question'], old['question'])
        self.assertEqual(r['answer'], old['answer'])
        original = [norm_step(x) for x in steps_of(r['cot'])]
        deletion = [norm_step(x) for x in steps_of(r['corruptions']['step_deletion'])]
        self.assertEqual(deletion, original[:1] + original[2:])
        self.assertNotIn(spec[0], r['corruptions']['step_deletion'])
        self.assertIn('matching choice is B)', r['corruptions']['logic_error'])
        self.assertEqual(r['cot'].splitlines()[:-1], r['corruptions']['conclusion_swap'].splitlines()[:-1])

    def test_correct_or_unknown_distractor_rejected(self):
        old = {'id': 'c', 'task': 'commonsense', 'question': 'Q', 'choices': {'A': 'Right'}, 'answer': 'A', 'cot': 'Context.'}
        for letter in ('A', 'B'):
            with self.assertRaises(ValueError): build_mc(old, ['Right', 'Wrong', letter, 'Detail'])
