"""Игровой экран: поле, подсказки строк и столбцов, панель управления.

Поле рисуется на Canvas: линии сетки, закрашенные клетки, крестики,
подсветка ошибок и выделение активной линии. Ввод:
* ЛКМ — цикл пусто → закрашено → крестик → пусто;
* ПКМ — крестик (и обратно в пусто);
* перетаскивание ЛКМ — рисование подряд;
* стрелки — перемещение курсора, пробел — цикл, Backspace — отмена.

Состояние хранит core.grid.Board, подсказки — ai.hints, экран только
отображает и передаёт события.
"""
from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# При запуске файла напрямую (python ui/game_window.py) Python кладёт в
# sys.path каталог ui/, а не корень проекта: импорты ai, core, config не
# находятся. Через пакетный импорт или точку входа корень уже в sys.path.
if __package__ in (None, ""):
    _ROOT = Path(__file__).resolve().parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))

from ai.hints import line_progress, reveal_best_cell, reveal_line, suggest_hint
from config import format_time, get_theme
from core.grid import Board, CellState, Puzzle
from ui import Card, font, mix
from ui.layout import layout_metrics


class GameWindow(tk.Frame):
    """Экран одной партии."""

    def __init__(
        self,
        master: tk.Misc,
        app: Any,
        puzzle: Puzzle,
        theme: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        theme = theme or app.theme
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.app = app
        self.puzzle = puzzle
        self.board = Board(puzzle)
        self.theme = theme
        self.board_theme = get_theme(puzzle.palette) if puzzle.palette in ("dark", "light") else theme
        self.cell_size = app.settings.cell_size
        self.hints_used = 0
        self.errors_found = 0
        self.started_at = time.monotonic()
        self.paused = False
        self.finished = False
        self.last_hint: Optional[Any] = None
        self.highlight_hint_cells: List[Tuple[int, int]] = []
        self._undo_stack: List[List[List[int]]] = []
        self._timer_job: Optional[str] = None
        self._drag_mode: Optional[CellState] = None
        self._drag_last: Optional[Tuple[int, int]] = None
        self._cursor: Tuple[int, int] = (0, 0)
        self._tick_errors: List[Tuple[int, int]] = []
        # Геометрия последней отрисовки: пересчитывается только при полной
        # перерисовке, чтобы движение мыши не дёргало update_idletasks.
        self._last_metrics: Optional[Dict[str, float]] = None
        # Элементы подсветки строки и столбца: живут между перерисовками,
        # движение мыши только двигает их — доска не пересоздаётся.
        self._row_hl: Optional[int] = None
        self._col_hl: Optional[int] = None
        # Защита от повторного входа: update_idletasks может выполнить
        # отложенный <Configure> и вызвать отрисовку внутри отрисовки.
        self._drawing = False
        self._draw_pending = False

        self._build_layout()
        self.bind("<Configure>", self._on_resize)
        self._bind_hotkeys()
        self.after(50, self._take_focus)
        self._start_timer()
        self._draw_all()

    # ------------------------------------------------------------------ сборка
    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        theme = self.theme

        header = tk.Frame(self, bg=theme["bg"])
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 4))
        header.columnconfigure(1, weight=1)
        self.back_button = self._button(header, "game.menu", self._on_back, kind="ghost", width=9)
        self.back_button.grid(row=0, column=0, sticky="w")
        self.title_label = tk.Label(
            header, text=self._title_text(), bg=theme["bg"], fg=theme["text"],
            font=font(18, "bold"), anchor="center",
        )
        self.title_label.grid(row=0, column=1)
        self.stats_frame = tk.Frame(header, bg=theme["bg"])
        self.stats_frame.grid(row=0, column=2, sticky="e")
        self.timer_label = tk.Label(
            self.stats_frame, text="00:00", bg=theme["bg"], fg=theme["muted"],
            font=font(13, "bold"), width=7, anchor="e",
        )
        self.timer_label.pack(side="left", padx=(0, 12))

        self.body = tk.Frame(self, bg=theme["bg"])
        self.body.grid(row=1, column=0, sticky="nsew", padx=18, pady=4)
        self.body.columnconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            self.body, bg=theme["bg"], bd=0, highlightthickness=0, cursor="crosshair"
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Button-1>", self._on_button1)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_button3)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

        footer = tk.Frame(self, bg=theme["bg"])
        footer.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 14))
        for index in range(7):
            footer.columnconfigure(index, weight=1)
        self.buttons: Dict[str, tk.Button] = {}
        specs = [
            ("hint", "game.hint_logic", self._on_hint, "accent"),
            ("cell", "game.hint_cell", self._on_reveal_cell, "ghost"),
            ("check", "game.check", self._on_check, "ghost"),
            ("undo", "game.undo", self._on_undo, "ghost"),
            ("clear", "game.clear", self._on_clear, "ghost"),
            ("restart", "game.restart", self._on_restart, "ghost"),
            ("pause", "game.pause", self.toggle_pause, "ghost"),
        ]
        for index, (key, label_key, command, kind) in enumerate(specs):
            button = self._button(footer, label_key, command, kind=kind)
            button.grid(row=0, column=index, sticky="ew", padx=3)
            self.buttons[key] = button

        self.status_label = tk.Label(
            self, text="", bg=theme["bg"], fg=theme["muted"], font=font(11), anchor="w"
        )
        self.status_label.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 10))
        self._status_job: Optional[str] = None

    def _button(
        self,
        master: tk.Misc,
        text_key: str,
        command: Callable[[], None],
        kind: str = "ghost",
        width: int = 0,
    ) -> tk.Button:
        theme = self.theme
        if kind == "accent":
            bg, fg = theme["accent"], theme["accent_text"]
        else:
            bg, fg = theme["surface_alt"], theme["text"]
        button = tk.Button(
            master,
            text=self.app.t(text_key),
            command=command,
            bg=bg,
            fg=fg,
            activebackground=mix(bg, theme["text"], 0.15),
            activeforeground=fg,
            font=font(11, "bold" if kind == "accent" else "normal"),
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=10,
            pady=6,
            cursor="hand2",
        )
        button.text_key = text_key  # type: ignore[attr-defined]
        button.kind = kind  # type: ignore[attr-defined]
        if width:
            button.configure(width=width)
        return button

    # ---------------------------------------------------------------- заголовок
    def _title_text(self) -> str:
        name = self.app.level_name(self.puzzle)
        return self.app.t("game.level", name=name)

    def _status(self, key: str, seconds: float = 3.2, **params: object) -> None:
        try:
            self.status_label.configure(text=self.app.t(key, **params))
        except Exception:
            self.status_label.configure(text=key)
        if self._status_job is not None:
            try:
                self.after_cancel(self._status_job)
            except tk.TclError:
                pass
        if seconds > 0:
            self._status_job = self.after(int(seconds * 1000), lambda: self.status_label.configure(text=""))

    # ------------------------------------------------------------------ таймер
    def elapsed(self) -> float:
        return max(0.0, time.monotonic() - self.started_at)

    def _start_timer(self) -> None:
        self._update_timer()

    def _update_timer(self) -> None:
        if self.finished:
            return
        if self.app.settings.show_timer and not self.paused:
            self.timer_label.configure(text=format_time(self.elapsed()))
        elif not self.app.settings.show_timer:
            self.timer_label.configure(text=self.app.t("game.off_timer"))
        self._timer_job = self.after(250, self._update_timer)

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        if paused:
            self._paused_at = time.monotonic()
        elif getattr(self, "_paused_at", None):
            self.started_at += time.monotonic() - self._paused_at
        self._draw_all()

    # ---------------------------------------------------------------- геометрия
    def _metrics(self, refresh: bool = True) -> Dict[str, float]:
        """Геометрия поля; сам расчёт — в ui.layout (проверяется тестами).

        ``refresh=False`` отдаёт геометрию последней отрисовки: движение мыши
        не должно вызывать ``update_idletasks`` на каждое событие.
        """
        if not refresh and self._last_metrics is not None:
            return self._last_metrics
        # Сброс очереди Tk до удаления элементов: иначе Tk успевает показать
        # пустой холст и поле мигает.
        self.canvas.update_idletasks()
        metrics = layout_metrics(
            self.canvas.winfo_width(),
            self.canvas.winfo_height(),
            self.puzzle.rows,
            self.puzzle.cols,
            self.puzzle.row_clues,
            self.puzzle.col_clues,
            self.cell_size,
        )
        result = {
            "width": metrics.width,
            "height": metrics.height,
            "cell": metrics.cell,
            "clue_w": metrics.clue_w,
            "clue_h": metrics.clue_h,
            "origin_x": metrics.origin_x,
            "origin_y": metrics.origin_y,
            "clue_size": metrics.clue_size,
        }
        self._last_metrics = result
        return result

    def _cell_at(self, x: float, y: float) -> Optional[Tuple[int, int]]:
        m = self._metrics(refresh=False)
        col = int((x - m["origin_x"]) // m["cell"])
        row = int((y - m["origin_y"]) // m["cell"])
        if 0 <= row < self.puzzle.rows and 0 <= col < self.puzzle.cols:
            return row, col
        return None

    # ------------------------------------------------------------------ отрисовка
    def _draw_all(self) -> None:
        self._draw_board()

    def _draw_board(self) -> None:
        # update_idletasks() может выполнить отложенный <Configure> и вызвать
        # _on_resize → _draw_board заново. Повторный вход внутрь отрисовки
        # испортил бы поле: пропускаем вложенный вызов, внешний дорисует всё.
        if self._drawing:
            self._draw_pending = True
            return
        self._drawing = True
        try:
            self._draw_board_inner()
        finally:
            self._drawing = False
        if self._draw_pending:
            self._draw_pending = False
            # Один отложенный вызов: размер уже изменился, пересчитываем.
            self.after_idle(self._draw_board)

    def _draw_board_inner(self) -> None:
        theme = self.theme
        board_theme = get_theme(self.puzzle.palette) if self.puzzle.palette in ("dark", "light") else theme
        # Геометрию — до удаления элементов. update_idletasks внутри _metrics()
        # показывает холст, поэтому сначала сброс очереди, затем удаление.
        m = self._metrics()
        self.canvas.delete("all")
        cell = m["cell"]
        ox, oy = m["origin_x"], m["origin_y"]
        rows, cols = self.puzzle.rows, self.puzzle.cols
        clue_w, clue_h = m["clue_w"], m["clue_h"]
        clue_font = font(max(9, int(cell * 0.34)))
        clue_font_bold = font(max(9, int(cell * 0.34)), "bold")

        # Фон поля.
        self.canvas.create_rectangle(
            ox, oy, ox + cell * cols, oy + cell * rows,
            fill=board_theme["cell_bg"], outline="",
        )
        # Подсветка активной строки/столбца. Храним id: движение мыши
        # двигает эти два прямоугольника, не пересоздавая доску.
        active_row, active_col = self._cursor
        self._row_hl = self.canvas.create_rectangle(
            ox, oy + active_row * cell, ox + cell * cols, oy + (active_row + 1) * cell,
            fill=mix(board_theme["cell_bg"], board_theme["accent_soft"], 0.22), outline="",
        )
        self._col_hl = self.canvas.create_rectangle(
            ox + active_col * cell, oy, ox + (active_col + 1) * cell, oy + cell * rows,
            fill=mix(board_theme["cell_bg"], board_theme["accent_soft"], 0.14), outline="",
        )

        # Клетки.
        for r in range(rows):
            for c in range(cols):
                x0, y0 = ox + c * cell, oy + r * cell
                state = self.board.grid[r][c]
                error = (r, c) in self._tick_errors
                if state == CellState.FILLED:
                    color = board_theme["danger"] if error else board_theme["cell_filled"]
                    self.canvas.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill=color, outline="")
                elif state == CellState.MARK:
                    pad = cell * 0.3
                    self.canvas.create_line(
                        x0 + pad, y0 + pad, x0 + cell - pad, y0 + cell - pad,
                        fill=board_theme["cell_mark"], width=max(1, int(cell * 0.06)),
                    )
                    self.canvas.create_line(
                        x0 + pad, y0 + cell - pad, x0 + cell - pad, y0 + pad,
                        fill=board_theme["cell_mark"], width=max(1, int(cell * 0.06)),
                    )

        # Подсказка: подсветка клеток.
        for r, c in self.highlight_hint_cells:
            self.canvas.create_rectangle(
                ox + c * cell + 2, oy + r * cell + 2,
                ox + (c + 1) * cell - 2, oy + (r + 1) * cell - 2,
                outline=theme["warning"], width=2,
            )

        # Сетка.
        for c in range(cols + 1):
            is_major = c % 5 == 0 or c == cols
            x = ox + c * cell
            self.canvas.create_line(
                x, oy, x, oy + cell * rows,
                fill=board_theme["grid_line_strong"] if is_major else board_theme["grid_line"],
                width=2 if is_major else 1,
            )
        for r in range(rows + 1):
            is_major = r % 5 == 0 or r == rows
            y = oy + r * cell
            self.canvas.create_line(
                ox, y, ox + cell * cols, y,
                fill=board_theme["grid_line_strong"] if is_major else board_theme["grid_line"],
                width=2 if is_major else 1,
            )

        # Подсказки строк.
        clue_size = m["clue_size"]
        for r, clue in enumerate(self.puzzle.row_clues):
            solved = line_progress(self.board, "row", r)
            color = board_theme["clue_done"] if solved else board_theme["clue"]
            values = clue or (0,)
            start_x = ox - 8 - (len(values) - 1) * clue_size
            for index, value in enumerate(values):
                self.canvas.create_text(
                    start_x + index * clue_size, oy + r * cell + cell / 2,
                    text=str(value), fill=color,
                    font=clue_font_bold if solved else clue_font, anchor="center",
                )
        # Подсказки столбцов.
        for c, clue in enumerate(self.puzzle.col_clues):
            solved = line_progress(self.board, "col", c)
            color = board_theme["clue_done"] if solved else board_theme["clue"]
            values = clue or (0,)
            start_y = oy - 8 - (len(values) - 1) * clue_size
            for index, value in enumerate(values):
                self.canvas.create_text(
                    ox + c * cell + cell / 2, start_y + index * clue_size,
                    text=str(value), fill=color,
                    font=clue_font_bold if solved else clue_font, anchor="center",
                )

        # Пауза.
        if self.paused:
            self.canvas.create_rectangle(
                ox, oy, ox + cell * cols, oy + cell * rows,
                fill=theme["overlay"], stipple="gray50", outline="",
            )
            self.canvas.create_text(
                ox + cell * cols / 2, oy + cell * rows / 2,
                text=self.app.t("game.paused_body"), fill=theme["text"],
                font=font(max(14, int(cell * 0.6)), "bold"),
            )

    # ------------------------------------------------------------------- ввод
    def _push_undo(self) -> None:
        self._undo_stack.append(self.board.snapshot())
        if len(self._undo_stack) > 200:
            self._undo_stack.pop(0)

    def _apply_cell(self, row: int, col: int, mode: str) -> None:
        puzzle = self.puzzle
        if mode == "cycle":
            self._push_undo()
            self.board.toggle(row, col)
            self.app.play("click")
        elif mode == "mark":
            self._push_undo()
            state = self.board.get(row, col)
            self.board.paint(row, col, CellState.EMPTY if state == CellState.MARK else CellState.MARK)
            self.app.play("mark")
        elif mode == "fill":
            self._push_undo()
            state = self.board.get(row, col)
            self.board.paint(row, col, CellState.FILLED if state != CellState.FILLED else CellState.EMPTY)
            self.app.play("fill")
        self._after_change(row, col)

    def _after_change(self, row: int, col: int) -> None:
        if self.app.settings.check_errors:
            self._tick_errors = self.board.wrong_cells()
        if self.app.settings.auto_cross:
            changed = self.board.auto_cross_line(row, col)
            if changed:
                self._status("game.auto_crossed", seconds=1.8)
        self.highlight_hint_cells = []
        self._draw_board()
        if not self.finished and self.board.is_solved():
            self._finish()

    def _on_button1(self, event: tk.Event) -> None:
        cell = self._cell_at(event.x, event.y)
        if cell is None:
            return
        self._cursor = cell
        mode = "mark" if self.app.mark_mode else "cycle"
        self._drag_mode = "fill" if not self.app.mark_mode else "mark"
        self._drag_last = cell
        state = self.board.get(*cell)
        if not self.app.mark_mode:
            # При протяжке рисуем тем же состоянием, что получилось первым кликом.
            if state == CellState.EMPTY:
                self._drag_mode = "fill"
            elif state == CellState.FILLED:
                self._drag_mode = "mark"
            else:
                self._drag_mode = "clear"
        self._apply_cell(cell[0], cell[1], mode)

    def _on_drag(self, event: tk.Event) -> None:
        cell = self._cell_at(event.x, event.y)
        if cell is None or cell == self._drag_last or self._drag_mode is None:
            return
        self._drag_last = cell
        self._cursor = cell
        mode = self._drag_mode
        if mode == "clear":
            self._push_undo()
            self.board.paint(cell[0], cell[1], CellState.EMPTY)
        elif mode == "fill":
            self._push_undo()
            self.board.paint(cell[0], cell[1], CellState.FILLED)
            self.app.play("fill")
        else:
            self._push_undo()
            self.board.paint(cell[0], cell[1], CellState.MARK)
            self.app.play("mark")
        self._after_change(cell[0], cell[1])

    def _on_release(self, _event: tk.Event) -> None:
        self._drag_mode = None
        self._drag_last = None

    def _on_button3(self, event: tk.Event) -> None:
        cell = self._cell_at(event.x, event.y)
        if cell is not None:
            self._cursor = cell
            self._apply_cell(cell[0], cell[1], "mark")
            return
        # Правый клик по подсказке открывает эту линию целиком (стоит подсказку).
        target = self._clue_at(event.x, event.y)
        if target is not None and not self.paused and not self.finished:
            self._push_undo()
            orientation, index = target
            result = reveal_line(self.board, orientation, index)
            if result.found:
                self.hints_used += 1
                self._after_change(
                    result.cells[0][0] if result.cells else 0,
                    result.cells[0][1] if result.cells else 0,
                )
                self._status("hint.line", seconds=2.5)

    def _clue_at(self, x: float, y: float) -> Optional[Tuple[str, int]]:
        """Какая подсказка находится под курсором."""
        m = self._metrics(refresh=False)
        cell = m["cell"]
        ox, oy = m["origin_x"], m["origin_y"]
        clue_size = m["clue_size"]
        if x < ox and oy <= y < oy + cell * self.puzzle.rows:
            row = int((y - oy) // cell)
            return ("row", row) if 0 <= row < self.puzzle.rows else None
        if y < oy and ox <= x < ox + cell * self.puzzle.cols:
            col = int((x - ox) // cell)
            return ("col", col) if 0 <= col < self.puzzle.cols else None
        return None

    def _on_motion(self, event: tk.Event) -> None:
        cell = self._cell_at(event.x, event.y)
        if cell is not None and cell != self._cursor:
            self._cursor = cell
            self._move_highlight(*cell)

    def _move_highlight(self, row: int, col: int) -> None:
        """Переставить подсветку строки и столбца — без перерисовки поля."""
        m = self._metrics(refresh=False)
        cell, ox, oy = m["cell"], m["origin_x"], m["origin_y"]
        rows, cols = self.puzzle.rows, self.puzzle.cols
        if self._row_hl is not None:
            self.canvas.coords(
                self._row_hl,
                ox, oy + row * cell, ox + cell * cols, oy + (row + 1) * cell,
            )
        if self._col_hl is not None:
            self.canvas.coords(
                self._col_hl,
                ox + col * cell, oy, ox + (col + 1) * cell, oy + cell * rows,
            )

    def _on_leave(self, _event: tk.Event) -> None:
        pass

    # -------------------------------------------------------- пауза и клавиши
    def _take_focus(self) -> None:
        """Забрать фокус: без него не срабатывают клавиши на поле."""
        try:
            self.focus_set()
            self.canvas.focus_set()
        except tk.TclError:
            pass

    def _bind_hotkeys(self) -> None:
        bindings = {
            "<Key-h>": self._on_hint,
            "<Key-H>": self._on_hint,
            "<Key-r>": self._on_reveal_cell,
            "<Key-R>": self._on_reveal_cell,
            "<Key-c>": self._on_check,
            "<Key-C>": self._on_check,
            "<Key-space>": self.toggle_pause,
            "<Control-z>": self._on_undo,
            "<Control-Z>": self._on_undo,
        }
        for sequence, handler in bindings.items():
            self.bind(sequence, lambda _event, fn=handler: fn())

    def toggle_pause(self) -> None:
        """Пауза: останавливает таймер и блокирует ввод до продолжения."""
        if self.finished:
            return
        self.set_paused(not self.paused)
        key = "game.pause" if not self.paused else "game.resume"
        button = self.buttons.get("pause")
        if button is not None:
            button.configure(text=self.app.t(key))

    # ------------------------------------------------------------------ кнопки
    def _on_hint(self) -> None:
        if self.paused or self.finished:
            return
        hint = suggest_hint(self.board)
        if not hint.found:
            self._status("game.hint_unavailable", seconds=4.0)
            self.app.play("error")
            self.highlight_hint_cells = []
            self._draw_board()
            return
        self.hints_used += 1
        self.highlight_hint_cells = hint.cells
        self._cursor = hint.cells[0]
        self._draw_board()
        self._status(
            hint.message_key, seconds=4.5,
            index=hint.message_params.get("index", ""), clue=hint.message_params.get("clue", ""),
        )
        self.app.play("mark")

    def _on_reveal_cell(self) -> None:
        if self.paused or self.finished:
            return
        result = reveal_best_cell(self.board)
        if not result.found:
            self._status("game.hint_unavailable", seconds=4.0)
            return
        self._push_undo()
        self.hints_used += 1
        row, col = result.cells[0]
        self._cursor = (row, col)
        self.highlight_hint_cells = [(row, col)]
        self._after_change(row, col)
        self._status(result.message_key, seconds=2.5)

    def _on_check(self) -> None:
        if self.paused or self.finished:
            return
        wrong = self.board.wrong_cells()
        self._tick_errors = wrong
        self.errors_found += len(wrong)
        self._draw_board()
        if wrong:
            self.app.play("error")
            self._status("game.errors_found", seconds=3.5, count=len(wrong))
        else:
            self._status("game.no_errors", seconds=2.5)
            self.app.play("mark")

    def _on_undo(self) -> None:
        if not self._undo_stack or self.finished:
            return
        snapshot = self._undo_stack.pop()
        self.board.restore(snapshot)
        self._tick_errors = self.board.wrong_cells() if self.app.settings.check_errors else []
        self.highlight_hint_cells = []
        self._draw_board()
        self.app.play("click")

    def _on_clear(self) -> None:
        if not self._confirm("game.confirm_clear"):
            return
        self._push_undo()
        self.board.clear()
        self._tick_errors = []
        self.highlight_hint_cells = []
        self._draw_board()

    def _on_restart(self) -> None:
        if not self._confirm("game.confirm_restart"):
            return
        self._push_undo()
        self.board.clear()
        self._tick_errors = []
        self.highlight_hint_cells = []
        self.started_at = time.monotonic()
        self.hints_used = 0
        self.errors_found = 0
        self.finished = False
        self._draw_board()
        self.app.play("click")

    def _on_back(self) -> None:
        if self.finished or self._confirm("game.confirm_menu"):
            self.app.show_menu()

    def _confirm(self, key: str) -> bool:
        from tkinter import messagebox

        return bool(messagebox.askyesno(
            self.app.t("app.title"), self.app.t(key), parent=self.winfo_toplevel()
        ))

    # ------------------------------------------------------------------ финал
    def _finish(self) -> None:
        self.finished = True
        seconds = self.elapsed()
        best = self.app.progress.record(self.puzzle.id, seconds, self.hints_used, self.errors_found)
        self.app.progress.set_last(self.puzzle.id)
        self.app.play("win")
        self._draw_board()
        self._show_solved(seconds, best)

    def _show_solved(self, seconds: float, best: bool) -> None:
        theme = self.theme
        overlay = tk.Frame(self, bg=theme["overlay"])
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        card = Card(overlay, theme, padding=26)
        card.place(relx=0.5, rely=0.5, anchor="center")
        body = card.body
        tk.Label(
            body, text=self.app.t("game.solved_title"), bg=theme["surface"],
            fg=theme["accent"], font=font(22, "bold"),
        ).pack(pady=(0, 8))
        tk.Label(
            body,
            text=self.app.t(
                "game.solved_body", time=format_time(seconds),
                hints=self.hints_used, errors=self.errors_found,
            ),
            bg=theme["surface"], fg=theme["text"], font=font(12),
        ).pack(pady=(0, 6))
        if best:
            tk.Label(
                body, text=self.app.t("game.solved_best"), bg=theme["surface"],
                fg=theme["success"], font=font(11, "bold"),
            ).pack(pady=(0, 10))
        row = tk.Frame(body, bg=theme["surface"])
        row.pack(pady=(10, 0))
        next_level = self.app.library.next_level(self.puzzle.id)

        def close() -> None:
            overlay.destroy()

        def again() -> None:
            overlay.destroy()
            self.app.start_level(self.puzzle)

        def go_next() -> None:
            overlay.destroy()
            if next_level is not None:
                self.app.start_level(next_level)
            else:
                self.app.show_menu()

        buttons = []
        if next_level is not None:
            buttons.append((self.app.t("game.next_level"), go_next, "accent"))
        buttons.append((self.app.t("game.again"), again, "ghost"))
        buttons.append((self.app.t("game.close"), close, "ghost"))
        for label, command, kind in buttons:
            bg = theme["accent"] if kind == "accent" else theme["surface_alt"]
            fg = theme["accent_text"] if kind == "accent" else theme["text"]
            tk.Button(
                row, text=label, command=command, bg=bg, fg=fg,
                activebackground=mix(bg, theme["text"], 0.15), activeforeground=fg,
                relief="flat", bd=0, highlightthickness=0, padx=14, pady=7,
                font=font(11, "bold" if kind == "accent" else "normal"), cursor="hand2",
            ).pack(side="left", padx=4)

    # ------------------------------------------------------------- тема и язык
    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["bg"])
        for widget in (self.body, self.canvas):
            widget.configure(bg=theme["bg"])
        self.title_label.configure(bg=theme["bg"], fg=theme["text"], font=font(18, "bold"))
        self.timer_label.configure(bg=theme["bg"], fg=theme["muted"])
        self.status_label.configure(bg=theme["bg"], fg=theme["muted"])
        self.stats_frame.configure(bg=theme["bg"])
        self.title_label.master.configure(bg=theme["bg"])
        self.back_button.master.configure(bg=theme["bg"])
        for button in list(self.buttons.values()) + [self.back_button]:
            kind = getattr(button, "kind", "ghost")
            bg = theme["accent"] if kind == "accent" else theme["surface_alt"]
            fg = theme["accent_text"] if kind == "accent" else theme["text"]
            button.configure(bg=bg, fg=fg, activebackground=mix(bg, theme["text"], 0.15), activeforeground=fg)
        self._draw_board()

    def apply_language(self) -> None:
        self.title_label.configure(text=self._title_text())
        self.back_button.configure(text=self.app.t("game.menu"))
        for button in self.buttons.values():
            button.configure(text=self.app.t(getattr(button, "text_key", "")))
        self._draw_board()

    def _on_resize(self, _event: tk.Event) -> None:
        if not self.finished:
            self._draw_board()

    def destroy(self) -> None:
        if self._timer_job is not None:
            try:
                self.after_cancel(self._timer_job)
            except tk.TclError:
                pass
        super().destroy()


if __name__ == "__main__":
    # Экрану нужны настройки, звук и библиотека уровней — всё это держит
    # App. Поэтому прямой запуск файла открывает игру целиком.
    # Импорт внутри guard: иначе получился бы круговой импорт ui.app ↔ ui.game_window.
    from ui.app import run

    run()
