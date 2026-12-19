"""Coupon redemption on the English client."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock

import cv2

from module.config import server

import tasks.base.page  # noqa: F401,E402  (page graph is built at import under the default language)

server.set_lang('global_en')

from tasks.redeem_code.assets import assets_redeem_code as A  # noqa: E402
from tasks.redeem_code.coupon_en import (  # noqa: E402
    CouponRedeemMixin,
    classify_coupon_reply,
    parse_coupon_codes,
)

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'global_en'


def load(name):
    return cv2.cvtColor(cv2.imread(str(FIXTURES / f'coupon_{name}.png')), cv2.COLOR_BGR2RGB)


class CouponTests(unittest.TestCase):
    def setUp(self):
        server.set_lang('global_en')
        self.task = CouponRedeemMixin()
        self.task.task_config = MagicMock()
        self.task.task_config.read_receipt.return_value = {'DONE': {'status': 'success'}}
        self.task.device = MagicMock()
        self.task.ui_goto = MagicMock()
        self.task._open_coupon_form = MagicMock(return_value=True)
        self.task._close_coupon_windows = MagicMock(return_value=True)
        self.task._announced_codes = MagicMock(return_value=())

    def test_templates_match_their_screens(self):
        for button, shown, absent in (
            (A.COUPON_MENU_NOTICES, 'menu', 'reply'),
            (A.COUPON_NOTICES_HEADER, 'notices', 'menu'),
            (A.COUPON_BANNER, 'notices', 'menu'),
            (A.COUPON_WEB_CLOSE, 'reply', 'notices'),
        ):
            with self.subTest(asset=button.name):
                self.assertTrue(button.match_template_luma(load(shown), similarity=0.85))
                self.assertFalse(button.match_template_luma(load(absent), similarity=0.85))

    def test_parse_codes(self):
        self.assertEqual(('AB_1', 'C-2', 'D3'), parse_coupon_codes('AB_1, C-2\nD3 AB_1 ??'))
        self.assertEqual((), parse_coupon_codes(None))

    def test_classify_replies(self):
        for text, status in (
            ('The coupon has been redeemed.', 'success'),
            ('You cannot register any more coupons.', 'already_redeemed'),
            ('Invalid coupon code.\nCheck the code and try again.', 'not_found'),
            ('A temporary error occurred.', None),
        ):
            with self.subTest(text=text):
                self.assertEqual(status, classify_coupon_reply(text))

    def test_only_unprocessed_codes_are_submitted(self):
        self.task.task_config.RedeemCode.Codes = 'DONE NEW'
        self.task._submit_coupon = MagicMock(return_value='The coupon has been redeemed.')
        self.assertTrue(self.task._run_global_en())
        self.task._submit_coupon.assert_called_once_with('NEW')
        args = self.task.task_config.write_receipt.call_args.args
        self.assertEqual(('NEW',), args[2])
        self.assertEqual('success', args[3]['status'])

    def test_announced_codes_are_added_once(self):
        self.task.task_config.RedeemCode.Codes = 'MINE ANN'
        self.task._announced_codes = MagicMock(return_value=('ANN', 'DONE', 'FRESH'))
        self.task._submit_coupon = MagicMock(return_value='The coupon has been redeemed.')
        self.assertTrue(self.task._run_global_en())
        self.assertEqual(['MINE', 'ANN', 'FRESH'], [c.args[0] for c in self.task._submit_coupon.call_args_list])

    def test_announced_codes_follow_the_setting(self):
        from unittest.mock import patch
        row = MagicMock(server='OVERSEA', code='ANN')
        cn = MagicMock(server='CN', code='CNONLY')
        with patch('module.game_info.coupon_feed.refresh'), \
                patch('module.game_info.redeem_codes.load_redeem_codes', return_value=(row, cn)):
            task = CouponRedeemMixin()
            task.task_config = MagicMock()
            task.task_config.RedeemCode.UseAnnouncedCodes = True
            self.assertEqual(('ANN',), task._announced_codes())
            task.task_config.RedeemCode.UseAnnouncedCodes = False
            self.assertEqual((), task._announced_codes())

    def test_a_submitted_code_is_shown_as_redeemed(self):
        from module.game_info.redeem_codes import RedeemCode
        from datetime import datetime
        code = RedeemCode('ANN', 'OVERSEA', datetime(2030, 1, 1))
        self.assertTrue(code.is_redeemed({'ANN': {'status': 'success'}}))
        self.assertTrue(code.is_redeemed({'ANN': {'status': 'already_redeemed'}}))
        self.assertFalse(code.is_redeemed({'ANN': {'status': 'success', 'oversea_checked': False}}))
        self.assertFalse(code.is_redeemed({}))

    def test_nothing_pending_does_not_touch_the_game(self):
        self.task.task_config.RedeemCode.Codes = 'DONE'
        self.assertTrue(self.task._run_global_en())
        self.task.ui_goto.assert_not_called()

    def test_unknown_reply_is_not_recorded(self):
        self.task.task_config.RedeemCode.Codes = 'NEW'
        self.task._submit_coupon = MagicMock(return_value='A temporary error occurred.')
        self.task._run_global_en()
        self.task.task_config.write_receipt.assert_not_called()

    def test_missing_reply_stops_the_run(self):
        self.task.task_config.RedeemCode.Codes = 'ONE TWO'
        self.task._submit_coupon = MagicMock(return_value=None)
        self.assertFalse(self.task._run_global_en())
        self.task._submit_coupon.assert_called_once_with('ONE')
        self.task.task_config.task_delay.assert_called_once_with(success=False)


if __name__ == '__main__':
    unittest.main()
