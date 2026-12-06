"""Геометрия главного меню — без tkinter.

Раскладка вынесена из экрана, чтобы её можно было проверить тестами и
отрисовать макет инструментом ``tools/render_menu.py``: заголовок, флаги
языков, быстрый старт, крупные кнопки и нижние ссылки.

Композиция повторяет эталонное меню: флаги над заголовком, заголовок по
центру, крупные скруглённые кнопки в середине, подпись внизу.

Все размеры масштабируются от высоты окна, но ужимаются под ширину: на
узком окне кнопки и строка быстрого старта остаются внутри холста.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

# Клавиши-разделители: (группа, количество) — размеры и сложности.
CHIP_GROUPS: Tuple[Tuple[str, int], ...] = (("size", 3), ("difficulty", 3))
# Крупные кнопки меню: (ключ действия, ключ подписи).
PRIMARY: Tuple[Tuple[str, str], ...] = (
    ("start", "menu.start"),
    ("levels", "menu.levels"),
    ("levels3d", "menu.levels3d"),
    ("settings", "menu.settings"),
    ("quit", "menu.quit"),
)
# Нижние ссылки.
LINKS: Tuple[Tuple[str, str], ...] = (
    ("generate", "menu.generate"),
    ("howto", "menu.howto"),
    ("about", "menu.about"),
)
# Адрес страницы автора: подпись «© Artik_MC» внизу меню — ссылка.
# Вынесен в раскладку, чтобы тесты и макет не зависели от экрана.
AUTHOR_URL = "https://boosty.to/artik_mc"
AUTHOR_LABEL_KEY = "menu.credits"
# Цвета подписи. Золото темы в чистом виде читается не везде: на светлом
# фоне контраст 2.7:1, на тёмном низу пейзажа — 4.3:1. Поэтому в покое
# золото подмешивается: к белому на пейзаже, к тексту на светлой теме.
CREDITS_LIGHT_MIX = 0.12   # scenic: светлее к белому
CREDITS_DARK_MIX = 0.30    # обычные темы: темнее к тексту
CREDITS_HOVER_EXTRA = 0.25  # добавка к тому же направлению при наведении
# Минимальная высота холста, при которой композиция ещё читается.
MIN_HEIGHT = 360.0
MIN_WIDTH = 320.0
MARGIN = 8.0


@dataclass(frozen=True)
class Item:
    """Прямоугольник элемента меню."""

    key: str
    label_key: str
    x: float
    y: float
    w: float
    h: float
    kind: str  # primary | chip | link | flag

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass
class MenuLayout:
    """Полная раскладка меню под размер окна."""

    width: float
    height: float
    title_y: float
    title_size: int
    flags: List[Item] = field(default_factory=list)
    chips: List[Item] = field(default_factory=list)
    primary: List[Item] = field(default_factory=list)
    links: List[Item] = field(default_factory=list)
    progress_y: float = 0.0
    credits_y: float = 0.0
    # Подпись автора — отдельный элемент: по ней кликают и переходят на boosty.
    credits: Optional[Item] = None

    def item(self, key: str) -> Item:
        for group in (self.primary, self.chips, self.links, self.flags):
            for entry in group:
                if entry.key == key:
                    return entry
        if self.credits is not None and self.credits.key == key:
            return self.credits
        raise KeyError(key)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _mix(color_a: str, color_b: str, ratio: float) -> str:
    """Смешать два цвета без импорта ui: модуль геометрии не тянет tkinter."""
    ratio = max(0.0, min(1.0, ratio))
    a = [int(color_a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(color_b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * ratio):02x}" for i in range(3))


def credits_color(theme: Dict[str, str], active: bool = False) -> str:
    """Цвет подписи автора для темы.

    Единый расчёт и для экрана, и для тестов: если поменять коэффициенты
    здесь, изменится и то, что видно, и то, что проверяется.
    """
    base = theme.get("title") or theme["text"]
    scenic = str(theme.get("scenic", "0")) == "1"
    if scenic:
        ratio = CREDITS_LIGHT_MIX + (CREDITS_HOVER_EXTRA if active else 0.0)
        return _mix(base, "#ffffff", ratio)
    ratio = CREDITS_DARK_MIX + (CREDITS_HOVER_EXTRA if active else 0.0)
    return _mix(base, theme["text"], ratio)


def _fit(row_widths: Sequence[float], gap: float, limit: float) -> Tuple[List[float], float]:
    """Ужать ширины строки под доступную ширину, сохранив пропорции."""
    total = sum(row_widths) + gap * max(0, len(row_widths) - 1)
    if total <= limit or total <= 0:
        return list(row_widths), gap
    scale = limit / total
    return [width * scale for width in row_widths], gap * scale


def menu_layout(
    width: float,
    height: float,
    languages: Sequence[str] = ("ru", "en", "de", "fr"),
) -> MenuLayout:
    """Посчитать раскладку меню под размеры холста."""
    width = max(MIN_WIDTH, float(width))
    height = max(MIN_HEIGHT, float(height))
    usable = max(1.0, width - 2 * MARGIN)

    title_size = int(_clamp(height * 0.062, 24, 54))
    title_y = height * 0.150
    layout = MenuLayout(width=width, height=height, title_y=title_y, title_size=title_size)

    # Флаги языков: по центру, над заголовком.
    flag_w = _clamp(width * 0.044, 26.0, 52.0)
    flag_h = flag_w * 0.70
    gap = flag_w * 0.26
    total = len(languages) * flag_w + max(0, len(languages) - 1) * gap
    fx = (width - total) / 2
    fy = _clamp(height * 0.040, 8.0, 44.0)
    for index, code in enumerate(languages):
        layout.flags.append(
            Item(code, code, fx + index * (flag_w + gap), fy, flag_w, flag_h, "flag")
        )

    # Быстрый старт: три размера и три сложности. Строка ужимается под ширину.
    chip_h = _clamp(height * 0.042, 24.0, 34.0)
    chip_gap = 8.0
    size_w = _clamp(width * 0.058, 46.0, 68.0)
    diff_w = _clamp(width * 0.086, 62.0, 104.0)
    widths = [size_w] * 3 + [diff_w] * 3
    widths, chip_gap = _fit(widths, chip_gap, usable)
    total = sum(widths) + chip_gap * (len(widths) - 1)
    cx = (width - total) / 2
    cy = height * 0.232
    index = 0
    for group, count in CHIP_GROUPS:
        for number in range(count):
            layout.chips.append(
                Item(f"{group}{number}", f"{group}.{number}", cx, cy, widths[index], chip_h, "chip")
            )
            cx += widths[index] + chip_gap
            index += 1

    # Крупные кнопки. Высота ужимается так, чтобы блок поместился между
    # быстрым стартом и нижними ссылками даже в низком окне.
    links_y = height - _clamp(height * 0.148, 74.0, 116.0)
    button_w = min(_clamp(width * 0.352, 200.0, 392.0), usable)
    button_gap = _clamp(height * 0.018, 7.0, 20.0)
    top = cy + chip_h + _clamp(height * 0.028, 10.0, 34.0)
    bottom = links_y - _clamp(height * 0.022, 10.0, 26.0)
    available = max(len(PRIMARY) * 26.0 + (len(PRIMARY) - 1) * button_gap, bottom - top)
    button_h = (available - (len(PRIMARY) - 1) * button_gap) / len(PRIMARY)
    button_h = _clamp(button_h, 26.0, 58.0)
    block_h = len(PRIMARY) * button_h + (len(PRIMARY) - 1) * button_gap
    start = top + max(0.0, (bottom - top - block_h) / 2)
    bx = (width - button_w) / 2
    for index, (key, label) in enumerate(PRIMARY):
        y = start + index * (button_h + button_gap)
        layout.primary.append(Item(key, label, bx, y, button_w, button_h, "primary"))

    # Нижние ссылки: в строку, по центру, с ужатием под ширину.
    link_h = _clamp(height * 0.030, 18.0, 28.0)
    link_gap = _clamp(width * 0.018, 8.0, 26.0)
    link_w = _clamp(width * 0.098, 74.0, 128.0)
    link_widths, link_gap = _fit([link_w] * len(LINKS), link_gap, usable)
    total = sum(link_widths) + link_gap * (len(link_widths) - 1)
    lx = (width - total) / 2
    for index, (key, label) in enumerate(LINKS):
        layout.links.append(
            Item(key, label, lx, links_y, link_widths[index], link_h, "link")
        )
        lx += link_widths[index] + link_gap

    layout.progress_y = height - _clamp(height * 0.066, 34.0, 56.0)
    layout.credits_y = height - _clamp(height * 0.028, 14.0, 26.0)

    # Подпись автора: строка «© Artik_MC» в самом низу, по центру.
    # Ширина — по тексту: подпись короткая, но в разных языках слегка
    # отличается, поэтому берём с запасом от размера шрифта.
    credits_h = _clamp(height * 0.036, 18.0, 26.0)
    credits_w = min(_clamp(len("© Artik_MC") * credits_h * 0.62, 96.0, 190.0), usable)
    layout.credits = Item(
        "credits", AUTHOR_LABEL_KEY,
        (width - credits_w) / 2, layout.credits_y - credits_h / 2,
        credits_w, credits_h, "credits",
    )
    return layout
