"""Тесты локализации: полнота словарей, подстановки, переключение языка."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.localization.languages import LANGUAGE_CODES, LANGUAGE_ORDER, LANGUAGES, normalize_code
from data.localization.localization import TRANSLATIONS
from data.localization.manager import LocalizationManager


class DictionaryTests(unittest.TestCase):
    def test_all_languages_share_keys(self):
        base = set(TRANSLATIONS["ru"])
        for code in LANGUAGE_CODES:
            with self.subTest(language=code):
                self.assertEqual(set(TRANSLATIONS[code]), base)

    def test_no_empty_values(self):
        for code in LANGUAGE_CODES:
            for key, value in TRANSLATIONS[code].items():
                with self.subTest(language=code, key=key):
                    self.assertTrue(value.strip())

    def test_every_language_has_metadata(self):
        for code in LANGUAGE_ORDER:
            self.assertIn(code, LANGUAGES)
            info = LANGUAGES[code]
            self.assertTrue(info["native"])
            self.assertTrue(info["english"])
            self.assertTrue(info["flag"].endswith(".png"))

    def test_placeholders_match(self):
        """Одинаковые подстановки во всех переводах ключа."""
        import re

        pattern = re.compile(r"\{(\w+)\}")
        base = TRANSLATIONS["ru"]
        for key, value in base.items():
            expected = set(pattern.findall(value))
            for code in LANGUAGE_CODES:
                actual = set(pattern.findall(TRANSLATIONS[code][key]))
                with self.subTest(language=code, key=key):
                    self.assertEqual(actual, expected, f"placeholders differ for {key}")


class ManagerTests(unittest.TestCase):
    def test_translate(self):
        manager = LocalizationManager("ru")
        self.assertEqual(manager.t("menu.play"), "Играть")
        manager.set_language("en")
        self.assertEqual(manager.t("menu.play"), "Play")

    def test_placeholder_substitution(self):
        manager = LocalizationManager("en")
        self.assertEqual(manager.t("game.level", name="Heart"), "Level: Heart")

    def test_unknown_key_returns_key(self):
        manager = LocalizationManager("ru")
        self.assertEqual(manager.t("no.such.key"), "no.such.key")

    def test_unknown_language_falls_back(self):
        manager = LocalizationManager("zz")
        self.assertEqual(manager.language, "ru")
        manager.set_language("de")
        self.assertEqual(manager.t("menu.play"), "Spielen")

    def test_observers(self):
        manager = LocalizationManager("ru")
        seen = []
        manager.add_observer(seen.append)
        self.assertTrue(manager.set_language("fr"))
        self.assertEqual(seen, ["fr"])
        self.assertFalse(manager.set_language("fr"))

    def test_broken_observer_does_not_break_switch(self):
        manager = LocalizationManager("ru")
        seen = []

        def broken(_code):
            raise RuntimeError("boom")

        manager.add_observer(broken)
        manager.add_observer(seen.append)
        self.assertTrue(manager.set_language("en"))
        self.assertEqual(seen, ["en"])

    def test_normalize(self):
        self.assertEqual(normalize_code("ru-RU"), "ru")
        self.assertEqual(normalize_code("EN"), "en")
        self.assertEqual(normalize_code("xx"), "ru")
        self.assertEqual(normalize_code(""), "ru")


class LevelTitleTests(unittest.TestCase):
    def test_all_level_titles_translated(self):
        keys = [key for key in TRANSLATIONS["ru"] if key.startswith("level.")]
        self.assertGreaterEqual(len(keys), 12)
        for code in LANGUAGE_CODES:
            for key in keys:
                self.assertIn(key, TRANSLATIONS[code])


if __name__ == "__main__":
    unittest.main()
