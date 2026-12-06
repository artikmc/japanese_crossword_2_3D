"""Подпись автора «© Artik_MC» внизу главного меню — ссылка на boosty.

Что проверяется:

* адрес ссылки и ключ подписи заданы в одном месте (``ui.menu_layout``)
  и подпись присутствует во всех четырёх языках;
* элемент ``credits`` есть в раскладке, помещается в окно при разных
  размерах и не наезжает на строку «Открыто N из M»;
* попадание мышью расширено по вертикали — по тонкой строке внизу
  трудно попасть;
* клик по подписи открывает браузер (``webbrowser.open``), клик мимо —
  нет; нажатие без отпускания над подписью не открывает страницу;
* если браузер не открылся, адрес копируется в буфер и показывается
  тостом, а игра продолжает работать;
* подпись читается на фоне каждой темы.

Тесты интерфейса идут через заглушку ``tests/tk_stub``: настоящего Tk
в песочнице нет, а проверяется логика и раскладка, не отрисовка.
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import tk_stub  # noqa: E402

tk_stub.install()

from config import THEMES  # noqa: E402
from data.localization.localization import TRANSLATIONS  # noqa: E402
from ui.menu_layout import (  # noqa: E402
    AUTHOR_LABEL_KEY,
    AUTHOR_URL,
    credits_color,
    menu_layout,
)

SIZES = ((1080, 720), (794, 630), (880, 620), (1400, 900), (420, 360), (320, 360))


def event(x: float, y: float) -> types.SimpleNamespace:
    """Событие мыши: обработчикам меню нужны только координаты."""
    return types.SimpleNamespace(x=x, y=y, widget=None)


def _luminance(color: str) -> float:
    color = color.lstrip("#")
    channels = []
    for index in (0, 2, 4):
        value = int(color[index:index + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first: str, second: str) -> float:
    a, b = _luminance(first), _luminance(second)
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


class AuthorLinkDataTests(unittest.TestCase):
    def test_url_points_to_author_page(self):
        self.assertEqual(AUTHOR_URL, "https://boosty.to/artik_mc")

    def test_label_key_exists_in_every_language(self):
        for language, texts in TRANSLATIONS.items():
            with self.subTest(language=language):
                self.assertIn(AUTHOR_LABEL_KEY, texts)
                self.assertEqual(texts[AUTHOR_LABEL_KEY], "© Artik_MC")


class CreditsLayoutTests(unittest.TestCase):
    def test_credits_element_exists(self):
        layout = menu_layout(1080, 720)
        self.assertIsNotNone(layout.credits)
        self.assertEqual(layout.credits.key, "credits")
        self.assertEqual(layout.credits.kind, "credits")
        self.assertEqual(layout.credits.label_key, AUTHOR_LABEL_KEY)

    def test_credits_is_reachable_by_key(self):
        layout = menu_layout(900, 640)
        self.assertIs(layout.item("credits"), layout.credits)

    def test_credits_fits_the_canvas(self):
        for width, height in SIZES:
            layout = menu_layout(width, height)
            item = layout.credits
            with self.subTest(size=f"{width}x{height}"):
                self.assertGreaterEqual(item.x, 0)
                self.assertGreaterEqual(item.y, 0)
                self.assertLessEqual(item.x + item.w, width + 0.5)
                self.assertLessEqual(item.y + item.h, height + 0.5)

    def test_credits_is_centered(self):
        for width, height in SIZES:
            with self.subTest(size=f"{width}x{height}"):
                self.assertAlmostEqual(menu_layout(width, height).credits.cx, width / 2, delta=1.0)

    def test_credits_does_not_touch_progress_line(self):
        """Подпись не наезжает на строку «Открыто N из M»."""
        for width, height in SIZES:
            layout = menu_layout(width, height)
            with self.subTest(size=f"{width}x{height}"):
                self.assertGreater(
                    layout.credits.y, layout.progress_y,
                    "подпись автора наезжает на строку прогресса",
                )

    def test_credits_below_links(self):
        for width, height in SIZES:
            layout = menu_layout(width, height)
            lowest_link = max(item.y + item.h for item in layout.links)
            with self.subTest(size=f"{width}x{height}"):
                self.assertGreaterEqual(layout.credits.y, lowest_link)

    def test_credits_stays_height_clickable(self):
        """Высота зоны не меньше 18 px: иначе в подпись трудно попасть."""
        for width, height in SIZES:
            with self.subTest(size=f"{width}x{height}"):
                self.assertGreaterEqual(menu_layout(width, height).credits.h, 18.0)


class CreditsColorTests(unittest.TestCase):
    """Подпись должна читаться на фоне каждой темы.

    Цвет берётся из ``credits_color`` — той же функции, которой рисует
    экран. Если поменять коэффициенты в ней, тест увидит изменение;
    собственная копия формулы этого не даёт.
    """

    # Фон, на котором реально стоит подпись: для classic это тёмный низ
    # пейзажа (замерен по макету docs/menu_preview.png), для остальных — bg темы.
    SCENIC_BACKDROP = "#092435"

    def _background(self, theme_name: str) -> str:
        theme = THEMES[theme_name]
        if str(theme.get("scenic", "0")) == "1":
            return self.SCENIC_BACKDROP
        return theme["bg"]

    def test_calm_color_is_readable_in_every_theme(self):
        for name in ("classic", "light", "dark", "sakura"):
            color = credits_color(THEMES[name])
            background = self._background(name)
            with self.subTest(theme=name, color=color):
                self.assertGreaterEqual(
                    contrast(color, background), 4.5,
                    f"{name}: подпись {color} на {background} читается плохо",
                )

    def test_hover_color_is_readable_in_every_theme(self):
        for name in ("classic", "light", "dark", "sakura"):
            color = credits_color(THEMES[name], active=True)
            background = self._background(name)
            with self.subTest(theme=name, color=color):
                self.assertGreaterEqual(contrast(color, background), 4.5)

    def test_hover_differs_from_calm(self):
        """Наведение меняет цвет: иначе ссылка не выглядит кликабельной."""
        for name in ("classic", "light", "dark", "sakura"):
            with self.subTest(theme=name):
                self.assertNotEqual(
                    credits_color(THEMES[name]), credits_color(THEMES[name], active=True),
                )

    def test_plain_gold_would_be_too_dim_on_light_theme(self):
        """Обоснование смешивания: чистый золотой на светлом фоне не проходит."""
        theme = THEMES["light"]
        self.assertLess(contrast(theme["title"], theme["bg"]), 4.5)


class _FakeMenu:
    """Минимальное окружение MainMenu: canvas-заглушка и app-заглушка."""

    def __init__(self) -> None:
        self.canvas = types.SimpleNamespace(
            configure=lambda **kwargs: None,
        )
        self.app = types.SimpleNamespace(
            play=lambda name: True,
            show_toast=lambda text: None,
        )


class CreditsWiringTests(unittest.TestCase):
    """Подпись должна быть подключена к событиям холста, а не только существовать.

    Без этой проверки удаление ``bind("<ButtonRelease-1>")`` оставляет все
    тесты зелёными: они зовут обработчик напрямую, а в жизни его никто
    не вызовет — клик перестаёт работать, и это не видно.
    """

    @classmethod
    def setUpClass(cls):
        from ui.app import App

        try:
            cls.app = App()
        except Exception as error:
            raise unittest.SkipTest(f"Нет графической среды: {error}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.show_menu()
        self.menu = self.app.main_menu

    def test_canvas_binds_release_to_handler(self):
        self.assertIn("<ButtonRelease-1>", self.menu.canvas.bindings)
        self.assertEqual(
            self.menu.canvas.bindings["<ButtonRelease-1>"], self.menu._on_release,
        )

    def test_canvas_binds_motion_and_click(self):
        self.assertIn("<Motion>", self.menu.canvas.bindings)
        self.assertIn("<Button-1>", self.menu.canvas.bindings)

    def test_release_through_binding_opens_page(self):
        """Полный путь через событие холста, а не прямой вызов метода."""
        item = self.menu._layout.credits
        with mock.patch("webbrowser.open", return_value=True) as opened:
            self.assertTrue(self.menu.canvas.fire("<Button-1>", event(item.cx, item.cy)))
            self.assertTrue(self.menu.canvas.fire("<ButtonRelease-1>", event(item.cx, item.cy)))
        opened.assert_called_once_with(AUTHOR_URL)


class CreditsClickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui.app import App

        try:
            cls.app = App()
        except Exception as error:
            raise unittest.SkipTest(f"Нет графической среды: {error}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.show_menu()
        self.menu = self.app.main_menu
        self.item = self.menu._layout.credits

    # ------------------------------------------------------------- попадание
    def test_hit_inside_credits(self):
        self.assertTrue(self.menu._hit_credits(self.item.cx, self.item.cy))

    def test_hit_has_vertical_padding(self):
        """Выше и ниже текста на несколько пикселей — всё ещё попадание."""
        self.assertTrue(self.menu._hit_credits(self.item.cx, self.item.y - 3))
        self.assertTrue(self.menu._hit_credits(self.item.cx, self.item.y + self.item.h + 3))

    def test_hit_far_above_credits(self):
        self.assertFalse(self.menu._hit_credits(self.item.cx, self.item.y - 40))

    def test_hit_outside_horizontally(self):
        self.assertFalse(self.menu._hit_credits(self.item.x - 60, self.item.cy))

    def test_credits_is_not_in_regular_hit_groups(self):
        """Обычный _hit по подписи ничего не возвращает: у неё своя зона."""
        self.assertIsNone(self.menu._hit(self.item.cx, self.item.cy))

    # ---------------------------------------------------------------- клик
    def test_click_opens_author_page(self):
        with mock.patch("webbrowser.open", return_value=True) as opened:
            self.menu._on_click(event(self.item.cx, self.item.cy))
            self.menu._on_release(event(self.item.cx, self.item.cy))
        opened.assert_called_once_with(AUTHOR_URL)

    def test_release_outside_does_not_open(self):
        with mock.patch("webbrowser.open", return_value=True) as opened:
            self.menu._on_click(event(self.item.cx, self.item.cy))
            self.menu._on_release(event(self.item.cx, self.item.y - 120))
        opened.assert_not_called()

    def test_release_without_press_does_not_open(self):
        """Отпускание без нажатия на подписи не открывает страницу."""
        with mock.patch("webbrowser.open", return_value=True) as opened:
            self.menu._on_release(event(self.item.cx, self.item.cy))
        opened.assert_not_called()

    def test_click_does_not_trigger_other_actions(self):
        """Клик по подписи не запускает игру и не открывает уровни."""
        called = []
        self.app.start_level = lambda *a, **k: called.append("start")
        self.app.show_levels = lambda *a, **k: called.append("levels")
        with mock.patch("webbrowser.open", return_value=True):
            self.menu._on_click(event(self.item.cx, self.item.cy))
            self.menu._on_release(event(self.item.cx, self.item.cy))
        self.assertEqual(called, [])

    # ------------------------------------------------------------ деградация
    def test_failed_open_copies_link_and_shows_toast(self):
        """Браузера нет — адрес в буфере и в тосте, игра жива."""
        toasts = []
        self.app.show_toast = toasts.append
        with mock.patch("webbrowser.open", return_value=False):
            result = self.menu.open_author_page()
        self.assertFalse(result)
        self.assertEqual(toasts, [AUTHOR_URL])

    def test_exception_in_browser_does_not_break_menu(self):
        toasts = []
        self.app.show_toast = toasts.append
        with mock.patch("webbrowser.open", side_effect=OSError("нет браузера")):
            result = self.menu.open_author_page()
        self.assertFalse(result)
        self.assertEqual(toasts, [AUTHOR_URL])

    # ------------------------------------------------------------ состояние
    def test_hover_switches_cursor_to_hand(self):
        self.menu.canvas.configure(cursor="arrow")
        self.menu._on_motion(event(self.item.cx, self.item.cy))
        self.assertTrue(self.menu._credits_hover)
        self.assertEqual(self.menu.canvas.cget("cursor"), "hand2")

    def test_leave_resets_hover(self):
        self.menu._on_motion(event(self.item.cx, self.item.cy))
        self.menu._on_leave(event(0, 0))
        self.assertFalse(self.menu._credits_hover)
        self.assertEqual(self.menu.canvas.cget("cursor"), "arrow")

    def test_press_state_resets_after_release(self):
        with mock.patch("webbrowser.open", return_value=True):
            self.menu._on_click(event(self.item.cx, self.item.cy))
            self.assertTrue(self.menu._credits_press)
            self.menu._on_release(event(self.item.cx, self.item.cy))
        self.assertFalse(self.menu._credits_press)

    def test_credits_drawn_in_every_theme(self):
        """Перерисовка меню во всех темах не падает и рисует подпись."""
        for name in ("light", "dark", "sakura", "classic"):
            with self.subTest(theme=name):
                self.app.set_theme(name)
                self.menu.apply_theme(self.app.theme)
                self.assertIsNotNone(self.menu._layout.credits)


if __name__ == "__main__":
    unittest.main()
