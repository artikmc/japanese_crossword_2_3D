"""Вкладки: панель кнопок и контейнер с содержимым.

TabBar рисует кнопки вкладок с подчёркиванием активной, TabView хранит
содержимое вкладок и показывает нужную. Оба перерисовываются при смене
темы и языка.
"""
from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ui import font


class TabBar(tk.Frame):
    """Горизонтальная панель вкладок."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        tabs: Sequence[Tuple[str, str]],
        command: Optional[Callable[[str], None]] = None,
        font_size: int = 12,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.command = command
        self.font_size = font_size
        self.tabs: List[Tuple[str, str]] = list(tabs)
        self.active: str = self.tabs[0][0] if self.tabs else ""
        self._buttons: Dict[str, tk.Label] = {}
        self._underlines: Dict[str, tk.Frame] = {}
        self._build()

    def _build(self) -> None:
        for key, label in self.tabs:
            button = tk.Label(
                self,
                text=label,
                bg=self.theme["surface"],
                fg=self.theme["muted"],
                font=font(self.font_size),
                padx=14,
                pady=8,
                cursor="hand2",
            )
            button.pack(side="left")
            button.bind("<Button-1>", lambda _event, k=key: self.select(k))
            underline = tk.Frame(self, bg=self.theme["surface"], height=3)
            underline.place(in_=button, relx=0.08, rely=1.0, relwidth=0.84, anchor="sw")
            self._buttons[key] = button
            self._underlines[key] = underline
        self._refresh()

    def select(self, key: str, notify: bool = True) -> None:
        if key not in self._buttons or key == self.active:
            if key in self._buttons:
                self._refresh()
            return
        self.active = key
        self._refresh()
        if notify and self.command:
            self.command(key)

    def set_labels(self, tabs: Sequence[Tuple[str, str]]) -> None:
        """Обновить подписи после смены языка, не пересоздавая кнопки."""
        labels = dict(tabs)
        self.tabs = list(tabs)
        for key, button in self._buttons.items():
            if key in labels:
                button.configure(text=labels[key])

    def _refresh(self) -> None:
        for key, button in self._buttons.items():
            is_active = key == self.active
            button.configure(
                bg=self.theme["surface"],
                fg=self.theme["accent"] if is_active else self.theme["muted"],
                font=font(self.font_size, "bold" if is_active else "normal"),
            )
            self._underlines[key].configure(
                bg=self.theme["accent"] if is_active else self.theme["surface"]
            )

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self._refresh()


class TabView(tk.Frame):
    """Контейнер содержимого вкладок (показывает одну из рамок)."""

    def __init__(self, master: tk.Misc, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.theme = theme
        self._tabs: Dict[str, tk.Frame] = {}
        self.current: Optional[str] = None
        self.bind("<Configure>", lambda _event: self._fill())

    def add(self, key: str, label: str = "") -> tk.Frame:
        frame = tk.Frame(self, bg=self.theme["surface"])
        self._tabs[key] = frame
        if self.current is None:
            self.current = key
            frame.place(x=0, y=0, relwidth=1, relheight=1)
        return frame

    def select(self, key: str) -> None:
        if key not in self._tabs:
            return
        self.current = key
        for tab_key, frame in self._tabs.items():
            if tab_key == key:
                frame.place(x=0, y=0, relwidth=1, relheight=1)
                frame.lift()
            else:
                frame.place_forget()

    def get(self, key: str) -> Optional[tk.Frame]:
        return self._tabs.get(key)

    def _fill(self) -> None:
        if self.current and self.current in self._tabs:
            self._tabs[self.current].place(x=0, y=0, relwidth=1, relheight=1)

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        for frame in self._tabs.values():
            frame.configure(bg=theme["surface"])
