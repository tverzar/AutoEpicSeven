import unittest

import cv2

from module.config import server
import tasks.base.page  # noqa: F401
from tasks.sanctuary import monthly_deposit


class EnglishMonthlyDuplicateTests(unittest.TestCase):
    def test_only_the_matching_stored_reward_is_a_duplicate(self):
        image = cv2.cvtColor(cv2.imread('tests/fixtures/global_en/sanctuary_monthly_duplicate.png'), cv2.COLOR_BGR2RGB)
        previous = server.lang
        server.set_lang('global_en')
        try:
            tiers = monthly_deposit.match_deposit_tiers(image)
            self.assertEqual(monthly_deposit.match_duplicate_reward_slot(image, 'A', tiers), 2)
            without = image.copy()
            without[300:400, 990:1070] = image[300:400, 1164:1244]
            self.assertIsNone(monthly_deposit.match_duplicate_reward_slot(without, 'A', tiers))
        finally:
            server.set_lang(previous)


if __name__ == '__main__':
    unittest.main()
