"""Отрисовать предпросмотр игрового экрана без tkinter (Pillow).

Скрипт повторяет раскладку ui.layout и палитру config.THEMES, чтобы
проверить композицию: размер клетки, полосы подсказок, читаемость цифр.
Это НЕ скриншот Tk — он показывает геометрию и цвета, но не поведение
виджетов.

    python3 -m tools.render_preview [--theme dark] [--level heart_5]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from config import DEFAULT_CELL_SIZE, THEMES, format_time, get_theme  # noqa: E402
from data.levels import get_library  # noqa: E402
from ui.layout import layout_metrics  # noqa: E402

FONT_PATH = ROOT / "data" / "assets" / "fonts" / "DejaVuSans.ttf"
FONT_BOLD = ROOT / "data" / "assets" / "fonts" / "DejaVuSans-Bold.ttf"


def load_font(size: int, bold: bool = False):
    path = FONT_BOLD if bold and FONT_BOLD.is_file() else FONT_PATH
    try:
        return ImageFont.truetype(str(path), max(6, int(size)))
    except OSError:
        return ImageFont.load_default()


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def render(level_id: str, theme_name: str, width: int, height: int, out: Path) -> Path:
    theme = get_theme(theme_name)
    library = get_library()
    puzzle = library.get(level_id) or library.all()[0]

    image = Image.new("RGB", (width, height), theme["bg"])
    draw = ImageDraw.Draw(image)

    margin = 18
    # Шапка
    draw.text((margin + 16, 22), f"Уровень: {puzzle.id}", font=load_font(18, True), fill=theme["text"])
    draw.text((width - 150, 26), format_time(212), font=load_font(13, True), fill=theme["muted"])

    board_top = 74
    board_bottom = height - 104
    canvas_w = width - 2 * (margin + 16)
    canvas_h = board_bottom - board_top

    m = layout_metrics(canvas_w, canvas_h, puzzle.rows, puzzle.cols,
                       puzzle.row_clues, puzzle.col_clues, DEFAULT_CELL_SIZE)
    ox = margin + 16 + m.origin_x
    oy = board_top + m.origin_y
    cell = m.cell

    # Фон поля
    draw.rectangle([ox, oy, ox + cell * puzzle.cols, oy + cell * puzzle.rows],
                   fill=theme["cell_bg"])

    # Клетки
    sample_filled = {(0, 1), (0, 3), (1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3), (3, 2)}
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            x0, y0 = ox + c * cell, oy + r * cell
            if (r, c) in sample_filled and r < puzzle.rows:
                draw.rectangle([x0 + 1, y0 + 1, x0 + cell - 1, y0 + cell - 1],
                               fill=theme["cell_filled"])
            elif (r, c) in {(0, 0), (2, 0)}:
                pad = cell * 0.3
                draw.line([x0 + pad, y0 + pad, x0 + cell - pad, y0 + cell - pad],
                          fill=theme["cell_mark"], width=max(1, int(cell * 0.06)))
                draw.line([x0 + pad, y0 + cell - pad, x0 + cell - pad, y0 + pad],
                          fill=theme["cell_mark"], width=max(1, int(cell * 0.06)))

    # Сетка
    for c in range(puzzle.cols + 1):
        major = c % 5 == 0 or c == puzzle.cols
        draw.line([ox + c * cell, oy, ox + c * cell, oy + cell * puzzle.rows],
                  fill=theme["grid_line_strong"] if major else theme["grid_line"],
                  width=2 if major else 1)
    for r in range(puzzle.rows + 1):
        major = r % 5 == 0 or r == puzzle.rows
        draw.line([ox, oy + r * cell, ox + cell * puzzle.cols, oy + r * cell],
                  fill=theme["grid_line_strong"] if major else theme["grid_line"],
                  width=2 if major else 1)

    # Подсказки
    clue_font = load_font(m.clue_size * 0.62)
    for r, clue in enumerate(puzzle.row_clues):
        values = clue or (0,)
        for i, value in enumerate(values):
            x = ox - 8 - (len(values) - 1 - i) * m.clue_size
            draw.text((x, oy + r * cell + cell / 2), str(value),
                      font=clue_font, fill=theme["clue"], anchor="mm")
    for c, clue in enumerate(puzzle.col_clues):
        # Как в ui/game_window: последняя цифра ближе всего к сетке, остальные
        # уходят вверх — так столбец подсказок не наезжает на доску.
        values = clue or (0,)
        for i, value in enumerate(values):
            y = oy - 8 - (len(values) - 1 - i) * m.clue_size
            draw.text((ox + c * cell + cell / 2, y), str(value),
                      font=clue_font, fill=theme["clue"], anchor="mm")

    # Полоса подсказок столбцов должна целиком лежать выше сетки.
    top_clue = oy - 8 - max((len(c) for c in puzzle.col_clues), default=1) * m.clue_size
    if top_clue < board_top + 2:
        print(f"WARN: подсказки столбцов выходят за холст: {top_clue:.1f} < {board_top}")

    # Кнопки
    buttons = ["Подсказка", "Открыть клетку", "Проверить", "Отменить", "Очистить", "Заново"]
    bw = (width - 2 * margin - 5 * 6) / 6
    by = height - 66
    for i, label in enumerate(buttons):
        x = margin + i * (bw + 6)
        color = theme["accent"] if i == 0 else theme["surface_alt"]
        text_color = theme["accent_text"] if i == 0 else theme["text"]
        rounded(draw, [x, by, x + bw, by + 34], 10, color)
        draw.text((x + bw / 2, by + 17), label, font=load_font(11, i == 0),
                  fill=text_color, anchor="mm")

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", default="cat_10")
    parser.add_argument("--theme", default="dark", choices=sorted(THEMES))
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--out", default=str(ROOT.parent / "docs" / "game_preview.png"))
    args = parser.parse_args()
    path = render(args.level, args.theme, args.width, args.height, Path(args.out))
    print(f"saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
