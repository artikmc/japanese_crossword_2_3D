"""Переключатель вкл/выкл в виде дорожки с бегунком."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Dict, Optional

from ui import mix


class Toggle(tk.Frame):
    """Анимированный переключатель; состояние хранится в ``value``."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        value: bool = False,
        command: Optional[Callable[[bool], None]] = None,
        width: int = 52,
        height: int = 26,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.command = command
        self.value = bool(value)
        self._width = width
        self._height = height
        self._knob = 0.0 if not self.value else 1.0
        self._job: Optional[str] = None
        self._animating = False

        self.canvas = tk.Canvas(
            self, width=width, height=height, bg=theme["surface"],
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", lambda _event: self.toggle())
        self._render()

    # ---------------------------------------------------------------- рисование
    def _track_color(self) -> str:
        return mix(self.theme["surface_alt"], self.theme["accent"], self._knob)

    def _render(self) -> None:
        self.canvas.delete("all")
        radius = self._height / 2
        track = self._track_color()
        self.canvas.create_oval(0, 0, self._height, self._height, fill=track, outline="")
        self.canvas.create_oval(
            self._width - self._height, 0, self._width, self._height, fill=track, outline=""
        )
        self.canvas.create_rectangle(
            radius, 0, self._width - radius, self._height, fill=track, outline=""
        )
        knob_x = radius + (self._width - self._height) * self._knob
        self.canvas.create_oval(
            knob_x - radius + 3, 3, knob_x + radius - 3, self._height - 3,
            fill="#ffffff", outline="",
        )

    def _animate(self) -> None:
        target = 1.0 if self.value else 0.0
        delta = target - self._knob
        if abs(delta) < 0.04:
            self._knob = target
            self._animating = False
            self._render()
            return
        self._knob += delta * 0.35
        self._render()
        self._job = self.after(16, self._animate)

    # ------------------------------------------------------------------ логика
    def toggle(self) -> None:
        self.set(not self.value, notify=True)

    def get(self) -> bool:
        return self.value

    def set(self, value: bool, notify: bool = False) -> None:
        value = bool(value)
        if value == self.value and not notify:
            return
        self.value = value
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
        self._animate()
        if notify and self.command:
            self.command(value)

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.canvas.configure(bg=theme["surface"])
        self._render()
