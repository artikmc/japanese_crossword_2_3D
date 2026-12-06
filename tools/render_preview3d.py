"""Предпросмотр трёхмерного экрана без tkinter (Pillow).

Скрипт повторяет раскладку ui.render3d и палитру config.THEMES, чтобы
проверить композицию: размер куба, читаемость чисел на гранях, подсветку.
Это НЕ скриншот Tk.

    python3 -m tools.render_preview3d --level cube_pyramid_5 --theme dark
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from config import get_theme  # noqa: E402
from core.grid3d import Board3D, Cell3D, Puzzle3D  # noqa: E402
from data.levels3d import get_library3d  # noqa: E402
from ui.render3d import (  # noqa: E402
    ISO_PITCH,
    ISO_YAW,
    build_scene,
    face_fill,
    fit_camera,
    shade_color,
    text_colors,
)

FONT_PATH = ROOT / "data" / "assets" / "fonts" / "DejaVuSans.ttf"
FONT_BOLD = ROOT / "data" / "assets" / "fonts" / "DejaVuSans-Bold.ttf"


def load_font(size: int, bold: bool = False):
    path = FONT_BOLD if bold and FONT_BOLD.is_file() else FONT_PATH
    try:
        return ImageFont.truetype(str(path), max(6, int(size)))
    except OSError:
        return ImageFont.load_default()


def render(
    puzzle: Puzzle3D,
    theme_name: str,
    width: int,
    height: int,
    out: Path,
    chips: Optional[Sequence[Tuple[int, int, int]]] = None,
    hint: Optional[Tuple[int, int, int]] = None,
) -> Path:
    theme = get_theme(theme_name)
    board = Board3D(puzzle)
    for cell in chips or ():
        board.grid[cell[2]][cell[1]][cell[0]] = Cell3D.CHIPPED
    canvas_w = width - 250
    camera = fit_camera(puzzle.size, canvas_w, height - 130, ISO_YAW, ISO_PITCH, margin=0.82)
    camera = type(camera)(
        yaw=camera.yaw, pitch=camera.pitch, scale=camera.scale, cx=camera.cx + 18, cy=camera.cy + 62
    )
    base_font = int(max(8, min(17, camera.scale * 0.24)))
    scene = build_scene(puzzle, board, camera, base_font=base_font, hint_cells=[hint] if hint else [])

    image = Image.new("RGB", (width, height), theme["bg"])
    draw = ImageDraw.Draw(image)

    for face in scene.faces:
        fill = face_fill(theme, face.normal, "solid")
        draw.polygon(face.quad, fill=fill, outline=shade_color(fill, 0.78), width=2)
        if face.drawable_clue():
            fg, shadow = text_colors(theme, fill)
            if face.clue_done:
                fg = theme["success"]
            font = load_font(face.clue_size, bold=True)
            x, y = face.clue_center
            if shadow:
                draw.text((x + 1, y + 1), face.clue, fill=shadow, font=font, anchor="mm")
            draw.text((x, y), face.clue, fill=fg, font=font, anchor="mm")

    for face in scene.hints:
        draw.polygon(face.quad, outline=theme["warning"], width=4)

    # Заголовок и кнопки — схематично, чтобы оценить пропорции.
    draw.text((24, 18), f"{puzzle.size}³ · {puzzle.id}", fill=theme["text"], font=load_font(18, True))
    footer_y = height - 58
    button_labels = ["Подсказка", "Клетка", "Проверить", "Отменить", "Заново"]
    x = 24
    for label in button_labels:
        font = load_font(11)
        text_w = draw.textlength(label, font=font)
        draw.rounded_rectangle(
            (x, footer_y, x + text_w + 22, footer_y + 32), radius=8,
            fill=theme["accent"] if label == "Подсказка" else theme["surface_alt"],
        )
        draw.text(
            (x + 11, footer_y + 16), label,
            fill=theme["accent_text"] if label == "Подсказка" else theme["text"],
            font=font, anchor="lm",
        )
        x += text_w + 32

    # Боковая карточка.
    side_x = width - 232
    draw.rounded_rectangle(
        (side_x, 16, width - 16, height - 70), radius=14, fill=theme["surface"],
    )
    draw.text((side_x + 16, 32), "Линии через клетку", fill=theme["text"], font=load_font(12, True))
    for index, axis in enumerate(("x", "y", "z")):
        y = 64 + index * 26
        draw.text((side_x + 16, y), axis.upper(), fill=theme["accent"], font=load_font(10, True))
        clue = puzzle.line_clue("x" if axis == "x" else axis, 2, 2)
        draw.text((side_x + 44, y), " ".join(map(str, clue)) or "0", fill=theme["text"], font=load_font(12, True))
    draw.text(
        (side_x + 16, 150), f"Сколото {board.chips_total} из {puzzle.empty_count}",
        fill=theme["text"], font=load_font(11, True),
    )
    done_lines, total_lines = board.work_lines()
    draw.text(
        (side_x + 16, 172), f"Собрано линий: {done_lines} из {total_lines}",
        fill=theme["muted"], font=load_font(10),
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Предпросмотр 3D-экрана")
    parser.add_argument("--level", default="cube_pyramid_5")
    parser.add_argument("--theme", default="dark")
    parser.add_argument("--width", type=int, default=1100)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--out", default="docs/game3d_preview.png")
    args = parser.parse_args(argv)

    library = get_library3d()
    puzzle = library.get(args.level) or library.builtin()[0]
    path = render(puzzle, args.theme, args.width, args.height, ROOT / args.out)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
