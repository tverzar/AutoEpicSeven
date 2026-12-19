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
from tasks.dungeon.assets import assets_dungeon_configs_combat_grade_hunt as HUNT_GRADES  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_fast_combat as FAST  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_battle as BATTLE  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_common as COMMON  # noqa: E402
from tasks.dungeon.assets import assets_dungeon_repeat_settlement as SETTLEMENT  # noqa: E402
from tasks.dungeon.assets.assets_dungeon_repeat_gear import OCR_EQUIPMENT_SCORE, OCR_HERO_SPEED, OCR_LEGENDARY_SPEED  # noqa: E402
from tasks.dungeon.repeat import CombatRepeatMixin, RepeatCombatDigit  # noqa: E402
from tasks.dungeon.repeat_progress import read_repeat_combat_progress  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'global_en'

#: (asset, fixture that shows it, fixture that must not)
SCREENS = (
    (ENTRY.COMMON_ENTRY, 'battle_seasonal', 'hunt'),
    (ENTRY.SEASON_ENTRY, 'battle_normal', 'altar'),
    (ENTRY.HUNT_CHECK, 'hunt', 'altar'),
    (ENTRY.ALTER_CHECK, 'altar', 'hunt'),
    (HUNT_GRADES.MID, 'hunt_grades', 'battle_normal'),
    (HUNT_GRADES.HIGH, 'hunt_grades', 'battle_normal'),
    (HUNT_GRADES.HELL, 'hunt_grades', 'battle_normal'),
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


    def test_background_battling_setting(self):
        from types import SimpleNamespace
        task = SimpleNamespace(task_config=SimpleNamespace(Combat=SimpleNamespace(UseBackgroundBattling=False)))
        self.assertFalse(CombatRepeatMixin._use_background_battling(task))
        task.task_config.Combat.UseBackgroundBattling = True
        self.assertTrue(CombatRepeatMixin._use_background_battling(task))
        # An older config without the option keeps background battling on.
        task.task_config.Combat = SimpleNamespace()
        self.assertTrue(CombatRepeatMixin._use_background_battling(task))

    def test_unrecognized_grade_row_is_clicked_by_position(self):
        from unittest.mock import MagicMock, patch

        import tasks.dungeon.entry as entry
        from tasks.dungeon.plan import HUNT_PLAN

        class Clock:
            def __init__(self, limit=0, count=0):
                self.limit = limit

            def start(self):
                return self

            clear = reset = start

            def started(self):
                return False

            def reached(self):
                return self.limit == 3  # only the position fallback timer

        task = MagicMock()
        task._combat_grade.return_value = "Hell"
        task._hunt_boss.return_value = "Wyvern"
        prepared = iter([False, True])
        task._is_prepare_page.side_effect = lambda: next(prepared)
        task._handle_dungeon_additional.return_value = False
        task.appear_then_click.return_value = False
        task.match_template_luma.return_value = True
        with patch.object(entry, "Timer", Clock):
            self.assertTrue(entry.CombatEntryMixin._enter_prepare_page(task, HUNT_PLAN))
        task.device.click.assert_called_once_with(HUNT_PLAN.grades["Hell"])

    def test_gear_settings_window_values(self):
        image = cv2.cvtColor(cv2.imread(str(FIXTURES / 'combat_gear_settings.png')), cv2.COLOR_BGR2RGB)
        for button, name, expected in (
            (OCR_EQUIPMENT_SCORE, 'score', 30),
            (OCR_HERO_SPEED, 'hero', 3),
            (OCR_LEGENDARY_SPEED, 'epic', 4),
        ):
            with self.subTest(slider=name):
                self.assertEqual(expected, RepeatCombatDigit(button, lang='en', name=name).ocr_single_line(image))

    def test_hero_speed_slider_never_clicks_the_filter_toggle(self):
        # The first dot of the Hero speed slider sits at x=423, but a click left of x=424
        # toggles the Hero filter in the English window.
        points = CombatRepeatMixin._repeat_slider_points('hero_speed')
        self.assertEqual(3, len(points))
        for point in points:
            self.assertGreaterEqual(point.area[0], 424, point.name)
        self.assertLessEqual(points[-1].area[2], 564)
        # The first dot of the Equipment score slider (value 22) is not reachable left of x=318.
        score = CombatRepeatMixin._repeat_slider_points('equipment_score')
        self.assertEqual(6, len(score))
        self.assertGreaterEqual(score[0].area[0], 318)
        try:
            server.set_lang('global_cn')
            self.assertEqual(421, CombatRepeatMixin._repeat_slider_points('hero_speed')[0].area[0])
        finally:
            server.set_lang('global_en')

    def test_disabled_toggle_does_not_loop_forever(self):
        class Stub(CombatRepeatMixin):
            def __init__(self):
                self.clicks = 0
                self.device = type('D', (), {'click': lambda d, b: setattr(self, 'clicks', self.clicks + 1)})()

            def match_color(self, button, threshold=0):
                return button == 'off'

            def interval_is_reached(self, *a, **k):
                return True

            def interval_reset(self, *a, **k):
                pass

        stub = Stub()
        results = [stub._ensure_repeat_toggle(True, 'on', 'off', 'owned energy') for _ in range(6)]
        self.assertEqual([False, False, False, True, True, True], results)
        self.assertEqual(3, stub.clicks)

if __name__ == '__main__':
    unittest.main()
