"""Главное приложение: окно, навигация между экранами, темы и язык.

App владеет настройками, локализацией, звуком, библиотекой уровней и
прогрессом. Экраны (MainMenu, LevelsWindow, SettingsWindow, GameWindow)
создаются по требованию и укладываются поверх фонового холста.
"""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from typing import Any, Dict, Optional

# При запуске файла напрямую (python ui/app.py) Python кладёт в sys.path
# каталог ui/, а не корень проекта: импорты core, data, config не находятся.
# Через точку входа Japanese_crossword_main.py корень уже в sys.path.
if __package__ in (None, ""):
    _ROOT = Path(__file__).resolve().parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))

from config import APP_TITLE, Settings, get_theme, register_bundled_fonts
from core.grid import Puzzle
from core.grid3d import Puzzle3D
from data.levels import get_library
from data.levels3d import get_library3d
from data.localization import get_manager
from data.progress import Progress
from flags import get_flag_manager
from ui import Card, apply_window_icon, center_window, font, mix
from ui.audio import SoundManager
from ui.background import BackgroundCanvas
from ui.game_window import GameWindow
from ui.game_window_3d import GameWindow3D
from ui.levels3d_window import Levels3DWindow
from ui.levels_window import LevelsWindow
from ui.main_menu import MainMenu
from ui.settings_window import SettingsWindow


