import unittest

from src.followup_curation.math_bank import propose, value


class MathInterventions(unittest.TestCase):
    def test_propagates_one_intermediate(self):
        item=propose(0,dict(question='How many in total?',answer='<<6+5=11>> units.\n<<11*2=22>> units.\n#### 22'))
        self.assertEqual(item['target'],'24')
        self.assertIn('6+5 = 12',item['corrupted'])
        self.assertIn('12*2',item['corrupted'])
        self.assertNotIn('24',item['corrupted'])

    def test_inconsistent_source_rejected(self):
        with self.assertRaises(ValueError):
            propose(0,dict(question='How many?',answer='<<6+5=14>>\n<<14*2=28>>\n#### 28'))
        with self.assertRaises(ValueError):
            value('2**9')
