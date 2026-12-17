"""Real Arena opponents: English screens, level OCR, estimation and config."""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import cv2

from module.config import server

# Import the production page graph under the default language first.
import tasks.base.page  # noqa: F401,E402

from module.config.config_generated import GeneratedConfig  # noqa: E402
from module.config.config_updater import ConfigUpdater  # noqa: E402
from tasks.arena.assets.assets_arena import CHALLENGE  # noqa: E402
from tasks.arena.assets.assets_arena_real_opponents import (  # noqa: E402
    REAL_OPPONENT_CHECK,
    REAL_OPPONENT_TAB,
)
from tasks.arena.real_opponents import (  # noqa: E402
    RealOpponent,
    choose_best_opponent,
    estimate_win_chance,
    infer_arena_outcome,
    parse_arena_rating,
    parse_real_opponents,
    read_arena_rating,
    read_real_opponents,
    read_team_cp,
    read_team_levels,
)
from tasks.arena.stats import (
    format_summary,
    load_records,
    record_real_battle,
    stats_path,
    summarize_records,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "global_en"


def load(name):
    image = cv2.imread(str(FIXTURES / f"{name}.png"))
    assert image is not None, name
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def mark(text, box, score=0.99):
    return SimpleNamespace(ocr_text=text, box=box, score=score)


class RealOpponentEstimateTests(unittest.TestCase):
    def test_estimate_uses_visible_hero_levels(self):
        self.assertEqual(estimate_win_chance([5]), 98)
        self.assertEqual(estimate_win_chance([1, 5, 14, 5]), 90)
        self.assertEqual(estimate_win_chance([60, 60, 60, 60]), 0)
        self.assertEqual(estimate_win_chance([60, 60, 60, 1]), 25)
        self.assertEqual(estimate_win_chance([]), 0)
        self.assertEqual(estimate_win_chance([60, 60, 60]), 25)

    def test_choose_best_opponent_compares_level_sums(self):
        opponents = (
            RealOpponent(0, "Full", 3442, (60, 60, 60, 60), 0),
            RealOpponent(1, "Mixed", 3228, (60, 60, 50, 31), 16),
            RealOpponent(2, "Two", 3560, (60, 50), 54),
        )
        self.assertEqual(choose_best_opponent(opponents, 80, 240), opponents[2])
        self.assertIsNone(choose_best_opponent(opponents[:2], 80, 240))
        self.assertEqual(choose_best_opponent(opponents[:2], 90, 240), opponents[1])
        # The same opponent is too strong for a weaker team of ours.
        self.assertIsNone(choose_best_opponent(opponents, 80, 120))
        self.assertIsNone(choose_best_opponent((), 100))

    def test_unreadable_opponent_is_never_chosen(self):
        unknown = RealOpponent(0, "Unknown", None, (), 0)
        self.assertIsNone(choose_best_opponent((unknown,), 100, 240))

    def test_parser_rejects_a_row_with_any_unread_hero(self):
        text = [
            mark("Bobu", (398, 206, 511, 230)),
            mark("3,046 pts.", (397, 243, 486, 270)),
            mark("SAURON", (398, 334, 482, 355)),
            mark("3,480 pts.", (395, 373, 485, 398)),
        ]
        rows = (("05", None, None, None), ("60", "50", "", "60"), ("60", None, "60", None))
        opponents = parse_real_opponents(text, rows)
        self.assertEqual(opponents[0], RealOpponent(0, "Bobu", 3046, (5,), 98))
        self.assertEqual(opponents[1].levels, ())
        self.assertEqual(opponents[2].levels, ())
        self.assertEqual(parse_real_opponents(text, ((None,) * 4,) * 3), ())
        self.assertEqual(parse_real_opponents(text, (("71",), ("",), ("0",))), ())
        capped = parse_real_opponents(text, (("60", "61"), ("",), ("",)))
        self.assertEqual(capped[0].levels, (60, 60))


class RealOpponentLiveCaptureTests(unittest.TestCase):
    def setUp(self):
        server.set_lang("global_en")
        self.image = load("arena_real_opponents")

    def test_real_english_list_assets_and_templates(self):
        self.assertTrue(REAL_OPPONENT_CHECK.match_template(self.image))
        self.assertTrue(
            REAL_OPPONENT_CHECK.match_template(load("arena_real_after_victories"))
        )
        self.assertTrue(
            REAL_OPPONENT_CHECK.match_template(load("arena_real_selected"))
        )
        self.assertFalse(REAL_OPPONENT_CHECK.match_template(load("arena_npc_list")))
        for name in ("arena_real_opponents", "arena_npc_list"):
            self.assertTrue(REAL_OPPONENT_TAB.match_template(load(name)))
        self.assertFalse(REAL_OPPONENT_TAB.match_template(load("arena_real_prepare")))
        self.assertFalse(REAL_OPPONENT_CHECK.match_template(load("arena_weekly_skystone")))
        # Before selecting a row Challenge is gray; after selecting it turns green.
        self.assertTrue(CHALLENGE.match_template(self.image))
        self.assertFalse(CHALLENGE.match_color(self.image, threshold=30))
        selected = load("arena_real_selected")
        self.assertTrue(CHALLENGE.match_color(selected, threshold=30))

    def test_live_english_ocr_reads_levels_names_points_and_estimation(self):
        opponents = read_real_opponents(self.image, lang="en")
        self.assertEqual(len(opponents), 3)
        self.assertEqual(opponents[0].levels, (5,))
        self.assertEqual(opponents[1].levels, (60, 60, 60, 60))
        self.assertEqual(opponents[2].levels, (1, 5, 14, 5))
        self.assertEqual(opponents[0].points, 3046)
        self.assertEqual(opponents[1].points, 3442)
        self.assertEqual(opponents[2].points, 3607)
        self.assertEqual(opponents[0].win_chance, 98)
        self.assertEqual(opponents[1].win_chance, 0)
        self.assertEqual(opponents[2].win_chance, 90)
        self.assertEqual(choose_best_opponent(opponents, 80), opponents[0])

    def test_every_hero_level_is_read_from_live_lists(self):
        expected = {
            "refresh_free": [(60, 60, 60, 60), (60, 60, 50, 32), (60, 60, 60, 60)],
            "refresh_timer": [(60, 60, 60, 60), (60, 60, 50, 31), (60, 50, 43, 60)],
            "after_victories": [(40, 50, 60, 5), (60, 60, 60, 60), (50,)],
        }
        for name, levels in expected.items():
            opponents = read_real_opponents(load(f"arena_real_{name}"), lang="en")
            self.assertEqual([item.levels for item in opponents], levels, name)

    def test_own_team_levels_from_live_prepare_screens(self):
        for name in ("arena_real_prepare", "arena_real_prepare_full"):
            self.assertEqual(read_team_levels(load(name), lang="en"), (60,) * 4, name)

    def test_rating_and_own_team_cp_ocr_from_live_screenshots(self):
        self.assertEqual(read_arena_rating(self.image, lang="en"), 2986)
        self.assertEqual(
            read_arena_rating(load("arena_real_after_victories"), lang="en"), 3022
        )
        self.assertEqual(read_team_cp(load("arena_real_prepare"), lang="en"), 419393)
        self.assertEqual(parse_arena_rating("3,004/3,200"), 3004)
        self.assertIsNone(parse_arena_rating(""))

    def test_outcome_is_inferred_from_rating_change_only(self):
        self.assertEqual(infer_arena_outcome(2986, 3004), "win")
        self.assertEqual(infer_arena_outcome(3004, 2986), "loss")
        self.assertEqual(infer_arena_outcome(3004, 3004), "unknown")
        self.assertEqual(infer_arena_outcome(None, 3004), "unknown")
        self.assertEqual(infer_arena_outcome(3004, None), "unknown")


class RealOpponentStatsTests(unittest.TestCase):
    def setUp(self):
        server.set_lang("global_en")
        self.opponents = read_real_opponents(load("arena_real_opponents"), lang="en")

    def test_record_roundtrip_and_summary(self):
        weak, _, _ = self.opponents
        strong = RealOpponent(1, "Strong", 3442, (60, 60, 60, 60), 0)
        with tempfile.TemporaryDirectory() as temp_dir:
            self.assertEqual(load_records("en_dev", temp_dir), [])
            win = record_real_battle(
                "en_dev",
                weak,
                max_level_percent=80,
                own_team_cp=419393,
                rating_before=2986,
                rating_after=3004,
                stats_dir=temp_dir,
                now=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
            )
            self.assertEqual(win["outcome"], "win")
            self.assertEqual(win["rating_delta"], 18)
            self.assertEqual(win["levels"], [5])
            self.assertEqual(win["own_team_cp"], 419393)
            self.assertEqual(win["win_chance_estimate"], 98)
            self.assertEqual(
                win["timestamp"], "2026-12-15T12:00:00+00:00"
            )
            loss = record_real_battle(
                "en_dev",
                RealOpponent(2, "Level 50", 3600, (50,), 79),
                max_level_percent=80,
                own_team_cp=419393,
                rating_before=3004,
                rating_after=2986,
                stats_dir=temp_dir,
            )
            self.assertEqual(loss["outcome"], "loss")
            unknown = record_real_battle(
                "en_dev",
                strong,
                max_level_percent=80,
                own_team_cp=None,
                rating_before=None,
                rating_after=3004,
                stats_dir=temp_dir,
            )
            self.assertEqual(unknown["outcome"], "unknown")
            records = load_records("en_dev", temp_dir)
            self.assertEqual(len(records), 3)
            self.assertEqual(records[1]["outcome"], "loss")
            summary = summarize_records(records)
            self.assertEqual(summary["total"], 3)
            self.assertEqual(summary["wins"], 1)
            self.assertEqual(summary["losses"], 1)
            self.assertEqual(summary["unknown"], 1)
            self.assertEqual(summary["complete_outcomes"], 2)
            self.assertEqual(summary["observed_win_rate"], 50.0)
            self.assertEqual(summary["mean_predicted_win_chance"], 88.5)
            self.assertEqual(summary["brier_score"], 0.3123)
            self.assertEqual(summary["own_team_cp_known"], 2)
            text = format_summary("en_dev", summary, stats_path("en_dev", temp_dir))
            self.assertIn("побед: 1", text)
            self.assertIn("поражений: 1", text)
            self.assertIn("90–100%", text)
            buckets = {item["label"]: item for item in summary["chance_buckets"]}
            self.assertEqual(buckets["90–100"]["wins"], 1)
            self.assertEqual(buckets["70–79"]["losses"], 1)
        self.assertFalse(Path(temp_dir).exists())

    def test_combat_mixin_persists_result_with_before_and_after_rating(self):
        from unittest.mock import patch

        from tasks.arena.npc_combat import ArenaNpcCombatMixin

        task = object.__new__(ArenaNpcCombatMixin)
        task.config = SimpleNamespace(
            config_name="unit_stats",
            Arena_RealOpponentMaxLevelPercent=80,
        )
        weak = self.opponents[0]
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("tasks.arena.stats.DEFAULT_STATS_DIR", Path(temp_dir)):
                task._persist_real_battle_stats(
                    weak,
                    own_team_cp=419393,
                    rating_before=2986,
                    rating_after=3004,
                )
            records = load_records("unit_stats", temp_dir)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["outcome"], "win")
            self.assertEqual(records[0]["opponent_name"], weak.name)
            self.assertEqual(records[0]["rating_delta"], 18)


