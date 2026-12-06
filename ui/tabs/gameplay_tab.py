"""Вкладка «Игра»: автоматические крестики, подсветка ошибок, таймер."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict

from ui import font
from ui.components.toggle import Toggle


class GameplayTab(tk.Frame):
    ROWS = (
        ("auto_cross", "settings.gameplay.auto_cross", "settings.gameplay.auto_cross_hint"),
        ("check_errors", "settings.gameplay.check_errors", "settings.gameplay.check_errors_hint"),
        ("show_timer", "settings.gameplay.show_timer", ""),
    )

    def __init__(self, master: tk.Misc, app: Any, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.app = app
        self.theme = theme
        self._widgets: Dict[str, Dict[str, Any]] = {}
        self._build()

    def _build(self) -> None:
        theme = self.theme
        for field, label_key, hint_key in self.ROWS:
            row = tk.Frame(self, bg=theme["surface"])
            row.pack(fill="x", pady=(0, 10))
            text = tk.Frame(row, bg=theme["surface"])
            text.pack(side="left", fill="x", expand=True)
            label = tk.Label(
                text, text=self.app.t(label_key), bg=theme["surface"], fg=theme["text"],
                font=font(12), anchor="w",
            )
            label.pack(fill="x")
            hint = None
            if hint_key:
                hint = tk.Label(
                    text, text=self.app.t(hint_key), bg=theme["surface"], fg=theme["muted"],
                    font=font(9), anchor="w",
                )
                hint.pack(fill="x")
            toggle = Toggle(
                row, theme, value=bool(getattr(self.app.settings, field)),
                command=lambda value, f=field: self._on_toggle(f, value),
            )
            toggle.pack(side="right", padx=(10, 0))
            self._widgets[field] = {"row": row, "label": label, "hint": hint, "toggle": toggle}

    def _on_toggle(self, field: str, value: bool) -> None:
        setattr(self.app.settings, field, value)
        self.app.apply_settings()

    def apply_language(self) -> None:
        for field, label_key, hint_key in self.ROWS:
            widgets = self._widgets[field]
            widgets["label"].configure(text=self.app.t(label_key))
            if widgets["hint"] is not None:
                widgets["hint"].configure(text=self.app.t(hint_key))

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        for widgets in self._widgets.values():
            widgets["row"].configure(bg=theme["surface"])
            widgets["label"].master.configure(bg=theme["surface"])
            widgets["label"].configure(bg=theme["surface"], fg=theme["text"])
            if widgets["hint"] is not None:
                widgets["hint"].configure(bg=theme["surface"], fg=theme["muted"])
            widgets["toggle"].set_theme(theme)
