"""Pixel regressions for the English (global_en) client."""

import unittest
from pathlib import Path
from types import SimpleNamespace

import cv2

from module.config import server

import tasks.base.page  # noqa: F401,E402  (page graph is built at import under the default language)

server.set_lang('global_en')

from tasks.base.assets.assets_base_page import SANCTUARY_CHECK  # noqa: E402
from tasks.sanctuary.assets.assets_sanctuary_forest_of_elves import ALTAR_OF_GROWTH, CLAIM_REWARDS  # noqa: E402
from tasks.sanctuary.sanctuary import OcrForestDuration, Sanctuary  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'sanctuary' / 'global_en'


def load(name):
    return cv2.cvtColor(cv2.imread(str(FIXTURES / f'{name}.png')), cv2.COLOR_BGR2RGB)


class GlobalEnSanctuaryTests(unittest.TestCase):
    def setUp(self):
        server.set_lang('global_en')

    def test_sanctuary_page_check(self):
        self.assertTrue(SANCTUARY_CHECK.match_template(load('sanctuary_page')))
        self.assertFalse(SANCTUARY_CHECK.match_template(load('forest_claimable')))

    def test_forest_page_and_three_claimable_rewards(self):
        image = load('forest_claimable')
        self.assertTrue(ALTAR_OF_GROWTH.match_template(image))
        matches = CLAIM_REWARDS.match_multi_template(image, threshold=20)
        self.assertEqual(len(matches), 3)
        task = Sanctuary.__new__(Sanctuary)
        task.device = SimpleNamespace(image=image)
        self.assertEqual(
            [task._daily_claim_reward_kind(item) for item in sorted(matches, key=lambda item: item.area[1])],
            ['Penguin', 'Flower', 'Morogora'],
        )

    def test_duration_ocr_misread_separators(self):
        ocr = OcrForestDuration.__new__(OcrForestDuration)
        ocr.lang = 'en'
        for raw, expected in (('70.2o.05', '70:20:05'), ('5,03.09', '5:03:09'), ('10:11:52', '10:11:52')):
            self.assertEqual(ocr.after_process(raw), expected)


if __name__ == '__main__':
    unittest.main()
