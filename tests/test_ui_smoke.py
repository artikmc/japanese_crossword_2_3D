"""Смоук-тест интерфейса: каждый экран строится без ошибок.

На машине с настоящим tkinter тест создаёт реальное окно; в среде без Tk
подменяет tkinter заглушкой. Проверяется только построение и вызовы
apply_theme/apply_language — вид оценивается вручную на машине с Tk.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import tk_stub  # noqa: E402

USING_STUB = tk_stub.install()


class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui.app import App

        try:
            cls.app = App()
        except Exception as error:  # реальный Tk есть, но окно не создать (нет дисплея)
            raise unittest.SkipTest(f"Нет графической среды: {error}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass

    def test_menu_builds(self):
        self.app.show_menu()
        self.assertIsNotNone(self.app.main_menu)

    def test_settings_builds_all_tabs(self):
        self.app.show_settings()
        window = self.app.settings_window
        self.assertIsNotNone(window)
        for key in ("sound", "language", "graphics", "themes", "gameplay"):
            self.assertIn(key, window._tabs)
            window.tab_view.select(key)

    def test_levels_builds(self):
        self.app.show_levels()
        self.assertIsNotNone(self.app.levels_window)

    def test_game_builds_and_draws(self):
        from data.levels import get_library

        puzzle = get_library().by_size(5)[0]
        self.app.start_level(puzzle)
        game = self.app.game
        self.assertIsNotNone(game)
        game._draw_board()
        game.apply_theme(self.app.theme)
        game.apply_language()

    def test_game_interaction(self):
        from data.levels import get_library
        from core.grid import CellState

        puzzle = get_library().by_size(5)[0]
        self.app.start_level(puzzle)
        game = self.app.game
        game._apply_cell(0, 0, "cycle")
        self.assertEqual(game.board.get(0, 0), CellState.FILLED)
        game._apply_cell(0, 0, "mark")
        self.assertEqual(game.board.get(0, 0), CellState.MARK)
        game._on_undo()
        game._on_hint()
        game._on_check()
        game._on_reveal_cell()

    def test_theme_switch(self):
        for name in ("light", "sakura", "dark"):
            self.app.set_theme(name)
            self.assertEqual(self.app.settings.theme, name)

    def test_language_switch_all(self):
        for code in ("en", "de", "fr", "ru"):
            self.app.set_language(code)
            self.assertEqual(self.app.settings.language, code)
            self.assertEqual(self.app.localization.language, code)

    def test_game_hotkeys_are_wired(self):
        """Клавиши H, R, C, Ctrl+Z и Space вызывают те же действия, что кнопки."""
        puzzle = self.app.library.get("heart_5")
        self.app.start_level(puzzle)
        game = self.app.game
        fired = []
        game._on_hint = lambda: fired.append("hint")
        game._on_reveal_cell = lambda: fired.append("cell")
        game._on_check = lambda: fired.append("check")
        game._on_undo = lambda: fired.append("undo")
        game.toggle_pause = lambda: fired.append("pause")
        game._bind_hotkeys()
        for sequence in ("<Key-h>", "<Key-r>", "<Key-c>", "<Control-z>", "<Key-space>"):
            self.assertTrue(game.fire(sequence), f"нет привязки {sequence}")
        self.assertEqual(fired, ["hint", "cell", "check", "undo", "pause"])

    def test_pause_button_toggles_state(self):
        """Кнопка паузы переключает состояние и меняет надпись."""
        self.app.start_level(self.app.library.get("heart_5"))
        game = self.app.game
        self.assertIn("pause", game.buttons)
        self.assertFalse(game.paused)
        game.toggle_pause()
        self.assertTrue(game.paused)
        self.assertEqual(game.buttons["pause"].kwargs.get("text"), self.app.t("game.resume"))
        game.toggle_pause()
        self.assertFalse(game.paused)
        self.assertEqual(game.buttons["pause"].kwargs.get("text"), self.app.t("game.pause"))

    def test_solved_overlay(self):
        from data.levels import get_library

        puzzle = get_library().by_size(5)[0]
        self.app.start_level(puzzle)
        game = self.app.game
        for r in range(puzzle.rows):
            for c in range(puzzle.cols):
                if puzzle.solution[r][c]:
                    game.board.paint(r, c, 1)
        game._finish()
        self.assertTrue(game.finished)


if __name__ == "__main__":
    unittest.main()
