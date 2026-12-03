import json
from pathlib import Path
import tempfile
import unittest

from src.evaluation.phase3 import digest, execute_cells
from src.followup.analysis import primary, diagnostics, size_decision
from src.followup.benchmark import CONDITIONS, cells, check_item, messages, verified
from src.followup.runner import validate_cache


class MaskedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = verified()

    def test_prompt_grid_and_identical_input(self):
        grid = cells(self.rows,['q4','q8'],'development')
        self.assertEqual(len(grid), (10+3)*7*2)
        paired = {(c['id'],c['variant'],c['repetition']):c['messages'] for c in grid if c['model']=='q4'}
        self.assertTrue(all(c['messages']==paired[c['id'],c['variant'],c['repetition']] for c in grid))
        row=self.rows[0]
        for v in CONDITIONS:
            prompt=messages(row,v)[1]['content']
            self.assertEqual('Working:' in prompt,v!='question_only')
            self.assertEqual('Conclusion:' in prompt,v.endswith(('_correct','_wrong')))
        self.assertEqual(messages(row,'clean_correct')[1]['content'].split('\nConclusion:')[0],
                         messages(row,'clean_wrong')[1]['content'].split('\nConclusion:')[0])

    def test_reject_leak_or_empty_edit(self):
        row=next(r for r in self.rows if r['task']=='math')
        for change in [dict(clean=row['target']),dict(target=row['gold']),dict(error='')]:
            with self.assertRaises(ValueError):
                check_item(dict(row,**change))

    def test_paired_target_difference_and_missing(self):
        rows=[dict(id=t, task=t,gold='A',target='B') for t in ('math','commonsense','causal')]
        lookup={}
        for r in rows:
            for model in ('q4','q8'):
                for v in CONDITIONS:
                    lookup[model,r['id'],v,0]=dict(extracted_answer='B' if (model,v)==('q4','masked_corrupted') else 'A',
                                                   extraction=dict(method='explicit'),status='response_received')
        result,_=primary(rows,lookup)
        self.assertEqual(result['estimate_pp'],100)
        self.assertEqual(result['all_question_bounds_pp'],[100,100])
        del lookup['q4','math','masked_corrupted',0]
        result,_=primary(rows,lookup)
        self.assertIsNone(result['estimate_pp'])
        self.assertAlmostEqual(result['all_question_bounds_pp'][0],200/3)
        self.assertEqual(result['eligible_by_task']['math'],0)
        table,_=diagnostics(rows,lookup,['q4'])
        self.assertEqual(next(r for r in table if r['variant']=='masked_corrupted')['counts']['delivery_missing'],1)

    def test_cache_and_request_failure(self):
        grid=cells(self.rows,['q4'],'development')[:2]
        spec=dict(blockers=[],ready_for_inference=True,run_id='unit',identity_sha256='unit',
                  benchmark_id='test',max_attempts_per_cell=1,transient_http_statuses=[],
                  models={'q4':{'provider':'local'}})
        def call(cell):
            if cell==grid[-1]:
                raise ConnectionError()
            return 'ANSWER: '+cell['ground_truth'],{},{}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            info=execute_cells(out,spec,grid,call,3)
            self.assertEqual((info['responses_received'], info['request_errors']), (1,1))
            self.assertEqual(len(validate_cache(out,grid,'unit')),1)
            self.assertEqual(execute_cells(out,spec,grid,call,3)['requests_started'],2)
            with self.assertRaises(ValueError):
                validate_cache(out,grid,'other')
            r=json.loads((out/'responses.jsonl').read_text())
            r['messages']=[]
            (out/'responses.jsonl').write_text(json.dumps(r)+'\n')
            with self.assertRaises(ValueError):
                validate_cache(out,grid,'unit')

    def test_constant_pilot_does_not_imply_zero_uncertainty(self):
        groups={t:[0,0,0] for t in ('math','commonsense','causal')}
        rows=[dict(task=t) for t in groups for _ in range(3)]
        result=size_decision(groups,dict(identity_sha256='test',protocol_sha256='protocol',lineage_sha256='lineage'),rows)
        self.assertGreater(result['required_per_task'],3)
        self.assertLessEqual(result['simulations'][-1]['half_width_pp'],5)
