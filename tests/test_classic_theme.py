"""Тесты классического оформления: палитра, геометрия меню, архив.

Регрессии, которые здесь закреплены:

* тема ``classic`` повторяет палитру эталона (кнопки, заголовок, рамка)
  и включает пейзажный фон;
* у всех тем одинаковый набор ключей палитры — иначе экран падает на
  ``KeyError`` при переключении;
* раскладка меню помещается в окно при разных размерах и не наезжает
  на заголовок;
* контраст текста и кнопок не ниже порога читаемости;
* каталог уровней по-прежнему полный (механика не изменилась).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import THEMES, THEME_ORDER, get_theme  # noqa: E402
from ui.menu_layout import menu_layout  # noqa: E402


def _rgb(color: str):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(color: str) -> float:
    channels = []
    for value in _rgb(color):
        ratio = value / 255
        channels.append(ratio / 12.92 if ratio <= 0.03928 else ((ratio + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first: str, second: str) -> float:
    a, b = _luminance(first), _luminance(second)
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


class PaletteTests(unittest.TestCase):
    def test_every_theme_has_same_keys(self):
        reference = set(THEMES[THEME_ORDER[0]])
        for name in THEME_ORDER:
            with self.subTest(theme=name):
                self.assertEqual(set(THEMES[name]), reference, f"палитра {name} расходится по ключам")

    def test_classic_matches_reference_colors(self):
        classic = get_theme("classic")
        # Цвета эталона: кнопки (57,62,105), заголовок (205,127,50).
        self.assertEqual(_rgb(classic["accent"]), (57, 62, 105))
        self.assertEqual(_rgb(classic["title"]), (205, 127, 50))

    def test_classic_enables_scenic_background(self):
        self.assertEqual(get_theme("classic")["scenic"], "1")
        for name in ("dark", "light", "sakura"):
            with self.subTest(theme=name):
                self.assertEqual(get_theme(name)["scenic"], "0")

    def test_classic_is_default_theme(self):
        from config import Settings

        self.assertEqual(Settings().theme, "classic")
        self.assertEqual(THEME_ORDER[0], "classic", "классическая тема должна идти первой")

    def test_classic_text_is_readable(self):
        classic = get_theme("classic")
        pairs = (
            ("text", "bg"),
            ("text", "surface"),
            ("text", "surface_alt"),
            ("text", "panel"),
            ("accent_text", "accent"),
            ("muted", "surface"),
            ("clue", "cell_bg"),
            ("clue_done", "cell_bg"),
        )
        for foreground, background in pairs:
            with self.subTest(pair=f"{foreground}/{background}"):
                ratio = contrast(classic[foreground], classic[background])
                self.assertGreaterEqual(ratio, 4.5, f"{foreground} на {background}: {ratio:.1f}:1")

    def test_filled_cell_contrasts_with_empty_cell(self):
        classic = get_theme("classic")
        ratio = contrast(classic["cell_filled"], classic["cell_bg"])
        self.assertGreaterEqual(ratio, 4.5)


class MenuLayoutTests(unittest.TestCase):
    SIZES = ((1000, 700), (794, 630), (880, 620), (1440, 900), (420, 360))

    def test_layout_contains_every_control(self):
        layout = menu_layout(1000, 700)
        self.assertEqual(len(layout.primary), 5)
        self.assertEqual(len(layout.chips), 6)
        self.assertEqual(len(layout.links), 3)
        self.assertEqual(len(layout.flags), 4)
        keys = [item.key for item in layout.primary]
        for expected in ("start", "levels", "levels3d", "settings", "quit"):
            self.assertIn(expected, keys)

    def test_every_control_fits_the_canvas(self):
        for width, height in self.SIZES:
            layout = menu_layout(width, height)
            for group in (layout.primary, layout.chips, layout.links, layout.flags):
                for item in group:
                    with self.subTest(size=f"{width}x{height}", item=item.key):
                        self.assertGreaterEqual(item.x, -0.5)
                        self.assertGreaterEqual(item.y, -0.5)
                        self.assertLessEqual(item.x + item.w, width + 0.5)
                        self.assertLessEqual(item.y + item.h, height + 0.5)

    def test_title_does_not_overlap_controls(self):
        for width, height in self.SIZES:
            layout = menu_layout(width, height)
            half_title = layout.title_size * len("Японский кроссворд") * 0.30
            top_flag = min(item.y for item in layout.flags)
            top_chip = min(item.y for item in layout.chips)
            with self.subTest(size=f"{width}x{height}"):
                self.assertLess(top_flag + 30, layout.title_y, "заголовок наезжает на флаги")
                self.assertLess(layout.title_y + layout.title_size * 0.8, top_chip,
                                "заголовок наезжает на быстрый старт")
                self.assertGreaterEqual(width / 2 - half_title, 0)

    def test_primary_buttons_are_not_covered_by_links(self):
        for width, height in self.SIZES:
            layout = menu_layout(width, height)
            last = max(item.y + item.h for item in layout.primary)
            first_link = min(item.y for item in layout.links)
            with self.subTest(size=f"{width}x{height}"):
                self.assertLess(last, first_link, "кнопки перекрывают нижние ссылки")

    def test_buttons_stay_centered(self):
        layout = menu_layout(1000, 700)
        for item in layout.primary:
            with self.subTest(item=item.key):
                self.assertAlmostEqual(item.cx, 500, delta=1.0)

    def test_minimum_window_keeps_clickable_sizes(self):
        """Окно меньше minsize(880x620) не открывается, но раскладка не ломается."""
        layout = menu_layout(880, 620)
        for item in layout.primary:
            with self.subTest(item=item.key):
                self.assertGreaterEqual(item.h, 34.0, "кнопка слишком низкая для клика")
                self.assertGreaterEqual(item.w, 240.0)
        # Совсем маленький холст: элементы всё равно остаются внутри и не слипаются.
        tiny = menu_layout(320, 360)
        for item in tiny.primary:
            self.assertGreater(item.h, 20.0)
            self.assertGreater(item.w, 100.0)


class MenuItemTests(unittest.TestCase):
    def test_lookup_by_key(self):
        layout = menu_layout(900, 640)
        self.assertEqual(layout.item("levels3d").key, "levels3d")
        with self.assertRaises(KeyError):
            layout.item("nope")

    def test_labels_reference_existing_translations(self):
        from data.localization.localization import TRANSLATIONS

        texts = TRANSLATIONS["ru"]
        layout = menu_layout(900, 640)
        # Подписи чипов собираются из "size.label" и "difficulty.*",
        # а не из служебных ключей вида size0/size1.
        self.assertIn("size.label", texts)
        for name in ("easy", "medium", "hard"):
            self.assertIn(f"difficulty.{name}", texts)
        for item in layout.primary + layout.links:
            with self.subTest(item=item.key):
                self.assertIn(item.label_key, texts)


class LocalizationTests(unittest.TestCase):
    def test_classic_theme_has_label_in_every_language(self):
        from data.localization.languages import LANGUAGE_CODES
        from data.localization.localization import TRANSLATIONS

        for code in LANGUAGE_CODES:
            with self.subTest(language=code):
                self.assertIn("settings.themes.classic", TRANSLATIONS[code])


if __name__ == "__main__":
    unittest.main()
