"""Вкладка «Язык»: выбор языка с флагами; применяется сразу."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict

from ui import font, mix


class LanguageTab(tk.Frame):
    def __init__(self, master: tk.Misc, app: Any, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.app = app
        self.theme = theme
        self._rows: Dict[str, Dict[str, Any]] = {}
        self._build()

    def _build(self) -> None:
        theme = self.theme
        self.title_label = tk.Label(
            self, text=self.app.t("settings.language.title"), bg=theme["surface"],
            fg=theme["text"], font=font(12, "bold"), anchor="w",
        )
        self.title_label.pack(fill="x", pady=(0, 8))
        self.hint_label = tk.Label(
            self, text=self.app.t("settings.language.hint"), bg=theme["surface"],
            fg=theme["muted"], font=font(10), anchor="w",
        )
        self.hint_label.pack(fill="x", pady=(0, 12))

        for info in self.app.localization.available_languages():
            self._add_row(info)

    def _add_row(self, info: Dict[str, str]) -> None:
        theme = self.theme
        code = info["code"]
        row = tk.Frame(self, bg=theme["surface_alt"], cursor="hand2")
        row.pack(fill="x", pady=3)
        photo = self.app.flags.thumbnail(code, 40, 25)
        flag = tk.Label(row, image=photo, bg=theme["surface_alt"], bd=0)
        flag.image = photo  # type: ignore[attr-defined]
        flag.pack(side="left", padx=(10, 10), pady=8)
        label = tk.Label(
            row, text=info["native"], bg=theme["surface_alt"], fg=theme["text"],
            font=font(12), anchor="w", cursor="hand2",
        )
        label.pack(side="left")
        english = tk.Label(
            row, text=info["english"], bg=theme["surface_alt"], fg=theme["muted"],
            font=font(9), cursor="hand2",
        )
        english.pack(side="left", padx=(10, 0))
        mark = tk.Label(
            row, text="✓", bg=theme["surface_alt"], fg=theme["accent"],
            font=font(14, "bold"),
        )
        mark.pack(side="right", padx=12)
        for widget in (row, flag, label, english):
            widget.bind("<Button-1>", lambda _e, c=code: self._choose(c))
            widget.bind("<Enter>", lambda _e, r=row: self._hover(r, True))
            widget.bind("<Leave>", lambda _e, r=row: self._hover(r, False))
        self._rows[code] = {"row": row, "flag": flag, "label": label, "english": english, "mark": mark, "info": info}
        self._refresh()

    def _hover(self, row: tk.Frame, inside: bool) -> None:
        theme = self.theme
        color = mix(theme["surface_alt"], theme["accent_soft"], 0.35) if inside else theme["surface_alt"]
        row.configure(bg=color)
        for child in row.winfo_children():
            try:
                child.configure(bg=color)
            except tk.TclError:
                pass

    def _choose(self, code: str) -> None:
        self.app.set_language(code)
        self._refresh()

    def _refresh(self) -> None:
        theme = self.theme
        current = self.app.localization.language
        for code, widgets in self._rows.items():
            active = code == current
            widgets["mark"].configure(
                text="✓" if active else "", fg=theme["accent"]
            )
            widgets["mark"].configure(bg=theme["surface_alt"])

    def apply_language(self) -> None:
        self.title_label.configure(text=self.app.t("settings.language.title"))
        self.hint_label.configure(text=self.app.t("settings.language.hint"))
        self._refresh()

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.title_label.configure(bg=theme["surface"], fg=theme["text"])
        self.hint_label.configure(bg=theme["surface"], fg=theme["muted"])
        for widgets in self._rows.values():
            widgets["row"].configure(bg=theme["surface_alt"])
            widgets["label"].configure(bg=theme["surface_alt"], fg=theme["text"])
            widgets["english"].configure(bg=theme["surface_alt"], fg=theme["muted"])
            widgets["flag"].configure(bg=theme["surface_alt"])
        self._refresh()