class App(tk.Tk):
    """Окно игры и общий контекст."""

    def __init__(self) -> None:
        super().__init__()
        register_bundled_fonts()
        self.title(APP_TITLE)
        self.minsize(880, 620)
        self.geometry("1080x720")
        center_window(self, 1080, 720)
        apply_window_icon(self)

        self.settings = Settings.load()
        self.localization = get_manager()
        self.localization.set_language(self.settings.language)
        self.localization.add_observer(lambda _code: self._on_language_changed())
        self.theme = get_theme(self.settings.theme)
        self.sound = SoundManager(volume=self.settings.sfx_volume, muted=self.settings.muted)
        self.progress = Progress()
        self.library = get_library()
        self.library3d = get_library3d()
        self.flags = get_flag_manager(self)
        self.mark_mode = False
        self.quick_size = 10
        self.quick_difficulty = "medium"
        self.quick_cube_size = 5

        self.configure(bg=self.theme["bg"])
        self.background = BackgroundCanvas(self, self.theme)
        self.background.place(x=0, y=0, relwidth=1, relheight=1)
        self.background.configure_style(
            self.theme, self.settings.background, self.settings.particles, self.settings.particle_density
        )

        # Экраны размещаются прямо в окне: рамка вокруг них показывает фон.
        self._current: Optional[tk.Frame] = None
        self._toast: Optional[tk.Toplevel] = None
        self.main_menu: Optional[MainMenu] = None
        self.settings_window: Optional[SettingsWindow] = None
        self.levels_window: Optional[LevelsWindow] = None
        self.game: Optional[GameWindow] = None
        self.levels3d_window: Optional[Levels3DWindow] = None
        self.game3d: Optional[GameWindow3D] = None

        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.bind("<F11>", lambda _event: self.toggle_fullscreen())
        self.bind("<Escape>", lambda _event: self._on_escape())
        self.after(60, self.show_menu)

    # --------------------------------------------------------------- экраны
    # Отступ экрана от краёв окна: в этой рамке видно фоновое изображение.
    SCREEN_INSET = 18

    def _set_screen(self, screen: tk.Frame) -> None:
        if self._current is not None and self._current is not screen:
            self._current.place_forget()
            self._current.destroy()
        self._current = screen
        inset = self.SCREEN_INSET
        screen.place(
            x=inset, y=inset, relwidth=1, relheight=1,
            width=-2 * inset, height=-2 * inset,
        )
        screen.lift()

    def generate_level(self, size: int, difficulty: str) -> Optional[Puzzle]:
        """Сгенерировать уровень и добавить его в библиотеку."""
        from ai.generator import generate_puzzle

        try:
            puzzle = generate_puzzle(size, difficulty=difficulty)
        except RuntimeError:
            return None
        puzzle.id = (
            f"gen-{size}-{difficulty}-{len(self.library.generated()) + 1}"
        )
        self.library.add_generated(puzzle)
        self.progress.set_last(puzzle.id)
        return puzzle

    def show_menu(self) -> None:
        self.main_menu = MainMenu(self, self, self.theme)
        self._set_screen(self.main_menu)
        self.mark_mode = False

    def show_levels(self) -> None:
        self.levels_window = LevelsWindow(self, self, self.theme)
        self._set_screen(self.levels_window)

    def show_settings(self) -> None:
        self.settings_window = SettingsWindow(self, self, self.theme)
        self._set_screen(self.settings_window)

    def start_level(self, puzzle: Puzzle) -> None:
        self.game = GameWindow(self, self, puzzle, self.theme)
        self._set_screen(self.game)

    # ------------------------------------------------------------- режим 3D
    def generate_level3d(self, size: int, difficulty: str, persist: bool = True) -> Optional[Puzzle3D]:
        """Сгенерировать куб и добавить его в 3D-библиотеку."""
        from ai.generator3d import generate_puzzle3d

        try:
            puzzle = generate_puzzle3d(size, difficulty=difficulty)
        except RuntimeError:
            return None
        # Свободный номер: не перезаписывать уже сохранённый сгенерированный куб.
        number = len(self.library3d.generated()) + 1
        while self.library3d.get(f"gen3d-{size}-{difficulty}-{number}") is not None:
            number += 1
        puzzle.id = f"gen3d-{size}-{difficulty}-{number}"
        self.library3d.add_generated(puzzle, persist=persist)
        self.progress.set_last(puzzle.id)
        return puzzle

    def show_levels3d(self) -> None:
        self.levels3d_window = Levels3DWindow(self, self, self.theme)
        self._set_screen(self.levels3d_window)

    def start_level3d(self, puzzle: Puzzle3D) -> None:
        self.game3d = GameWindow3D(self, self, puzzle, self.theme)
        self._set_screen(self.game3d)

    def show_info(self, title: str, body: str) -> None:
        window = tk.Toplevel(self)
        window.title(title)
        window.configure(bg=self.theme["bg"])
        window.transient(self)
        window.resizable(False, False)
        card = Card(window, self.theme, padding=22)
        card.pack(fill="both", expand=True, padx=10, pady=10)
        tk.Label(
            card.body, text=title, bg=self.theme["surface"], fg=self.theme["text"],
            font=font(16, "bold"), anchor="w", justify="left",
        ).pack(fill="x", pady=(0, 10))
        tk.Label(
            card.body, text=body, bg=self.theme["surface"], fg=self.theme["muted"],
            font=font(11), anchor="w", justify="left", wraplength=520,
        ).pack(fill="x")
        tk.Button(
            card.body, text=self.t("common.close"), command=window.destroy,
            bg=self.theme["accent"], fg=self.theme["accent_text"], relief="flat", bd=0,
            highlightthickness=0, padx=16, pady=6, font=font(11, "bold"), cursor="hand2",
        ).pack(anchor="e", pady=(16, 0))
        window.update_idletasks()
        center_window(window, max(420, window.winfo_reqwidth()), max(240, window.winfo_reqheight()))

    def show_toast(self, text: str) -> None:
        if not text:
            return
        if self._toast is not None:
            try:
                self._toast.destroy()
            except tk.TclError:
                pass
        toast = tk.Toplevel(self)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.configure(bg=self.theme["accent"])
        label = tk.Label(
            toast, text=text, bg=self.theme["accent"], fg=self.theme["accent_text"],
            font=font(11, "bold"), padx=18, pady=10,
        )
        label.pack()
        toast.update_idletasks()
        width = toast.winfo_reqwidth()
        height = toast.winfo_reqheight()
        x = self.winfo_rootx() + (self.winfo_width() - width) // 2
        y = self.winfo_rooty() + self.winfo_height() - height - 40
        toast.geometry(f"{width}x{height}+{x}+{y}")
        self._toast = toast
        self.after(2600, self._hide_toast)

    def _hide_toast(self) -> None:
        toast, self._toast = self._toast, None
        if toast is not None:
            try:
                toast.destroy()
            except tk.TclError:
                pass

    # -------------------------------------------------------------- сервисы
    def t(self, key: str, **params: object) -> str:
        return self.localization.t(key, **params)

    def level_name(self, puzzle: Puzzle) -> str:
        if puzzle.title:
            return puzzle.title
        name = self.t(puzzle.title_key)
        return name if name != puzzle.title_key else puzzle.id

    def play(self, sound: str) -> None:
        if self.sound.available:
            self.sound.play(sound)

    def make_button(
        self,
        master: tk.Misc,
        text: str,
        command: Any,
        kind: str = "ghost",
        size: int = 11,
        padx: int = 12,
        pady: int = 6,
    ) -> tk.Button:
        bg = self.theme["accent"] if kind == "accent" else self.theme["surface_alt"]
        fg = self.theme["accent_text"] if kind == "accent" else self.theme["text"]
        button = tk.Button(
            master, text=text, command=command, bg=bg, fg=fg,
            activebackground=mix(bg, self.theme["text"], 0.15), activeforeground=fg,
            relief="flat", bd=0, highlightthickness=0, padx=padx, pady=pady,
            font=font(size, "bold" if kind == "accent" else "normal"), cursor="hand2",
        )
        return button

    # ------------------------------------------------------------ настройки
    def save_settings(self) -> None:
        self.settings.clamp()
        self.settings.save()

    def apply_settings(self, save: bool = True) -> None:
        """Применить настройки к звуку, фону и текущему экрану."""
        self.theme = get_theme(self.settings.theme)
        self.configure(bg=self.theme["bg"])
        self.sound.set_volume(self.settings.sfx_volume)
        self.sound.set_muted(self.settings.muted)
        self.background.configure_style(
            self.theme,
            self.settings.background,
            self.settings.particles,
            self.settings.particle_density if self.settings.animations else 0,
        )
        if save:
            self.save_settings()
        if self._current is not None and hasattr(self._current, "apply_theme"):
            self._current.apply_theme(self.theme)
        self.settings_window_update()

    def settings_window_update(self) -> None:
        if self.game is not None and self.game.winfo_exists():
            self.game.cell_size = self.settings.cell_size
            self.game._draw_board()
        if self.game3d is not None and self.game3d.winfo_exists():
            self.game3d._draw_board()

    def set_theme(self, name: str) -> None:
        if name == self.settings.theme:
            return
        self.settings.theme = name
        self.apply_settings()

    def set_language(self, code: str) -> None:
        if code == self.settings.language:
            return
        self.settings.language = code
        self.localization.set_language(code)
        self.save_settings()

    def _on_language_changed(self) -> None:
        if self._current is not None and hasattr(self._current, "apply_language"):
            self._current.apply_language()

    # ------------------------------------------------------------ служебное
    def toggle_fullscreen(self) -> None:
        self.settings.fullscreen = not self.attributes("-fullscreen")
        self.attributes("-fullscreen", self.settings.fullscreen)
        self.save_settings()

    def _on_escape(self) -> None:
        if self.settings.fullscreen:
            self.attributes("-fullscreen", False)
            self.settings.fullscreen = False
            self.save_settings()

    def quit_app(self) -> None:
        try:
            self.save_settings()
        finally:
            self.destroy()


def run() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()
