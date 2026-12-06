"""Игровой экран трёхмерного кроссворда: вращаемый куб и скалывание блоков.

Правила: закрашенные блоки остаются на месте, пустые игрок скалывает.
Скалывать можно только блок с открытой гранью — так внутренние клетки
появляются по мере разбора. Подсказка линии напечатана на грани блока,
который заканчивает линию со стороны зрителя.

Ввод:
* ЛКМ по блоку — сколоть; ЛКМ по неверно сколотому — вернуть;
* перетаскивание ЛКМ — поворот куба;
* двойной клик по грани — довернуть грань прямо к зрителю;
* ПКМ — вернуть последний сколотый блок;
* стрелки — поворот, F — грань, R — изометрия, H — подсказка,
  Backspace/Ctrl+Z — отмена, пробел — пауза.
"""
from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# При запуске файла напрямую (python ui/game_window_3d.py) Python кладёт в
# sys.path каталог ui/, а не корень проекта: импорты ai, core, config не
# находятся. Через пакетный импорт или точку входа корень уже в sys.path.
if __package__ in (None, ""):
    _ROOT = Path(__file__).resolve().parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))

from ai.hints3d import chips_left, reveal_cell3d, reveal_line3d, suggest_hint3d
from config import format_time, get_theme
from core.grid3d import AXES, Board3D, Cell3D, Puzzle3D
from ui import Card, font, mix
from ui.render3d import (
    ISO_PITCH,
    ISO_YAW,
    Camera,
    Scene,
    build_scene,
    cell_clues,
    clamp_pitch,
    clue_text,
    face_fill,
    fit_camera,
    shade_color,
    shortest_turn,
    snap_angles,
    text_colors,
)

ROTATE_STEP = 0.26
DRAG_SENSITIVITY = 0.011
CLICK_DELAY_MS = 190
ANIMATION_MS = 15
ANIMATION_FRAMES = 14


