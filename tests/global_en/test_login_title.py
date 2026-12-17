import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2

from module.config import server
from tasks.base.ui import UI


class EnglishLoginTitleTests(unittest.TestCase):
    def test_title_is_tappable_only_without_a_dialog(self):
        cases = {
            'login_title': True,
            'login_error': False,
            'network_failed_server': False,
            'network_disconnect': False,
            'lobby_no_ui': False,
        }
        previous = server.lang
        server.set_lang('global_en')
        try:
            for name, expected in cases.items():
                ui = object.__new__(UI)
                image = cv2.cvtColor(cv2.imread(f'tests/fixtures/global_en/{name}.png'), cv2.COLOR_BGR2RGB)
                ui.device = SimpleNamespace(image=image, stuck_record_add=lambda *_: None)
                ui.config = SimpleNamespace(Emulator_PackageName='com.stove.epic7.google')
                ui.interval_timer = {}
                with self.subTest(name=name), patch.object(server, 'is_oversea_server', return_value=True), \
                        patch.object(server, 'is_cn_server', return_value=False):
                    self.assertEqual(bool(ui.is_in_login_confirm(use_luma=False)), expected)
        finally:
            server.set_lang(previous)


if __name__ == '__main__':
    unittest.main()