class RealOpponentRefreshTests(unittest.TestCase):
    """Only a free list refresh may ever be confirmed."""

    def setUp(self):
        server.set_lang("global_en")
        from tasks.arena.npc_combat import ArenaNpcCombatMixin

        clicked = self.clicked = []

        class Task(ArenaNpcCombatMixin):
            def __init__(self):
                self.device = SimpleNamespace(
                    image=None, click=lambda button: clicked.append(button.name)
                )

            def appear(self, button, interval=0):
                return bool(button.match_template(self.device.image))

            def appear_then_click(self, button, interval=0):
                if not self.appear(button):
                    return False
                self.device.click(button)
                return True

        self.task = Task()

    def show(self, name):
        self.task.device.image = load(f"arena_real_refresh_{name}")

    def test_refresh_starts_only_from_the_free_button(self):
        for name in ("timer", "confirm_paid", "confirm_free"):
            self.show(name)
            self.assertFalse(self.task._start_real_refresh(), name)
        self.assertEqual(self.clicked, [])
        self.show("free")
        self.assertTrue(self.task._start_real_refresh())
        self.assertEqual(self.clicked, ["REAL_REFRESH_FREE"])

    def test_refresh_is_limited_per_run(self):
        self.show("free")
        for _ in range(self.task.ARENA_REAL_REFRESH_LIMIT):
            self.assertTrue(self.task._start_real_refresh())
        self.assertFalse(self.task._start_real_refresh())

    def test_free_dialog_is_confirmed(self):
        self.show("free")
        self.task._start_real_refresh()
        self.show("confirm_free")
        self.assertEqual(self.task._handle_real_refresh(), "running")
        self.assertEqual(self.clicked[-1], "REAL_REFRESH_CONFIRM_FREE")
        self.show("timer")
        self.assertEqual(self.task._handle_real_refresh(), "running")
        settle = self.task._arena_real_refresh["settle"]
        settle.reached = lambda: True
        self.assertEqual(self.task._handle_real_refresh(), "done")

    def test_paid_dialog_is_cancelled(self):
        self.show("free")
        self.task._start_real_refresh()
        self.show("confirm_paid")
        self.assertEqual(self.task._handle_real_refresh(), "running")
        self.assertEqual(self.clicked, ["REAL_REFRESH_FREE"])
        self.task._arena_real_refresh["not_free"].reached = lambda: True
        self.assertEqual(self.task._handle_real_refresh(), "running")
        self.assertEqual(self.clicked, ["REAL_REFRESH_FREE", "REAL_REFRESH_CANCEL"])
        self.show("timer")
        self.task._handle_real_refresh()
        self.task._arena_real_refresh["settle"].reached = lambda: True
        self.assertEqual(self.task._handle_real_refresh(), "refused")

    def test_opponent_is_verified_against_our_team_before_start(self):
        from module.base.timer import Timer

        self.task.config = SimpleNamespace(Arena_RealOpponentMaxLevelPercent=80)
        self.task.device.image = load("arena_real_prepare_full")
        timer = Timer(6, count=6).clear()
        weak = RealOpponent(0, "Two", None, (60, 50), 54)
        strong = RealOpponent(1, "Millie", None, (60, 60, 50, 32), 16)
        self.assertEqual(self.task._verify_real_opponent(weak, timer), "fight")
        self.assertEqual(self.task._arena_real_own_sum, 240)
        self.assertEqual(self.task._verify_real_opponent(strong, timer), "back")
        self.assertEqual(self.task._verify_real_opponent(None, timer), "back")

    def test_unreadable_own_team_never_starts_a_fight(self):
        from unittest.mock import patch

        from module.base.timer import Timer

        self.task.config = SimpleNamespace(Arena_RealOpponentMaxLevelPercent=80)
        timer = Timer(6, count=6).clear()
        weak = RealOpponent(0, "Two", None, (60, 50), 54)
        with patch("tasks.arena.npc_combat.read_team_levels", return_value=()):
            self.assertEqual(self.task._verify_real_opponent(weak, timer), "wait")
            timer.reached = lambda: True
            self.assertEqual(self.task._verify_real_opponent(weak, timer), "back")
        self.assertEqual(self.task._arena_real_own_sum, 0)

    def test_npc_fallback_disables_real_mode(self):
        self.task.config = SimpleNamespace(Arena_OpponentType="Real")
        self.assertTrue(self.task._real_opponents_enabled())
        self.task._arena_real_fallback = True
        self.assertFalse(self.task._real_opponents_enabled())


