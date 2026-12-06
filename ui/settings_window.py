"""Окно настроек с вкладками звука, языка, графики, тем и игры.

Изменения применяются сразу и сохраняются в data/settings.json; кнопка
«Сохранить» просто закрывает окно, подтверждая, что всё записано.
"""
from __future__ import annotations

import tkinter as tk
from typing import Any, Dict, Optional

from config import Settings
from ui import Card, font
from ui.components.tab import TabBar, TabView
from ui.tabs.gameplay_tab import GameplayTab
from ui.tabs.graphics_tab import GraphicsTab
from ui.tabs.language_tab import LanguageTab
from ui.tabs.sound_tab import SoundTab
from ui.tabs.themes_tab import ThemesTab

TAB_ORDER = (
    ("sound", "settings.tab.sound"),
    ("language", "settings.tab.language"),
    ("graphics", "settings.tab.graphics"),
    ("themes", "settings.tab.themes"),
    ("gameplay", "settings.tab.gameplay"),
)


class SettingsWindow(tk.Frame):
    """Экран настроек (встроен в главное окно)."""

    def __init__(self, master: tk.Misc, app: Any, theme: Optional[Dict[str, str]] = None, **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        theme = theme or app.theme
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.app = app
        self.theme = theme
        self._tabs: Dict[str, Any] = {}
        self._build()

    def _build(self) -> None:
        theme = self.theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = tk.Frame(self, bg=theme["bg"])
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 6))
        header.columnconfigure(1, weight=1)
        self.back_button = self.app.make_button(header, self.app.t("game.menu"), self.app.show_menu, kind="ghost")
        self.back_button.grid(row=0, column=0, sticky="w")
        self.title_label = tk.Label(
            header, text=self.app.t("settings.title"), bg=theme["bg"], fg=theme["text"],
            font=font(20, "bold"),
        )
        self.title_label.grid(row=0, column=1)

        self.tab_bar = TabBar(
            self, theme, [(key, self.app.t(label)) for key, label in TAB_ORDER],
            command=self._on_tab, font_size=11,
        )
        self.tab_bar.grid(row=1, column=0, sticky="ew", padx=18)
        separator = tk.Frame(self, bg=theme["grid_line"], height=1)
        separator.grid(row=1, column=0, sticky="sew", padx=18, pady=(36, 0))

        card = Card(self, theme, padding=18)
        card.grid(row=2, column=0, sticky="nsew", padx=18, pady=10)
        self.card = card
        self.tab_view = TabView(card.body, theme)
        self.tab_view.pack(fill="both", expand=True)

        self._tabs = {
            "sound": SoundTab(self.tab_view.add("sound"), self.app, theme),
            "language": LanguageTab(self.tab_view.add("language"), self.app, theme),
            "graphics": GraphicsTab(self.tab_view.add("graphics"), self.app, theme),
            "themes": ThemesTab(self.tab_view.add("themes"), self.app, theme),
            "gameplay": GameplayTab(self.tab_view.add("gameplay"), self.app, theme),
        }
        for tab in self._tabs.values():
            tab.pack(fill="both", expand=True)
        self.tab_view.select("sound")

        footer = tk.Frame(self, bg=theme["bg"])
        footer.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 12))
        self.reset_button = self.app.make_button(
            footer, self.app.t("settings.reset"), self._on_reset, kind="ghost"
        )
        self.reset_button.pack(side="left")
        self.save_button = self.app.make_button(
            footer, self.app.t("settings.save"), self._on_save, kind="accent"
        )
        self.save_button.pack(side="right")

    def _on_tab(self, key: str) -> None:
        self.tab_view.select(key)

    def _on_reset(self) -> None:
        defaults = Settings()
        for field in defaults.as_dict():
            if field in ("language", "theme"):
                continue
            setattr(self.app.settings, field, getattr(defaults, field))
        self.app.apply_settings(save=True)
        self.app.show_toast(self.app.t("settings.reset_done"))
        self.app.show_settings()
        self.tab_bar.select("sound", notify=False)

    def _on_save(self) -> None:
        self.app.save_settings()
        self.app.show_menu()

    # ----------------------------------------------------------- тема и язык
    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["bg"])
        self.title_label.configure(bg=theme["bg"], fg=theme["text"])
        self.back_button.master.configure(bg=theme["bg"])
        self.tab_bar.set_theme(theme)
        # Перекрашиваем только служебные рамки окна: карточка и её содержимое
        # красятся отдельно через set_theme, иначе фон панели затрётся.
        for child in self._chrome_frames():
            try:
                child.configure(bg=theme["bg"])
            except tk.TclError:
                pass
        self.card.set_theme(theme)
        self.tab_view.set_theme(theme)
        for tab in self._tabs.values():
            tab.apply_theme(theme)
        self.reset_button.configure(bg=theme["surface_alt"], fg=theme["text"])
        self.save_button.configure(bg=theme["accent"], fg=theme["accent_text"])

    def _chrome_frames(self) -> list:
        """Рамки-обвязка окна (шапка, подвал, разделитель), но не карточка."""
        frames = []
        for child in self.winfo_children():
            if child is self.card:
                continue
            frames.append(child)
            for sub in child.winfo_children():
                frames.append(sub)
        return frames

    def apply_language(self) -> None:
        self.title_label.configure(text=self.app.t("settings.title"))
        self.back_button.configure(text=self.app.t("game.menu"))
        self.tab_bar.set_labels([(key, self.app.t(label)) for key, label in TAB_ORDER])
        for tab in self._tabs.values():
            tab.apply_language()
        self.reset_button.configure(text=self.app.t("settings.reset"))
        self.save_button.configure(text=self.app.t("settings.save"))
