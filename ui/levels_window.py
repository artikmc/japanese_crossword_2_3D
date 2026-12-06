"""Экран выбора уровня: фильтры, карточки с предпросмотром и рекордами."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict, List, Optional

from config import format_time, get_theme
from core.grid import Puzzle
from ui import Card, font
from ui.components.preview import BoardPreview

SIZES = (5, 10, 15)
DIFFICULTIES = ("easy", "medium", "hard")


class LevelsWindow(tk.Frame):
    """Список уровней с фильтрами по размеру, сложности и источнику."""

    def __init__(self, master: tk.Misc, app: Any, theme: Optional[Dict[str, str]] = None, **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        theme = theme or app.theme
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.app = app
        self.theme = theme
        self.size_filter: Optional[int] = None
        self.difficulty_filter: Optional[str] = None
        self.source_filter: Optional[str] = None
        self._cards: List[Dict[str, Any]] = []
        self._build()

    # ------------------------------------------------------------------ сборка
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
            header, text=self.app.t("levels.title"), bg=theme["bg"], fg=theme["text"], font=font(20, "bold")
        )
        self.title_label.grid(row=0, column=1)
        self.count_label = tk.Label(
            header, text="", bg=theme["bg"], fg=theme["muted"], font=font(10)
        )
        self.count_label.grid(row=0, column=2, sticky="e")

        filters = tk.Frame(self, bg=theme["bg"])
        filters.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 6))
        self.filter_buttons: Dict[str, tk.Button] = {}
        groups = [
            ("size", [("all", self.app.t("levels.all"))] + [(str(s), self.app.t("size.label", n=s)) for s in SIZES]),
            ("difficulty", [("all", self.app.t("levels.all"))] + [(d, self.app.t(f"difficulty.{d}")) for d in DIFFICULTIES]),
            ("source", [("all", self.app.t("levels.all")), ("builtin", self.app.t("levels.builtin")), ("generated", self.app.t("levels.generated"))]),
        ]
        for group, values in groups:
            row = tk.Frame(filters, bg=theme["bg"])
            row.pack(side="left", padx=(0, 16))
            for key, label in values:
                button = tk.Button(
                    row, text=label, command=lambda g=group, k=key: self._set_filter(g, k),
                    bg=theme["surface_alt"], fg=theme["text"], relief="flat", bd=0,
                    highlightthickness=0, padx=9, pady=4, font=font(10), cursor="hand2",
                    activebackground=theme["accent_soft"], activeforeground=theme["text"],
                )
                button.pack(side="left", padx=2)
                self.filter_buttons[f"{group}:{key}"] = button

        container = tk.Frame(self, bg=theme["bg"])
        container.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 8))
        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(container, bg=theme["bg"], bd=0, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = tk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.grid_frame = tk.Frame(self.canvas, bg=theme["bg"])
        self._window = self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.grid_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

        footer = tk.Frame(self, bg=theme["bg"])
        footer.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 12))
        self.random_button = self.app.make_button(
            footer, self.app.t("levels.random"), self._on_random, kind="ghost"
        )
        self.random_button.pack(side="left")
        self.generate_button = self.app.make_button(
            footer, self.app.t("levels.generate"), self._on_generate, kind="accent"
        )
        self.generate_button.pack(side="right")

        self._refresh_filters()
        self.refresh()

    def _on_frame_configure(self, _event: tk.Event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)

    def _on_wheel(self, event: tk.Event) -> None:
        if not self.winfo_exists():
            return
        delta = -1 if getattr(event, "delta", 0) > 0 else 1
        self.canvas.yview_scroll(delta * 2, "units")

    # ----------------------------------------------------------------- фильтры
    def _set_filter(self, group: str, key: str) -> None:
        if group == "size":
            self.size_filter = None if key == "all" else int(key)
        elif group == "difficulty":
            self.difficulty_filter = None if key == "all" else key
        else:
            self.source_filter = None if key == "all" else key
        self._refresh_filters()
        self.refresh()

    def _refresh_filters(self) -> None:
        theme = self.theme
        selected = {
            "size": "all" if self.size_filter is None else str(self.size_filter),
            "difficulty": "all" if self.difficulty_filter is None else self.difficulty_filter,
            "source": "all" if self.source_filter is None else self.source_filter,
        }
        for token, button in self.filter_buttons.items():
            group, key = token.split(":", 1)
            active = key == selected[group]
            button.configure(
                bg=theme["accent"] if active else theme["surface_alt"],
                fg=theme["accent_text"] if active else theme["text"],
                font=font(10, "bold" if active else "normal"),
            )

    # ------------------------------------------------------------------ список
    def refresh(self) -> None:
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self._cards.clear()
        puzzles = self.app.library.filter(
            size=self.size_filter, difficulty=self.difficulty_filter, source=self.source_filter
        )
        self.count_label.configure(text=self.app.t("levels.count", count=len(puzzles)))
        if not puzzles:
            tk.Label(
                self.grid_frame, text=self.app.t("levels.empty"), bg=self.theme["bg"],
                fg=self.theme["muted"], font=font(12),
            ).pack(pady=40)
            return
        columns = 3
        for index, puzzle in enumerate(puzzles):
            row, column = divmod(index, columns)
            card = self._make_card(puzzle)
            card.grid(row=row, column=column, padx=6, pady=6, sticky="nsew")
        for column in range(columns):
            self.grid_frame.columnconfigure(column, weight=1)

    def _make_card(self, puzzle: Puzzle) -> tk.Frame:
        theme = self.theme
        card_theme = get_theme(puzzle.palette) if puzzle.palette in ("dark", "light") else theme
        card = Card(self.grid_frame, theme, padding=12)
        body = card.body
        top = tk.Frame(body, bg=theme["surface"])
        top.pack(fill="x")
        preview = BoardPreview(top, theme, puzzle, size=76)
        preview.pack(side="left", padx=(0, 10))
        info = tk.Frame(top, bg=theme["surface"])
        info.pack(side="left", fill="both", expand=True)
        title = tk.Label(
            info, text=self.app.level_name(puzzle), bg=theme["surface"], fg=theme["text"],
            font=font(12, "bold"), anchor="w",
        )
        title.pack(fill="x")
        meta = tk.Label(
            info,
            text=f"{puzzle.rows}×{puzzle.cols} · {self.app.t(f'difficulty.{puzzle.difficulty}')}",
            bg=theme["surface"], fg=theme["muted"], font=font(9), anchor="w",
        )
        meta.pack(fill="x")
        best = self.app.progress.best_time(puzzle.id)
        best_label = tk.Label(
            info,
            text=self.app.t("levels.best", time=format_time(best)) if best else self.app.t("levels.start"),
            bg=theme["surface"], fg=theme["success"] if best else theme["muted"],
            font=font(9, "bold" if best else "normal"), anchor="w",
        )
        best_label.pack(fill="x")
        play = self.app.make_button(
            body, self.app.t("levels.start"), lambda p=puzzle: self.app.start_level(p),
            kind="accent", size=10, padx=10, pady=4,
        )
        play.pack(fill="x", pady=(8, 0))
        self._cards.append(
            {
                "puzzle": puzzle,
                "card": card,
                "title": title,
                "meta": meta,
                "best": best_label,
                "play": play,
                "preview": preview,
            }
        )
        return card

    # -------------------------------------------------------------- действия
    def _on_random(self) -> None:
        puzzles = self.app.library.filter(
            size=self.size_filter, difficulty=self.difficulty_filter, source=self.source_filter
        )
        if not puzzles:
            return
        import random

        self.app.start_level(random.choice(puzzles))

    def _on_generate(self) -> None:
        """Сгенерировать уровень под текущие фильтры и сразу начать игру."""
        size = self.size_filter or self.app.quick_size
        difficulty = self.difficulty_filter or self.app.quick_difficulty
        puzzle = self.app.generate_level(size, difficulty)
        if puzzle is None:
            self.app.show_toast(self.app.t("levels.empty"))
            return
        self.app.show_toast(self.app.t("levels.new_generated"))
        self.app.start_level(puzzle)

    # ----------------------------------------------------------- тема и язык
    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["bg"])
        self.canvas.configure(bg=theme["bg"])
        self.grid_frame.configure(bg=theme["bg"])
        self._refresh_filters()
        self.refresh()

    def apply_language(self) -> None:
        self.title_label.configure(text=self.app.t("levels.title"))
        self.back_button.configure(text=self.app.t("game.menu"))
        self.random_button.configure(text=self.app.t("levels.random"))
        self.generate_button.configure(text=self.app.t("levels.generate"))
        self.refresh()

    def destroy(self) -> None:
        try:
            self.canvas.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass
        super().destroy()
