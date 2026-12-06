"""Вкладка «Темы»: выбор палитры с предпросмотром."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict

from config import THEME_ORDER, get_theme
from ui import font
from ui.components.preview import ThemePreview


class ThemesTab(tk.Frame):
    def __init__(self, master: tk.Misc, app: Any, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.app = app
        self.theme = theme
        self._cards: Dict[str, Dict[str, Any]] = {}
        self._build()

    def _build(self) -> None:
        theme = self.theme
        self.title_label = tk.Label(
            self, text=self.app.t("settings.themes.preview"), bg=theme["surface"],
            fg=theme["text"], font=font(12, "bold"), anchor="w",
        )
        self.title_label.pack(fill="x", pady=(0, 10))
        grid = tk.Frame(self, bg=theme["surface"])
        grid.pack(fill="x")
        for index, name in enumerate(THEME_ORDER):
            palette = get_theme(name)
            frame = tk.Frame(grid, bg=theme["surface"], cursor="hand2")
            frame.grid(row=0, column=index, padx=6, pady=4, sticky="n")
            preview = ThemePreview(frame, palette, size=(140, 88))
            preview.pack()
            label = tk.Label(
                frame, text=self.app.t(f"settings.themes.{name}"), bg=theme["surface"],
                fg=theme["text"], font=font(11), cursor="hand2",
            )
            label.pack(pady=(6, 0))
            border = tk.Frame(frame, bg=palette["accent"], height=3)
            border.pack(fill="x", pady=(6, 0))
            for widget in (frame, preview, label):
                widget.bind("<Button-1>", lambda _e, n=name: self._choose(n))
            self._cards[name] = {"frame": frame, "preview": preview, "label": label, "border": border}
        self._refresh()

    def _choose(self, name: str) -> None:
        self.app.set_theme(name)
        self._refresh()

    def _refresh(self) -> None:
        theme = self.theme
        current = self.app.settings.theme
        for name, widgets in self._cards.items():
            active = name == current
            widgets["frame"].configure(bg=theme["surface"])
            widgets["label"].configure(
                bg=theme["surface"], fg=theme["accent"] if active else theme["text"],
                font=font(11, "bold" if active else "normal"),
            )
            widgets["border"].configure(bg=theme["accent"] if active else theme["surface_alt"])

    def apply_language(self) -> None:
        self.title_label.configure(text=self.app.t("settings.themes.preview"))
        for name, widgets in self._cards.items():
            widgets["label"].configure(text=self.app.t(f"settings.themes.{name}"))

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.title_label.configure(bg=theme["surface"], fg=theme["text"])
        for index, widgets in enumerate(self._cards.values()):
            widgets["frame"].master.configure(bg=theme["surface"])
            widgets["frame"].configure(bg=theme["surface"])
            widgets["label"].configure(bg=theme["surface"])
        self._refresh()
