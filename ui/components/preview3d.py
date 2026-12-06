"""Миниатюра трёхмерного уровня для списка уровней."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict, Optional

from core.grid3d import Board3D, Puzzle3D
from ui import font
from ui.render3d import (
    ISO_PITCH,
    ISO_YAW,
    build_scene,
    face_fill,
    fit_camera,
    shade_color,
)


class CubePreview(tk.Canvas):
    """Маленький неактивный изометрический куб (без подсказок)."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        puzzle: Optional[Puzzle3D] = None,
        size: int = 84,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, width=size, height=size, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.puzzle = puzzle
        self.size = size
        self.bind("<Configure>", lambda _event: self.redraw())
        self.redraw()

    def set_puzzle(self, puzzle: Optional[Puzzle3D]) -> None:
        self.puzzle = puzzle
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        if self.puzzle is None:
            return
        width = max(self.winfo_width(), self.size)
        height = max(self.winfo_height(), self.size)
        camera = fit_camera(self.puzzle.size, width, height, ISO_YAW, ISO_PITCH, margin=0.82)
        scene = build_scene(self.puzzle, None, camera, base_font=0)
        for face in scene.faces:
            fill = face_fill(self.theme, face.normal, "solid")
            self.create_polygon(
                [coord for point in face.quad for coord in point],
                fill=fill,
                outline=shade_color(fill, 0.8),
                width=1,
            )

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.redraw()
