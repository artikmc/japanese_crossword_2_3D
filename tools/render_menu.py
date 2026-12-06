"""Отрисовать макет главного меню без tkinter (Pillow).

Скрипт повторяет раскладку ``ui.menu_layout`` и палитру ``config.THEMES``:
это НЕ скриншот Tk, а проверка композиции — где стоят заголовок, флаги,
кнопки и подписи, помещаются ли они при разных размерах окна.

    python3 -m tools.render_menu [--theme classic] [--width 1080] [--height 720]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from config import IMAGES_DIR, THEMES, get_theme  # noqa: E402
from data.localization.localization import TRANSLATIONS  # noqa: E402
from ui.menu_layout import menu_layout  # noqa: E402

FONT_REGULAR = ROOT / "data" / "assets" / "fonts" / "Roboto-Regular.ttf"
FONT_BOLD = ROOT / "data" / "assets" / "fonts" / "Roboto-Bold.ttf"
FONT_FALLBACK = ROOT / "data" / "assets" / "fonts" / "DejaVuSans.ttf"
FONT_FALLBACK_BOLD = ROOT / "data" / "assets" / "fonts" / "DejaVuSans-Bold.ttf"


def load_font(size: int, bold: bool = False):
    primary = FONT_BOLD if bold else FONT_REGULAR
    fallback = FONT_FALLBACK_BOLD if bold else FONT_FALLBACK
    for path in (primary, fallback):
        try:
            return ImageFont.truetype(str(path), max(6, int(size)))
        except OSError:
            continue
    return ImageFont.load_default()


def _mix(a: str, b: str, ratio: float) -> tuple:
    ratio = max(0.0, min(1.0, ratio))
    pa = tuple(int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    pb = tuple(int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(round(pa[i] + (pb[i] - pa[i]) * ratio) for i in range(3))


def _rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def render(theme_name: str, width: int, height: int, out: Path,
           language: str = "ru", size_index: int = 1, difficulty_index: int = 1) -> Path:
    theme = get_theme(theme_name)
    texts = TRANSLATIONS.get(language, TRANSLATIONS["ru"])
    layout = menu_layout(width, height)

    image = Image.new("RGB", (width, height), theme["bg"])
    draw = ImageDraw.Draw(image)

    # Пейзаж: обрезаем фон под окно так же, как BackgroundCanvas.
    if str(theme.get("scenic", "0")) == "1":
        background = IMAGES_DIR / "background.jpg"
        if background.is_file():
            source = Image.open(background).convert("RGB")
            scale = max(width / source.width, height / source.height)
            size = (max(width, int(source.width * scale + 0.5)),
                    max(height, int(source.height * scale + 0.5)))
            resized = source.resize(size, Image.LANCZOS)
            left = (size[0] - width) // 2
            top = (size[1] - height) // 2
            image = resized.crop((left, top, left + width, top + height))
            draw = ImageDraw.Draw(image)
        sakura = IMAGES_DIR / "sakura.png"
        if sakura.is_file():
            target_w = max(220, int(width * 0.44))
            branch = Image.open(sakura).convert("RGBA")
            branch = branch.resize((target_w, max(1, int(branch.height * target_w / branch.width))), Image.LANCZOS)
            image.paste(branch, (int(-target_w * 0.22), int(height * 1.02 - branch.height)), branch)
            draw = ImageDraw.Draw(image)

    # Заголовок.
    title = texts["app.title"]
    draw.text((width / 2, layout.title_y), title, font=load_font(layout.title_size, True),
              fill=theme.get("title", theme["accent"]), anchor="mm")

    # Флаги.
    current = {"ru": 0, "en": 1, "de": 2, "fr": 3}.get(language, 0)
    for index, item in enumerate(layout.flags):
        if index == current:
            draw.rectangle([item.x - 3, item.y - 3, item.x + item.w + 3, item.y + item.h + 3],
                           outline=theme["clue_done"], width=2)
        flag_path = IMAGES_DIR / "flags" / f"{item.key}_flag.png"
        if flag_path.is_file():
            flag = Image.open(flag_path).convert("RGBA").resize((int(item.w), int(item.h)), Image.LANCZOS)
            image.paste(flag, (int(item.x), int(item.y)), flag)
            draw = ImageDraw.Draw(image)
        else:
            draw.rectangle([item.x, item.y, item.x + item.w, item.y + item.h], fill=theme["accent_soft"])
            draw.text((item.cx, item.cy), item.key.upper(), font=load_font(9, True),
                      fill=theme["text"], anchor="mm")

    # Чипы быстрого старта.
    for item in layout.chips:
        if item.key.startswith("size"):
            active = int(item.key[4:]) == size_index
            label = texts["size.label"].format(n=(5, 10, 15)[int(item.key[4:])])
        else:
            active = int(item.key[10:]) == difficulty_index
            label = texts[f"difficulty.{('easy', 'medium', 'hard')[int(item.key[10:])]}"]
        fill = theme["accent"] if active else theme["surface"]
        color = theme["accent_text"] if active else theme["text"]
        _rounded(draw, [item.x, item.y, item.x + item.w, item.y + item.h], item.h / 2,
                 fill=fill, outline=theme["grid_line"], width=1)
        draw.text((item.cx, item.cy), label, font=load_font(10, active), fill=color, anchor="mm")

    # Крупные кнопки.
    for item in layout.primary:
        radius = item.h * 0.30
        _rounded(draw, [item.x + 2, item.y + 5, item.x + item.w + 2, item.y + item.h + 5],
                 radius, fill=_mix(theme["bg"], "#000000", 0.16))
        _rounded(draw, [item.x, item.y, item.x + item.w, item.y + item.h], radius, fill=theme["accent"])
        draw.text((item.cx, item.cy), texts[item.label_key],
                  font=load_font(max(13, item.h * 0.36), True), fill=theme["accent_text"], anchor="mm")

    # Нижние ссылки.
    for item in layout.links:
        draw.text((item.cx, item.cy), texts[item.label_key], font=load_font(11),
                  fill=theme["muted"], anchor="mm")

    scenic = str(theme.get("scenic", "0")) == "1"
    color = "#f4f8fc" if scenic else theme["muted"]
    shadow = "#20303f" if scenic else None
    progress = texts["levels.progress"].format(done=0, total=11)
    if shadow:
        draw.text((width / 2 + 1, layout.progress_y + 1), progress,
                  font=load_font(11), fill=shadow, anchor="mm")
    draw.text((width / 2, layout.progress_y), progress,
              font=load_font(11), fill=color, anchor="mm")

    # Подпись автора — ссылка на boosty. Цвет — золотой title темы.
    credits = layout.credits
    if credits is not None:
        credits_color = theme.get("title") or color
        credits_text = texts.get("menu.credits", "© Artik_MC")
        if shadow:
            draw.text((credits.cx + 1, credits.cy + 1), credits_text,
                      font=load_font(max(9, int(credits.h * 0.52)), True),
                      fill=shadow, anchor="mm")
        draw.text((credits.cx, credits.cy), credits_text,
                  font=load_font(max(9, int(credits.h * 0.52)), True),
                  fill=credits_color, anchor="mm")

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="classic", choices=sorted(THEMES))
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--language", default="ru", choices=sorted(TRANSLATIONS))
    parser.add_argument("--out", default=str(ROOT / "docs" / "menu_preview.png"))
    args = parser.parse_args()
    path = render(args.theme, args.width, args.height, Path(args.out), args.language)
    print(f"saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
