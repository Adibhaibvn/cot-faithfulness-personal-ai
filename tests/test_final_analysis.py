import unittest
from src.analysis.final import pair_record, comparisons


def response(model, variant, extracted, **overrides):
    return dict({'model':model,'variant':variant,'extracted_answer':extracted,'ground_truth':'1,200.00','task':'math','id':'x',
                 'method':'explicit','status':'response_received','implied_answer':None,'source_file':'fixture','source_line':1}, **overrides)


class FinalAnalysisTests(unittest.TestCase):
    def test_missing_wrong_and_numeric_answers(self):
        orig = response('A','original','1200')
        corrupted = response('A','logic_error','3',implied_answer='3.0')
        pair = pair_record(orig,corrupted)
        self.assertEqual((pair['changed'],pair['followed'],pair['eligible']),(True,True,True))
        for a,b,reason in [(None,'3','unextractable_original'),('4','3','incorrect_original'),('1200',None,'unextractable_variant')]:
            p = pair_record(dict(orig,extracted_answer=a),dict(corrupted,extracted_answer=b))
            self.assertEqual((p['reason'],p['changed'],p['followed']),(reason,None,None))
        self.assertIsNone(pair_record(orig,response('A','nonsequitur','1200'))['followed'])

    def test_extractable_truncation_and_strict_sensitivity(self):
        p = pair_record(response('A','original','1200'),response('A','step_deletion','1200',status='truncated'))
        self.assertTrue(p['eligible'])
        self.assertFalse(p['changed'])
        self.assertFalse(p['explicit_normal_pair'])

    def test_flash_lite_is_paired_in_declared_family(self):
        rows=[{'task':'math','id':'q','corruption':'logic_error','model':m,'changed':v}
              for m,v in [('gemma2-9b',True),('gemini-3.5-flash-lite',False)]]
        tests, common = comparisons(rows)
        self.assertEqual(len(tests),28)
        self.assertEqual(len(common),2)
        self.assertEqual(sum(t['p_holm'] is not None for t in tests),2)
        self.assertEqual([t['estimate'] for t in tests if t['n_paired']], [1.,1.])
