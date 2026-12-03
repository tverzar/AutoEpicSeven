"""The Russian interface must stay in step with the English one."""

import json
import unittest
from pathlib import Path

from module.config.utils import LANGUAGES

I18N = Path(__file__).resolve().parents[2] / 'module' / 'config' / 'i18n'


def keys(tree, prefix=()):
    for key, value in tree.items():
        if isinstance(value, dict):
            yield from keys(value, prefix + (key,))
        else:
            yield prefix + (key,)


def load(name):
    return json.loads((I18N / f'{name}.json').read_text(encoding='utf-8'))


class RussianInterfaceTests(unittest.TestCase):
    def test_russian_is_a_selectable_language(self):
        self.assertIn('ru-RU', LANGUAGES)

    def test_russian_has_exactly_the_english_keys(self):
        self.assertEqual(set(keys(load('ru-RU'))), set(keys(load('en-US'))))

    def test_russian_is_translated(self):
        ru, en = load('ru-RU'), load('en-US')
        self.assertEqual(ru['Menu']['Daily']['name'], 'Ежедневные')
        translated = sum(1 for k in keys(en)
                         if self.get(ru, k) != self.get(en, k) and self.get(en, k))
        self.assertGreater(translated, 600)

    def test_placeholders_survive_translation(self):
        ru = load('ru-RU')
        self.assertIn('{time}', ru['Gui']['Dashboard']['MinutesAgo'])
        self.assertIn('{0}', ru['Gui']['Text']['InvalidFeedBack'])

    @staticmethod
    def get(tree, path):
        for key in path:
            tree = tree[key]
        return tree


if __name__ == '__main__':
    unittest.main()
