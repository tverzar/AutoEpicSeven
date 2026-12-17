import unittest

import cv2

from module.config import server
from tasks.base.assets.assets_base_popup import NETWORK_ERROR_ABNORMAL, NETWORK_ERROR_DISCONNECT


class EnglishNetworkPopupTests(unittest.TestCase):
    def test_popups_are_classified(self):
        cases = {
            'network_error': (True, False),
            'network_failed_server': (True, False),
            'network_disconnect': (False, True),
            'network_disconnect_timeout': (False, True),
            'date_changed': (False, True),
            'episode_story_clear': (False, False),
        }
        previous = server.lang
        server.set_lang('global_en')
        try:
            for name, expected in cases.items():
                image = cv2.cvtColor(cv2.imread(f'tests/fixtures/global_en/{name}.png'), cv2.COLOR_BGR2RGB)
                with self.subTest(name=name):
                    actual = tuple(bool(b.match_template(image)) for b in (NETWORK_ERROR_ABNORMAL, NETWORK_ERROR_DISCONNECT))
                    self.assertEqual(actual, expected)
        finally:
            server.set_lang(previous)


if __name__ == '__main__':
    unittest.main()
