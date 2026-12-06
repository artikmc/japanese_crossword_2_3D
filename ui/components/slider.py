"""Ползунок с подписью и значением (громкость, плотность частиц)."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Dict, Optional


class Slider(tk.Frame):
    """Горизонтальный ползунок в стиле игры."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        value: int = 50,
        minimum: int = 0,
        maximum: int = 100,
        command: Optional[Callable[[int], None]] = None,
        width: int = 240,
        suffix: str = "%",
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.minimum = minimum
        self.maximum = max(maximum, minimum + 1)
        self.command = command
        self.suffix = suffix
        self._value = max(minimum, min(self.maximum, int(value)))
        self._width = width

        row = tk.Frame(self, bg=theme["surface"])
        row.pack(fill="x")
        self.value_label = tk.Label(
            row, text=self._text(), bg=theme["surface"], fg=theme["accent"],
            font=("TkDefaultFont", 11, "bold"), width=5, anchor="e",
        )
        self.value_label.pack(side="right")

        from ui import font

        self.scale = tk.Scale(
            self,
            from_=minimum,
            to=self.maximum,
            orient="horizontal",
            showvalue=False,
            resolution=1,
            bg=theme["surface"],
            fg=theme["text"],
            troughcolor=theme["surface_alt"],
            activebackground=theme["accent"],
            highlightthickness=0,
            bd=0,
            sliderlength=18,
            sliderrelief="flat",
            width=10,
            command=self._on_change,
        )
        self.scale.set(self._value)
        self.scale.pack(fill="x", pady=(2, 0))

    def _text(self) -> str:
        return f"{self._value}{self.suffix}"

    def _on_change(self, raw: str) -> None:
        try:
            value = int(float(raw))
        except (TypeError, ValueError):
            return
        if value == self._value:
            return
        self._value = value
        self.value_label.configure(text=self._text())
        if self.command:
            self.command(value)

    def get(self) -> int:
        return self._value

    def set(self, value: int, notify: bool = False) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        self._value = value
        self.scale.set(value)
        self.value_label.configure(text=self._text())
        if notify and self.command:
            self.command(value)

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        for widget in (self.value_label,):
            widget.configure(bg=theme["surface"], fg=theme["accent"])
        self.scale.configure(
            bg=theme["surface"], fg=theme["text"], troughcolor=theme["surface_alt"],
            activebackground=theme["accent"],
        )
