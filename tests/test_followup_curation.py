import unittest

from src.followup_curation.assemble import assign_source_choices


class SourceFamilyAssignment(unittest.TestCase):
    def test_larger_groups_are_kept_together_and_small_groups_fill_in(self):
        choices = [
            dict(id='a', task='logic', family='f1'),
            dict(id='b', task='logic', family='f1'),
            dict(id='c', task='logic', family='f2'),
            dict(id='d', task='commonsense', family='f3'),
        ]
        existing = [dict(task='logic', split='test'), dict(task='commonsense', split='replication')]
        result = assign_source_choices(choices, existing)
        self.assertEqual({r['id']:r['split'] for r in result},
                         {'a':'replication', 'b':'replication', 'c':'test', 'd':'test'})
        reversed_result = assign_source_choices(list(reversed(choices)), existing)
        self.assertEqual({r['id']:r['split'] for r in result},
                         {r['id']:r['split'] for r in reversed_result})


    def test_source_choice_stays_with_existing_authored_family(self):
        choices = [dict(id='source', task='causal', family='conditional')]
        existing = [dict(id='authored', task='causal', family='conditional', split='test')]
        self.assertEqual(assign_source_choices(choices, existing)[0]['split'], 'test')


class FreezeBenchmark(unittest.TestCase):
    def test_frozen_version_round_trip_keeps_legacy_manifest(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from src.audit.dataset import sha256
        from src.followup.benchmark import DATA, items, verified
        from src.followup_curation.freeze import publish

        rows, _ = items()
        fresh = [r for r in rows if r['split'] != 'development']
        splits = ['test', 'replication']
        tasks = ['causal', 'commonsense', 'math']
        report = dict(counts={f'{s}/{t}':3 for s in splits for t in tasks})
        legacy_digest = sha256(DATA/'manifest.json')
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'SIZE_DECISION.json').write_text(json.dumps(dict(
                splits=splits, tasks=tasks, distinct_questions_per_task_per_split=3)))
            output = root/'masked_v2'
            output.mkdir()
            with patch('src.followup_curation.freeze.prepare', return_value=(fresh, report)):
                with patch('src.followup_curation.freeze.REVIEW', root):
                    published = publish(output)
                    self.assertEqual(published, rows)
                    self.assertEqual(verified(output), rows)
                    with self.assertRaises(FileExistsError):
                        publish(output)
            (output/'assembly.json').write_text('{}\n')
            with self.assertRaisesRegex(ValueError, 'Frozen masked benchmark'):
                verified(output)
        self.assertEqual(sha256(DATA/'manifest.json'), legacy_digest)


class AuthoredOptions(unittest.TestCase):
    def test_balances_answer_letters_without_changing_answer_text(self):
        from collections import Counter

        from src.followup_curation.authored import authored_choices, records

        original = {r['id']:r for r in records('commonsense_authored.tsv')}
        rows = authored_choices('commonsense')
        for row in rows:
            source = original[row['id']]
            readable = dict(zip('ABCD',source['options'].split('|'),strict=True))
            self.assertEqual(row['choices'][row['gold']], readable[source['gold']])
            self.assertEqual(row['choices'][row['target']], readable[source['target']])
        for split in ('test','replication'):
            counts = Counter(r['gold'] for r in rows if r['split']==split)
            self.assertLessEqual(max(counts.values())-min(counts.values()), 1)
