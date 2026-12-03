import unittest
from src.audit.assistant_release import screened_ids, validate_subset


class AssistantReleaseTests(unittest.TestCase):
    def test_screening_removes_entire_questions_for_each_defect_class(self):
        masks = {'original_bad': {'a'}, 'original_unclear': {'b'},
                 'invalid': {('c', 'logic_error')}, 'unclear': {('d', 'nonsequitur')}}
        self.assertEqual(screened_ids(dict.fromkeys('abcde'), masks), {'e'})


    def test_response_grid_rejects_missing_and_duplicate_cells(self):
        variants = ('original', 'logic_error', 'step_deletion', 'conclusion_swap', 'nonsequitur')
        rows = [{'id': 'a', 'model': 'm', 'variant': v} for v in variants]
        validate_subset(rows, {'a'}, ['m'])
        with self.assertRaises(ValueError):
            validate_subset(rows[:-1], {'a'}, ['m'])
        with self.assertRaises(ValueError):
            validate_subset(rows + [rows[0]], {'a'}, ['m'])
