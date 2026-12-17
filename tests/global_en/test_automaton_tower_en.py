"""Automaton Tower on the English client: screen recognition and floor numbers."""

import unittest
from pathlib import Path

import cv2

from module.config import server

import tasks.base.page  # noqa: F401,E402  (page graph is built at import under the default language)

server.set_lang('global_en')

from tasks.automaton_tower.assets import assets_automaton_tower as A  # noqa: E402
from tasks.automaton_tower.assets import assets_automaton_tower_entry as E  # noqa: E402
from tasks.automaton_tower.assets import assets_automaton_tower_settlement as S  # noqa: E402
from tasks.automaton_tower.entry import AutomatonTowerFloorOcr  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'global_en'

#: (asset, fixture that shows it, fixture that must not)
SCREENS = (
    (A.AUTOMATON_TOWER_CHECK, 'levels', 'prepare'),
    (A.AUTOMATON_TOWER_LANDING_CHECK, 'levels', 'floors'),
    (A.AUTOMATON_TOWER_ENTER, 'levels', 'floors'),
    (E.TOWER_STAGE_CONFIRM, 'level_confirm', 'levels'),
    (E.TOWER_SEASON_INFO, 'season_info', 'floors'),
    (A.AUTOMATON_TOWER_CHOOSE_TEAM, 'floors', 'levels'),
    (A.AUTOMATON_TOWER_FLOOR_CHECK, 'floors', 'levels'),
    (A.AUTOMATON_TOWER_PREPARE_CHECK, 'prepare', 'floors'),
    (A.AUTOMATON_TOWER_BATTLE_START, 'prepare', 'floors'),
    (A.AUTOMATON_TOWER_DEVICE_DIALOG, 'device', 'clear'),
    (A.AUTOMATON_TOWER_DEVICE_CONFIRM, 'device', 'clear'),
    (A.AUTOMATON_TOWER_CLEAR, 'clear', 'device'),
    (A.AUTOMATON_TOWER_NEXT_FLOOR, 'clear', 'prepare'),
    (A.AUTOMATON_TOWER_SPEED_2X, 'battle_2x', 'battle_1x'),
    (A.AUTOMATON_TOWER_SPEED_1X, 'battle_1x', 'battle_2x'),
    (S.TOWER_CONQUER, 'final_clear', 'clear'),
    (S.TOWER_CONQUEST_NOTICE, 'conquest_notice', 'final_clear'),
    (S.TOWER_CONQUERED, 'conquered', 'levels'),
)


def load(name):
    return cv2.cvtColor(cv2.imread(str(FIXTURES / f'tower_{name}.png')), cv2.COLOR_BGR2RGB)


class TowerScreenTests(unittest.TestCase):
    def setUp(self):
        server.set_lang('global_en')

    def test_templates_match_their_screens_only(self):
        for button, shown, absent in SCREENS:
            with self.subTest(asset=button.name, shown=shown, absent=absent):
                self.assertTrue(button.match_template_luma(load(shown), similarity=0.85))
                self.assertFalse(button.match_template_luma(load(absent), similarity=0.85))

    def test_floor_numbers(self):
        for button, name in ((A.OCR_FLOOR_LIST, 'floors'), (A.OCR_FLOOR_PREPARE, 'prepare')):
            with self.subTest(fixture=name):
                ocr = AutomatonTowerFloorOcr(button, lang='en')
                self.assertEqual(2, ocr.ocr_single_line(load(name)))

    def test_full_floor_label(self):
        ocr = AutomatonTowerFloorOcr(A.OCR_FLOOR_PREPARE, lang='en')
        self.assertTrue(ocr.has_floor_label(load('prepare')))


if __name__ == '__main__':
    unittest.main()