class GameWindow3D(tk.Frame):
    """Экран одной партии в трёх измерениях."""

    def __init__(
        self,
        master: tk.Misc,
        app: Any,
        puzzle: Puzzle3D,
        theme: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        theme = theme or app.theme
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.app = app
        self.puzzle = puzzle
        self.board = Board3D(puzzle)
        self.theme = theme
        self.board_theme = get_theme(puzzle.palette) if puzzle.palette in ("dark", "light") else theme

        self.yaw = ISO_YAW
        self.pitch = ISO_PITCH
        self.hover_cell: Optional[Tuple[int, int, int]] = None
        self.hint_cells: List[Tuple[int, int, int]] = []
        self.wrong_cells: List[Tuple[int, int, int]] = []
        self.hints_used = 0
        self.errors_found = 0
        self.started_at = time.monotonic()
        self.paused = False
        self.finished = False
        self._chip_log: List[Tuple[int, int, int]] = []
        self._undo_stack: List[List[List[List[int]]]] = []
        self._camera: Optional[Camera] = None
        self._scene: Optional[Scene] = None
        self._press: Optional[Tuple[int, int]] = None
        self._dragged = False
        self._last_drag_draw = 0.0
        self._click_job: Optional[str] = None
        self._last_click: Optional[Tuple[float, Tuple[int, int, int]]] = None
        self._anim_job: Optional[str] = None
        self._timer_job: Optional[str] = None
        self._status_job: Optional[str] = None
        self._flash_job: Optional[str] = None

        self._build_layout()
        self.bind("<Configure>", self._on_resize)
        self._bind_hotkeys()
        self.after(60, self._take_focus)
        self._start_timer()
        self._draw_board()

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
            self.body, bg=theme["bg"], bd=0, highlightthickness=0, cursor="hand2"
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)

        self.side = tk.Frame(self.body, bg=theme["bg"], width=238)
        self.side.grid(row=0, column=1, sticky="ns", padx=(12, 0))
        self.side.grid_propagate(False)
        self._build_side()

        footer = tk.Frame(self, bg=theme["bg"])
        footer.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 6))
        for index in range(5):
            footer.columnconfigure(index, weight=1)
        self.buttons: Dict[str, tk.Button] = {}
        specs = [
            ("hint", "game.hint_logic", self._on_hint, "accent"),
            ("cell", "game.hint_cell", self._on_reveal_cell, "ghost"),
            ("check", "game.check", self._on_check, "ghost"),
            ("undo", "game.undo", self._on_undo, "ghost"),
            ("restart", "game.restart", self._on_restart, "ghost"),
            ("left", "game3d.rotate_left", lambda: self.rotate(-ROTATE_STEP), "ghost"),
            ("right", "game3d.rotate_right", lambda: self.rotate(ROTATE_STEP), "ghost"),
            ("snap", "game3d.snap", self.snap_to_view, "ghost"),
            ("iso", "game3d.iso", self.reset_view, "ghost"),
            ("pause", "game.pause", self.toggle_pause, "ghost"),
        ]
        for index, (key, label_key, command, kind) in enumerate(specs):
            button = self._button(footer, label_key, command, kind=kind)
            row, column = divmod(index, 5)
            button.grid(row=row, column=column, sticky="ew", padx=3, pady=2)
            self.buttons[key] = button
        self._fit_toolbar()

        self.status_label = tk.Label(
            self, text="", bg=theme["bg"], fg=theme["muted"], font=font(11), anchor="w"
        )
        self.status_label.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 8))

    def _build_side(self) -> None:
        theme = self.theme
        card = Card(self.side, theme, padding=14)
        card.pack(fill="both", expand=True)
        body = card.body
        self.side_card = card

        tk.Label(
            body, text=self.app.t("game3d.clue_title"), bg=theme["surface"],
            fg=theme["text"], font=font(12, "bold"), anchor="w",
        ).pack(fill="x")
        self.hover_hint = tk.Label(
            body, text=self.app.t("game3d.hover_hint"), bg=theme["surface"],
            fg=theme["muted"], font=font(9), anchor="w", justify="left", wraplength=200,
        )
        self.hover_hint.pack(fill="x", pady=(2, 10))

        self.clue_rows: Dict[str, Dict[str, Any]] = {}
        for axis in AXES:
            row = tk.Frame(body, bg=theme["surface"])
            row.pack(fill="x", pady=2)
            chip = tk.Label(
                row, text=axis.upper(), bg=theme["surface_alt"], fg=theme["accent"],
                font=font(10, "bold"), width=2,
            )
            chip.pack(side="left")
            value = tk.Label(
                row, text="—", bg=theme["surface"], fg=theme["text"],
                font=font(12, "bold"), anchor="w",
            )
            value.pack(side="left", padx=(8, 0), fill="x", expand=True)
            self.clue_rows[axis] = {"chip": chip, "value": value}

        separator = tk.Frame(body, bg=theme["grid_line"], height=1)
        separator.pack(fill="x", pady=(12, 10))

        self.progress_label = tk.Label(
            body, text="", bg=theme["surface"], fg=theme["text"],
            font=font(11, "bold"), anchor="w",
        )
        self.progress_label.pack(fill="x")
        self.lines_label = tk.Label(
            body, text="", bg=theme["surface"], fg=theme["muted"],
            font=font(10), anchor="w",
        )
        self.lines_label.pack(fill="x", pady=(2, 8))
        self.controls_label = tk.Label(
            body, text=self.app.t("game3d.controls"), bg=theme["surface"],
            fg=theme["muted"], font=font(9), anchor="w", justify="left", wraplength=200,
        )
        self.controls_label.pack(fill="x", pady=(6, 0))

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
            padx=8,
            pady=5,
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
        self._draw_board()

    def toggle_pause(self) -> None:
        if self.finished:
            return
        self.set_paused(not self.paused)
        button = self.buttons.get("pause")
        if button is not None:
            key = "game.pause" if not self.paused else "game.resume"
            button.configure(text=self.app.t(key))

    # ---------------------------------------------------------------- геометрия
    def _canvas_size(self) -> Tuple[float, float]:
        self.canvas.update_idletasks()
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1 or height <= 1:
            width, height = 820.0, 560.0
        return float(width), float(height)

    def camera(self) -> Camera:
        width, height = self._canvas_size()
        return fit_camera(self.puzzle.size, width, height, self.yaw, self.pitch, margin=0.8)

    def _clue_font_size(self, camera: Camera) -> int:
        return int(max(8, min(17, camera.scale * 0.24)))

    # ------------------------------------------------------------------ отрисовка
    def _draw_board(self, with_clues: bool = True) -> None:
        theme = self.theme
        board_theme = self.board_theme
        self.canvas.delete("all")
        camera = self.camera()
        self._camera = camera
        base_font = self._clue_font_size(camera)
        scene = build_scene(
            self.puzzle,
            self.board,
            camera,
            base_font=base_font,
            wrong_cells=self.wrong_cells,
            hint_cells=self.hint_cells,
        )
        self._scene = scene
        line_width = 1 if camera.scale < 55 else 2

        for face in scene.faces:
            if face.kind == "wrong":
                self.canvas.create_polygon(
                    [coord for point in face.quad for coord in point],
                    fill="", outline=theme["danger"], width=max(2, line_width + 1),
                )
                continue
            if face.kind == "hint":
                self.canvas.create_polygon(
                    [coord for point in face.quad for coord in point],
                    fill="", outline=theme["warning"], width=3,
                )
                continue
            fill = face_fill(board_theme, face.normal, "solid")
            self.canvas.create_polygon(
                [coord for point in face.quad for coord in point],
                fill=fill,
                outline=shade_color(fill, 0.78),
                width=line_width,
            )
            if with_clues and face.drawable_clue():
                fg, shadow = text_colors(board_theme, fill)
                if face.clue_done:
                    fg = board_theme["success"]
                    shadow = "#173b2b"
                elif face.clue_zero:
                    fg = shade_color(fg, 0.85)
                x, y = face.clue_center
                text_font = font(face.clue_size, "bold")
                if shadow:
                    self.canvas.create_text(
                        x + 1, y + 1, text=face.clue, fill=shadow, font=text_font, anchor="center",
                    )
                self.canvas.create_text(
                    x, y, text=face.clue, fill=fg, font=text_font, anchor="center",
                )

        self._draw_hover_overlay()

        if self.paused:
            width, height = self._canvas_size()
            self.canvas.create_rectangle(
                0, 0, width, height, fill=theme["overlay"], stipple="gray50", outline="",
            )
            self.canvas.create_text(
                width / 2, height / 2, text=self.app.t("game3d.paused_body"),
                fill=theme["text"], font=font(20, "bold"),
            )
        self._update_side()

    def _draw_hover_overlay(self) -> None:
        self.canvas.delete("hover")
        if self.hover_cell is None or self._scene is None or self.paused or self.finished:
            return
        theme = self.theme
        for face in reversed(self._scene.faces):
            if face.cell != self.hover_cell:
                continue
            self.canvas.create_polygon(
                [coord for point in face.quad for coord in point],
                fill="", outline=theme["accent_soft"], width=2, tags="hover",
            )
            return

    def _update_side(self) -> None:
        clues = cell_clues(self.puzzle, self.hover_cell)
        for axis in AXES:
            label = self.clue_rows[axis]["value"]
            value = next((clue for name, clue in clues if name == axis), None)
            label.configure(text=clue_text(value) if value is not None else "—")
        total = self.puzzle.empty_count
        done = self.board.correct_chips()
        self.progress_label.configure(
            text=self.app.t("game3d.progress", done=done, total=total)
        )
        lines_done, lines_total = self.board.work_lines()
        self.lines_label.configure(
            text=self.app.t("game3d.lines", done=lines_done, total=lines_total)
        )

    # --------------------------------------------------------------------- ввод
    def _push_undo(self) -> None:
        self._undo_stack.append(self.board.snapshot())
        if len(self._undo_stack) > 200:
            self._undo_stack.pop(0)

    def _cell_under(self, x: float, y: float) -> Optional[Tuple[int, int, int]]:
        if self._scene is None:
            return None
        face = self._scene.find_face(x, y)
        if face is None:
            return None
        return face.cell

    def _face_under(self, x: float, y: float):
        if self._scene is None:
            return None
        return self._scene.find_face(x, y)

    def _on_press(self, event: tk.Event) -> None:
        self._press = (event.x, event.y)
        self._dragged = False

    def _on_drag(self, event: tk.Event) -> None:
        if self._press is None or self.finished or self.paused:
            return
        dx = event.x - self._press[0]
        dy = event.y - self._press[1]
        if not self._dragged and abs(dx) + abs(dy) < 4:
            return
        self._dragged = True
        self._stop_animation()
        self.yaw += dx * DRAG_SENSITIVITY
        self.pitch = clamp_pitch(self.pitch + dy * DRAG_SENSITIVITY)
        self._press = (event.x, event.y)
        now = time.monotonic()
        if now - self._last_drag_draw >= 0.033:
            self._last_drag_draw = now
            self._draw_board(with_clues=False)

    def _on_release(self, event: tk.Event) -> None:
        self._press = None
        if self._dragged:
            self._dragged = False
            self._draw_board()
            return
        x, y = event.x, event.y
        if self._click_job is not None:
            try:
                self.after_cancel(self._click_job)
            except tk.TclError:
                pass
        self._click_job = self.after(CLICK_DELAY_MS, lambda: self._commit_click(x, y))

    def _commit_click(self, x: float, y: float) -> None:
        self._click_job = None
        if self.paused or self.finished:
            return
        face = self._face_under(x, y)
        if face is None:
            return
        if face.kind == "wrong":
            self._push_undo()
            if self.board.restore(*face.cell):
                self.app.play("click")
                self._chip_log = [cell for cell in self._chip_log if cell != face.cell]
                self._after_change()
            return
        cell = face.cell
        if self.board.get(*cell) != Cell3D.SOLID:
            return
        if not self.board.is_exposed(*cell):
            self._status("game3d.locked", seconds=2.2)
            self.app.play("error")
            return
        self._push_undo()
        self.board.chip(*cell)
        self._chip_log.append(cell)
        self._last_click = (time.monotonic(), cell)
        if self.puzzle.solution[cell[2]][cell[1]][cell[0]]:
            self.errors_found += 1
            self.app.play("error")
        else:
            self.app.play("fill")
        self._after_change()

    def _on_double_click(self, event: tk.Event) -> None:
        """Двойной клик доворачивает грань. Скол, сделанный первым кликом
        пары, отменяется — двойной клик не должен портить фигуру."""
        if self._click_job is not None:
            try:
                self.after_cancel(self._click_job)
            except tk.TclError:
                pass
            self._click_job = None
        if self._last_click is not None:
            moment, cell = self._last_click
            self._last_click = None
            if time.monotonic() - moment < 0.7 and self.board.get(*cell) == Cell3D.CHIPPED:
                self.board.restore(*cell)
                self._chip_log = [item for item in self._chip_log if item != cell]
                self._after_change()
        face = self._face_under(event.x, event.y)
        if face is None:
            self.reset_view()
            return
        self.snap_to(face.normal)

    def _on_right_click(self, _event: tk.Event) -> None:
        if self.paused or self.finished:
            return
        while self._chip_log:
            cell = self._chip_log.pop()
            if self.board.get(*cell) == Cell3D.CHIPPED:
                self._push_undo()
                self.board.restore(*cell)
                self.app.play("mark")
                self._after_change()
                return
        self._status("game3d.nothing_to_restore", seconds=1.8)

    def _on_motion(self, event: tk.Event) -> None:
        if self.paused or self.finished:
            return
        cell = self._cell_under(event.x, event.y)
        if cell != self.hover_cell:
            self.hover_cell = cell
            self._draw_hover_overlay()
            self._update_side()

    def _on_leave(self, _event: tk.Event) -> None:
        if self.hover_cell is not None:
            self.hover_cell = None
            self.canvas.delete("hover")
            self._update_side()

    # -------------------------------------------------------------- повороты
    def rotate(self, delta: float) -> None:
        if self.finished or self.paused:
            return
        self._stop_animation()
        self.yaw += delta
        self._draw_board()

    def snap_to(self, normal: Tuple[int, int, int]) -> None:
        yaw, pitch = snap_angles(normal)
        # Доворачиваем к ближайшему эквивалентному углу, а не «через весь круг».
        target_yaw = self.yaw + shortest_turn(self.yaw, yaw)
        self._animate_to(target_yaw, pitch)

    def snap_to_view(self) -> None:
        """Довернуть к зрителю ту грань, которая видна лучше всего."""
        from ui.render3d import facing_normal

        if self._camera is None:
            self._camera = self.camera()
        self.snap_to(facing_normal(self._camera))

    def reset_view(self) -> None:
        target_yaw = self.yaw + shortest_turn(self.yaw, ISO_YAW)
        self._animate_to(target_yaw, ISO_PITCH)

    def _stop_animation(self) -> None:
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except tk.TclError:
                pass
            self._anim_job = None

    def _animate_to(self, yaw: float, pitch: float) -> None:
        self._stop_animation()
        if not self.app.settings.animations:
            self.yaw, self.pitch = yaw, pitch
            self._draw_board()
            return
        start_yaw, start_pitch = self.yaw, self.pitch
        step = {"index": 0}

        def tick() -> None:
            step["index"] += 1
            t = min(1.0, step["index"] / ANIMATION_FRAMES)
            eased = 1 - (1 - t) ** 3
            self.yaw = start_yaw + (yaw - start_yaw) * eased
            self.pitch = start_pitch + (pitch - start_pitch) * eased
            self._draw_board(with_clues=t >= 1.0)
            if t < 1.0:
                self._anim_job = self.after(ANIMATION_MS, tick)
            else:
                self._anim_job = None
                self._draw_board()

        tick()

    # -------------------------------------------------------- пауза и клавиши
    def _take_focus(self) -> None:
        try:
            self.focus_set()
            self.canvas.focus_set()
        except tk.TclError:
            pass

    def _bind_hotkeys(self) -> None:
        # Привязки строятся заново: apply_language/повторный вход не должны
        # плодить дубли, а тест может подменить обработчик и вызвать их.
        bindings = {
            "<Key-h>": self._on_hint,
            "<Key-H>": self._on_hint,
            "<Key-r>": self._on_reveal_cell,
            "<Key-R>": self._on_reveal_cell,
            "<Key-c>": self._on_check,
            "<Key-C>": self._on_check,
            "<Key-f>": self.snap_to_view,
            "<Key-F>": self.snap_to_view,
            "<Key-i>": self.reset_view,
            "<Key-I>": self.reset_view,
            "<Key-Left>": lambda: self.rotate(-ROTATE_STEP),
            "<Key-Right>": lambda: self.rotate(ROTATE_STEP),
            "<Key-Up>": lambda: self.rotate_pitch(-ROTATE_STEP),
            "<Key-Down>": lambda: self.rotate_pitch(ROTATE_STEP),
            "<Key-space>": self.toggle_pause,
            "<BackSpace>": self._on_undo,
            "<Control-z>": self._on_undo,
            "<Control-Z>": self._on_undo,
        }
        for sequence, handler in bindings.items():
            self.bind(sequence, lambda _event, fn=handler: fn())

    def rotate_pitch(self, delta: float) -> None:
        if self.finished or self.paused:
            return
        self._stop_animation()
        self.pitch = clamp_pitch(self.pitch + delta)
        self._draw_board()

    # ------------------------------------------------------------------ кнопки
    def _on_hint(self) -> None:
        if self.paused or self.finished:
            return
        hint = suggest_hint3d(self.puzzle, self.board)
        if not hint.found:
            self._status("game3d.hint_unavailable", seconds=3.5)
            self.app.play("error")
            self.hint_cells = []
            self._draw_board()
            return
        self.hints_used += 1
        self.hint_cells = list(hint.cells)
        self.hover_cell = hint.cells[0]
        self._draw_board()
        self._status(
            hint.message_key, seconds=4.5,
            clue=hint.message_params.get("clue", ""),
            count=hint.message_params.get("count", len(hint.cells)),
        )
        self.app.play("mark")

    def _on_reveal_cell(self) -> None:
        if self.paused or self.finished:
            return
        self._push_undo()
        cell, key = reveal_cell3d(self.puzzle, self.board)
        if cell is None:
            self._status("game3d.hint_unavailable", seconds=3.0)
            return
        self.hints_used += 1
        self.hover_cell = cell
        self._after_change()
        self._status(key, seconds=2.5)

    def _on_check(self) -> None:
        if self.paused or self.finished:
            return
        wrong = self.board.wrong_chips()
        self.wrong_cells = wrong
        self._draw_board()
        if wrong:
            self.app.play("error")
            self._status("game.errors_found", seconds=3.5, count=len(wrong))
        else:
            self.app.play("mark")
            self._status("game.no_errors", seconds=2.5)

    def _on_undo(self) -> None:
        if not self._undo_stack or self.finished:
            return
        snapshot = self._undo_stack.pop()
        self.board.restore_snapshot(snapshot)
        self.wrong_cells = self.board.wrong_chips() if self.app.settings.check_errors else []
        self.hint_cells = []
        self._rebuild_chip_log()
        self._draw_board()
        self.app.play("click")

    def _rebuild_chip_log(self) -> None:
        size = self.puzzle.size
        cells = [
            (x, y, z)
            for z in range(size)
            for y in range(size)
            for x in range(size)
            if self.board.get(x, y, z) == Cell3D.CHIPPED
        ]
        self._chip_log = cells

    def _on_restart(self) -> None:
        if not self._confirm("game.confirm_restart"):
            return
        self._push_undo()
        self.board.clear()
        self.wrong_cells = []
        self.hint_cells = []
        self._chip_log = []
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

    def _after_change(self) -> None:
        if self.app.settings.check_errors:
            self.wrong_cells = self.board.wrong_chips()
        self.hint_cells = []
        self._draw_board()
        if not self.finished and self.board.is_solved():
            self._finish()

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
            body, text=self.app.t("game3d.solved_title"), bg=theme["surface"],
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
        next_level = self.app.library3d.next_level(self.puzzle.id)

        def close() -> None:
            overlay.destroy()

        def again() -> None:
            overlay.destroy()
            self.app.start_level3d(self.puzzle)

        def go_next() -> None:
            overlay.destroy()
            if next_level is not None:
                self.app.start_level3d(next_level)
            else:
                self.app.show_levels3d()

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
        self.board_theme = get_theme(self.puzzle.palette) if self.puzzle.palette in ("dark", "light") else theme
        self.configure(bg=theme["bg"])
        for widget in (self.body, self.canvas, self.side, self.stats_frame,
                       self.title_label.master, self.back_button.master,
                       self.status_label.master):
            widget.configure(bg=theme["bg"])
        self.title_label.configure(bg=theme["bg"], fg=theme["text"])
        self.timer_label.configure(bg=theme["bg"], fg=theme["muted"])
        self.status_label.configure(bg=theme["bg"], fg=theme["muted"])
        self.side_card.set_theme(theme)
        for widgets in self.clue_rows.values():
            widgets["chip"].configure(bg=theme["surface_alt"], fg=theme["accent"])
            widgets["value"].configure(bg=theme["surface"], fg=theme["text"])
        for label in (self.hover_hint, self.lines_label, self.controls_label):
            label.configure(bg=theme["surface"], fg=theme["muted"])
        self.progress_label.configure(bg=theme["surface"], fg=theme["text"])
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
        self.hover_hint.configure(text=self.app.t("game3d.hover_hint"))
        self.controls_label.configure(text=self.app.t("game3d.controls"))
        self._draw_board()

    def _fit_toolbar(self) -> None:
        """Ужать подписи кнопок на узком окне, чтобы они не обрезались."""
        try:
            width = self.winfo_width()
        except tk.TclError:
            return
        if width <= 1:
            return
        size = 10 if width < 1080 else 11
        for button in self.buttons.values():
            button.configure(font=font(size, "bold" if getattr(button, "kind", "") == "accent" else "normal"))

    def _on_resize(self, _event: tk.Event) -> None:
        self._fit_toolbar()
        if not self.finished:
            self._draw_board()

    def destroy(self) -> None:
        for job in (self._timer_job, self._anim_job, self._click_job, self._flash_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
        super().destroy()


if __name__ == "__main__":
    # Экрану нужны настройки, звук и библиотека кубов — всё это держит App.
    # Поэтому прямой запуск файла открывает игру целиком.
    # Импорт внутри guard: иначе получился бы круговой импорт ui.app ↔ ui.game_window_3d.
    from ui.app import run

    run()
