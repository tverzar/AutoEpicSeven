import unittest

import cv2

from module.config import server
from tasks.base.assets.assets_base_page import LOBBY_BACKGROUND


class LobbyBackgroundTests(unittest.TestCase):
    def test_hidden_lobby_after_december_update(self):
        cases = {
            'lobby_hidden_dec17': True,
            'lobby_no_ui': True,
            'login_title': False,
            'network_disconnect': False,
            'episode_chapter_two_lines': False,
        }
        previous = server.lang
        server.set_lang('global_en')
        try:
            for name, expected in cases.items():
                image = cv2.cvtColor(cv2.imread(f'tests/fixtures/global_en/{name}.png'), cv2.COLOR_BGR2RGB)
                with self.subTest(name=name):
                    self.assertEqual(bool(LOBBY_BACKGROUND.match_template(image, similarity=0.9)), expected)
        finally:
            server.set_lang(previous)


if __name__ == '__main__':
    unittest.main()
