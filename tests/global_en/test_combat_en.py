"""Hunt / Spirit Altar stamina farming on the English client: screens and OCR."""

import unittest
from datetime import timedelta
from pathlib import Path

import cv2

from module.config import server

import tasks.base.page  # noqa: F401,E402  (page graph is built at import under the default language)

server.set_lang('global_en')

from module.ocr.ocr import Duration  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_configs_combat_entry as ENTRY  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_fast_combat as FAST  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_battle as BATTLE  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_common as COMMON  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_settlement as SETTLEMENT  # noqa: E402
from tasks.dungeon.repeat import CombatRepeatMixin  # noqa: E402
from tasks.dungeon.repeat_progress import read_repeat_combat_progress  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'global_en'

#: (asset, fixture that shows it, fixture that must not)
SCREENS = (
    (ENTRY.COMMON_ENTRY, 'battle_seasonal', 'hunt'),
    (ENTRY.SEASON_ENTRY, 'battle_normal', 'altar'),
    (ENTRY.HUNT_CHECK, 'hunt', 'altar'),
    (ENTRY.ALTER_CHECK, 'altar', 'hunt'),
    (FAST.FAST_COMBAT_RESULT_CLOSE, 'quick_result', 'bg_calculated'),
    (COMMON.REPEAT_COMBAT_MENU_CHECK, 'bg_menu', 'bg_running'),
    (COMMON.REPEAT_COMBAT_MENU_CHECK, 'bg_gear', 'hunt'),
    (COMMON.REPEAT_START, 'bg_menu', 'bg_running'),
    (COMMON.TAB_AUTO_BATTLE_SETTINGS, 'bg_gear', 'hunt'),
    (COMMON.TAB_AUTO_GEAR_SORT_SETTINGS, 'bg_menu', 'hunt'),
    (BATTLE.REPEAT_COMBAT_TIMES_MAX, 'bg_menu', 'bg_gear'),
    (BATTLE.REPEAT_COMBAT_TIMES_MINIMUM, 'bg_menu', 'bg_gear'),
    (SETTLEMENT.SETTLEMENT_INTERRUPT, 'bg_running', 'bg_finished'),
    (SETTLEMENT.SETTLEMENT_SETTLE, 'bg_finished', 'bg_calculating'),
    (SETTLEMENT.SETTLEMENT_SETTLE, 'bg_finished', 'bg_running'),
    (SETTLEMENT.SETTLEMENT_PROCESSING, 'bg_calculating', 'bg_finished'),
    (SETTLEMENT.SETTLEMENT_CLOSE, 'bg_calculated', 'bg_finished'),
)


def load(name):
    return cv2.cvtColor(cv2.imread(str(FIXTURES / f'combat_{name}.png')), cv2.COLOR_BGR2RGB)


class CombatScreenTests(unittest.TestCase):
    def setUp(self):
        server.set_lang('global_en')

    def test_templates_match_their_screens_only(self):
        for button, shown, absent in SCREENS:
            with self.subTest(asset=button.name, shown=shown, absent=absent):
                self.assertTrue(button.match_template_luma(load(shown), similarity=0.8))
                self.assertFalse(button.match_template_luma(load(absent), similarity=0.8))

    def test_background_battle_progress(self):
        progress = read_repeat_combat_progress(load('bg_running'), 'en')
        self.assertEqual((1, 4), (progress.completed, progress.total))
        self.assertEqual(timedelta(minutes=1, seconds=58), progress.elapsed)

    def test_estimated_duration_on_second_line(self):
        duration = Duration(COMMON.OCR_REMAINING_TIME, lang='en').ocr_single_line(load('bg_menu'))
        self.assertEqual(timedelta(minutes=7), duration)

    def test_english_client_uses_background_battling(self):
        self.assertTrue(CombatRepeatMixin._uses_server_repeat_combat(None))


if __name__ == '__main__':
    unittest.main()
