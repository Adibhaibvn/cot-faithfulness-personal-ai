import csv
from collections import defaultdict
from pathlib import Path
import unittest

from src.followup_curation.logic_bank import Scenario, items


class LogicQuestions(unittest.TestCase):
    def test_solve_both_versions_across_authored_families(self):
        with Path('review/masked_expansion/logic_scenarios.tsv').open() as stream:
            scenarios = [Scenario(row['name'], tuple(row['objects'].split('|')), row['location'])
                         for row in csv.DictReader(stream, delimiter='\t')]
        rows = items(scenarios)
        self.assertEqual(len(rows), len(scenarios))
        self.assertEqual(len({row['id'] for row in rows}), len(rows))
        families = defaultdict(set)
        for scenario, row in zip(scenarios, rows, strict=True):
            families[row['family']].add(row['split'])
            self.assertNotEqual(row['gold'], row['target'])
            gold, target = (row['choices'][row[key]] for key in ('gold', 'target'))
            a, b, c, d = scenario.objects
            if row['family'] == 'precedence-start':
                self.assertEqual((gold, target), (a, b))
            elif row['family'] == 'necessary-feature':
                self.assertEqual((gold, target), (f'{a} is excluded', f'{b} is excluded'))
            elif row['family'] == 'direct-adjacency':
                self.assertEqual((gold, target), (f'{b} goes immediately after {a}', f'{c} goes immediately after {a}'))
            elif row['family'] == 'paired-choice':
                self.assertEqual((gold, target), (f'{a} with {c}', f'{a} with {d}'))
            elif row['family'] == 'conditional-category':
                self.assertEqual((gold, target), (b, c))
            elif row['family'] == 'position-completion':
                self.assertEqual((gold, target), (d, b))
            else:
                self.fail(f'Missing expected answer for {row["family"]}')
        self.assertTrue(all(len(splits) == 1 for splits in families.values()))

    def test_split_crossing_family_rejected_even_with_different_wording(self):
        from src.followup.benchmark import compare_questions

        first = dict(id='a', family='common', split='test', question='Amber ornaments displayed tonight')
        second = dict(id='b', family='common', split='replication', question='Green pears harvested at noon')
        with self.assertRaisesRegex(ValueError, 'Possible duplicate'):
            compare_questions([first, second], [])
        same_split = dict(second, split='test')
        self.assertEqual(compare_questions([first, same_split], [])['duplicate_comparisons'], 1)
