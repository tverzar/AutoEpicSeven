"""Reputation page recognition: works from icons, so it is language independent."""

import unittest
from pathlib import Path

import cv2

from module.config import server

import tasks.base.page  # noqa: F401,E402  (page graph is built at import under the default language)

from tasks.base.assets.assets_base_page import MENU_GOTO_REPUTATION  # noqa: E402
from tasks.reputation.assets.assets_reputation import RECEIVE_ALL, REPUTATION_CHECK  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'global_en'


def load(name):
    return cv2.cvtColor(cv2.imread(str(FIXTURES / f'{name}.png')), cv2.COLOR_BGR2RGB)


class ReputationTests(unittest.TestCase):
    def test_menu_entry_and_page_check(self):
        for lang in ('global_en', 'global_cn', 'cn'):
            server.set_lang(lang)
            self.assertTrue(MENU_GOTO_REPUTATION.match_template(load('menu_with_reputation')), lang)
            self.assertTrue(REPUTATION_CHECK.match_template(load('reputation_receivable')), lang)
        server.set_lang('global_en')
        self.assertFalse(REPUTATION_CHECK.match_template(load('mailbox')))
        self.assertFalse(MENU_GOTO_REPUTATION.match_template(load('mailbox')))

    def test_receive_all_is_bright_only_when_something_can_be_claimed(self):
        server.set_lang('global_en')
        ready, empty = load('reputation_receivable'), load('reputation_nothing_to_claim')
        self.assertTrue(RECEIVE_ALL.match_template(ready) and RECEIVE_ALL.match_color(ready, threshold=25))
        self.assertTrue(RECEIVE_ALL.match_template(empty))
        self.assertFalse(RECEIVE_ALL.match_color(empty, threshold=25))


if __name__ == '__main__':
    unittest.main()