class RealOpponentConfigTests(unittest.TestCase):
    def test_new_arena_options_and_hidden_relationships(self):
        arguments = json.loads(
            (ROOT / "module/config/argument/args.json").read_text(encoding="utf-8")
        )["Arena"]["Arena"]
        self.assertEqual(arguments["OpponentType"]["value"], "NPC")
        self.assertEqual(arguments["OpponentType"]["option"], ["NPC", "Real"])
        self.assertEqual(arguments["RealOpponentMaxLevelPercent"]["value"], 80)
        template = json.loads(
            (ROOT / "config/template.json").read_text(encoding="utf-8")
        )["Arena"]["Arena"]
        self.assertEqual(template["OpponentType"], "NPC")
        self.assertEqual(template["RealOpponentMaxLevelPercent"], 80)
        self.assertEqual(GeneratedConfig.Arena_OpponentType, "NPC")
        self.assertEqual(GeneratedConfig.Arena_RealOpponentMaxLevelPercent, 80)

        updater = ConfigUpdater()
        data = {"Arena": {"Arena": {"NPCCombat": True, "OpponentType": "NPC"}}}
        hidden = updater.get_hidden_args(data)
        self.assertIn("Arena.Arena.RealOpponentMaxLevelPercent", hidden)
        self.assertNotIn("Arena.Arena.OpponentType", hidden)
        data["Arena"]["Arena"]["OpponentType"] = "Real"
        hidden = updater.get_hidden_args(data)
        self.assertNotIn("Arena.Arena.OpponentType", hidden)
        self.assertNotIn("Arena.Arena.RealOpponentMaxLevelPercent", hidden)
        data["Arena"]["Arena"]["NPCCombat"] = False
        hidden = updater.get_hidden_args(data)
        self.assertIn("Arena.Arena.OpponentType", hidden)
        self.assertIn("Arena.Arena.RealOpponentMaxLevelPercent", hidden)

    def test_config_localization_has_real_labels_for_new_options(self):
        for language in ("zh-CN", "zh-TW", "en-US", "ja-JP", "es-ES", "ru-RU"):
            words = json.loads(
                (ROOT / "module/config/i18n" / f"{language}.json").read_text(
                    encoding="utf-8"
                )
            )["Arena"]
            self.assertTrue(words["OpponentType"]["name"], language)
            self.assertTrue(words["OpponentType"]["NPC"], language)
            self.assertTrue(words["OpponentType"]["Real"], language)
            self.assertTrue(words["RealOpponentMaxLevelPercent"]["name"], language)
            self.assertTrue(words["RealOpponentMaxLevelPercent"]["70"], language)


if __name__ == "__main__":
    unittest.main()
