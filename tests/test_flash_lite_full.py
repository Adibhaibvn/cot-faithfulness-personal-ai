import unittest
from src.evaluation.flash_lite_full import quota_policy


class FlashLiteFullTests(unittest.TestCase):
    def test_daily_quota_stops_without_retry(self):
        daily, delay = quota_policy({'violations': [{'quotaId': 'RequestsPerDayPerModel'}], 'retryDelay': '3600s'})
        self.assertTrue(daily)
        self.assertEqual(delay, 3600)

    def test_transient_minimum_cooldown_and_provider_delay(self):
        self.assertEqual(quota_policy({}), (False, 60))
        self.assertEqual(quota_policy({'details': [{'retryDelay': '75s'}]}), (False, 75))
