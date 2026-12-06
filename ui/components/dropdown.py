"""Выпадающий список в стиле игры.

Используется для выбора языка, фона и других немногочисленных вариантов.
Список рисуется в отдельном Toplevel без декораций, поэтому выглядит
одинаково на всех платформах.
"""
from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ui import font, mix


class Dropdown(tk.Frame):
    """Кнопка с текущим значением и всплывающий список вариантов."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        values: Sequence[Tuple[str, str]],
        command: Optional[Callable[[str], None]] = None,
        value: Optional[str] = None,
        width: int = 260,
        font_size: int = 12,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.values: List[Tuple[str, str]] = list(values)
        self.command = command
        self.font_size = font_size
        self._value = value if value is not None else (self.values[0][0] if self.values else "")
        self._popup: Optional[tk.Toplevel] = None
        self._width = width

        self.button = tk.Label(
            self,
            text=self._label_for(self._value),
            bg=theme["surface_alt"],
            fg=theme["text"],
            font=font(font_size),
            anchor="w",
            padx=14,
            pady=9,
            cursor="hand2",
        )
        self.button.pack(fill="x")
        self._arrow = tk.Label(
            self.button,
            text="▾",
            bg=theme["surface_alt"],
            fg=theme["muted"],
            font=font(font_size + 1),
        )
        self._arrow.place(relx=1.0, rely=0.5, anchor="e", x=-12)
        self.button.bind("<Button-1>", lambda _event: self.toggle())
        self.bind("<Configure>", self._on_configure)
        self.bind("<Destroy>", lambda _event: self._close())

    # --------------------------------------------------------------- значение
    def _label_for(self, value: str) -> str:
        for key, label in self.values:
            if key == value:
                return label
        return value

    def get(self) -> str:
        return self._value

    def set(self, value: str, notify: bool = False) -> None:
        self._value = value
        self.button.configure(text=self._label_for(value))
        if notify and self.command:
            self.command(value)

    def set_values(self, values: Sequence[Tuple[str, str]], value: Optional[str] = None) -> None:
        self.values = list(values)
        if value is not None:
            self._value = value
        self.button.configure(text=self._label_for(self._value))

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.button.configure(bg=theme["surface_alt"], fg=theme["text"], font=font(self.font_size))
        self._arrow.configure(bg=theme["surface_alt"], fg=theme["muted"])
        if self._popup is not None:
            self._close()

    def _on_configure(self, event: tk.Event) -> None:
        self._width = max(120, event.width)

    # ------------------------------------------------------------- всплывание
    def toggle(self) -> None:
        if self._popup is not None:
            self._close()
            return
        self._open()

    def _open(self) -> None:
        self.update_idletasks()
        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        popup.configure(bg=self.theme["grid_line"])
        popup.attributes("-topmost", True)
        try:
            popup.transient(self.winfo_toplevel())
        except tk.TclError:
            pass
        rows = len(self.values)
        row_height = 34
        height = rows * row_height + 4
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        popup.geometry(f"{self._width}x{height}+{x}+{y}")
        self._popup = popup

        outer = tk.Frame(popup, bg=self.theme["surface_alt"])
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        for key, label in self.values:
            row = tk.Label(
                outer,
                text=label,
                bg=self.theme["surface_alt"] if key != self._value else self.theme["surface"],
                fg=self.theme["text"],
                font=font(self.font_size),
                anchor="w",
                padx=14,
                cursor="hand2",
            )
            row.pack(fill="x", ipady=6)
            row.bind("<Enter>", lambda _e, r=row: r.configure(bg=mix(self.theme["surface_alt"], self.theme["accent_soft"], 0.25)))
            row.bind("<Leave>", lambda _e, r=row, k=key: r.configure(
                bg=self.theme["surface"] if k == self._value else self.theme["surface_alt"]
            ))
            row.bind("<Button-1>", lambda _e, k=key: self._select(k))
        popup.bind("<FocusOut>", lambda _e: self._close())
        popup.bind("<Escape>", lambda _e: self._close())
        popup.focus_set()
        try:
            popup.grab_set()
        except tk.TclError:
            pass

    def _select(self, key: str) -> None:
        self._close()
        if key == self._value:
            return
        self.set(key)
        if self.command:
            self.command(key)

    def _close(self) -> None:
        popup, self._popup = self._popup, None
        if popup is not None:
            try:
                popup.grab_release()
            except tk.TclError:
                pass
            try:
                popup.destroy()
            except tk.TclError:
                pass

    def destroy(self) -> None:
        self._close()
        super().destroy()
