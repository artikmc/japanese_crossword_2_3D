"""Интерфейс игры на tkinter.

Пакет содержит общие помощники оформления (цвета, шрифты, скруглённые
панели), компоненты (выпадающий список, ползунок, переключатель, вкладки,
предпросмотр), экраны и вкладки настроек.
"""
from __future__ import annotations

# tkinter импортируется лениво: функции цветов и шрифтов нужны и тестам,
# которые работают без графической среды. Виджеты создают сами экраны.
from typing import TYPE_CHECKING, Any, Dict, Iterable, Optional, Sequence, Tuple

from config import get_theme, pick_font_family

if TYPE_CHECKING:  # pragma: no cover
    import tkinter as tk

# --------------------------------------------------------------------- цвета


def hex_to_rgb(value: str) -> Tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def rgb_to_hex(rgb: Sequence[int]) -> str:
    r, g, b = (max(0, min(255, int(v))) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def mix(color_a: str, color_b: str, ratio: float) -> str:
    """Смешать два цвета: ratio=0 даёт color_a, ratio=1 — color_b."""
    ratio = max(0.0, min(1.0, ratio))
    a, b = hex_to_rgb(color_a), hex_to_rgb(color_b)
    return rgb_to_hex([round(a[i] + (b[i] - a[i]) * ratio) for i in range(3)])


def lighten(color: str, amount: float) -> str:
    return mix(color, "#ffffff", amount)


def darken(color: str, amount: float) -> str:
    return mix(color, "#000000", amount)


# -------------------------------------------------------------------- шрифты

_FONT_FAMILY: Optional[str] = None


def font_family(root: Any = None) -> str:
    """Семейство шрифта, доступное в системе (Roboto → Segoe UI → DejaVu Sans)."""
    global _FONT_FAMILY
    if _FONT_FAMILY is None:
        _FONT_FAMILY = pick_font_family(root)
    return _FONT_FAMILY


def font(size: int, weight: str = "normal", root: Any = None) -> Tuple[str, int, str]:
    """Кортеж шрифта для tkinter."""
    return (font_family(root), size, weight)


# ------------------------------------------------------------------ отрисовка


def rounded_rect(
    canvas: "tk.Canvas",
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float = 12,
    **kwargs: Any,
) -> int:
    """Скруглённый прямоугольник на Canvas (сглаженный многоугольник)."""
    radius = max(0, min(radius, (x1 - x0) / 2, (y1 - y0) / 2))
    points = [
        x0 + radius, y0,
        x1 - radius, y0,
        x1, y0,
        x1, y0 + radius,
        x1, y1 - radius,
        x1, y1,
        x1 - radius, y1,
        x0 + radius, y1,
        x0, y1,
        x0, y1 - radius,
        x0, y0 + radius,
        x0, y0,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


def center_window(window: "tk.Misc", width: int, height: int) -> None:
    """Поставить окно по центру экрана."""
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    x = max(0, (screen_width - width) // 2)
    y = max(0, (screen_height - height) // 3)
    window.geometry(f"{width}x{height}+{x}+{y}")


def apply_window_icon(window: "tk.Misc") -> None:
    """Установить иконку приложения, если файл доступен."""
    from config import IMAGES_DIR

    icon_path = IMAGES_DIR / "icon.png"
    if not icon_path.is_file():
        return
    try:
        from PIL import Image, ImageTk

        image = ImageTk.PhotoImage(Image.open(icon_path))
        window.iconphoto(True, image)  # type: ignore[attr-defined]
        # Ссылку нужно сохранить, иначе изображение соберёт сборщик мусора.
        setattr(window, "_app_icon", image)
    except Exception:
        try:
            import tkinter as tk

            icon = tk.PhotoImage(file=str(icon_path))
            window.iconphoto(True, icon)  # type: ignore[attr-defined]
            setattr(window, "_app_icon", icon)
        except Exception:
            pass


# ------------------------------------------------------------------- карточки


def _tkinter_available() -> bool:
    try:
        import tkinter  # noqa: F401

        return True
    except Exception:  # pragma: no cover - среда без Tk
        return False


class _CardFallback:
    """Card без Tk: держит только тело-контейнер для проверок логики."""

    __slots__ = ("master", "theme", "padding", "body")

    def __init__(self, master: Any = None, theme: Dict[str, str] | None = None,
                 padding: int = 18, **kwargs: Any) -> None:
        self.master = master
        self.theme = theme or {}
        self.padding = padding
        self.body = _CardFallback(self, self.theme)

    def pack(self, *args: Any, **kwargs: Any) -> "_CardFallback":
        return self

    def grid(self, *args: Any, **kwargs: Any) -> "_CardFallback":
        return self

    def place(self, *args: Any, **kwargs: Any) -> "_CardFallback":
        return self

    def configure(self, *args: Any, **kwargs: Any) -> "_CardFallback":
        return self

    config = configure

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme


def _make_card_class() -> type:
    """Собрать класс Card на актуальном состоянии tkinter.

    Базовый класс нельзя брать один раз при импорте пакета: тесты ставят
    заглушку tkinter позже, чем импортируется ui. Поэтому класс строится
    при первом создании карточки — по фактическому наличию Tk.
    """
    if not _tkinter_available():
        return _CardFallback

    import tkinter as tk

    class _TkCard(tk.Frame):  # type: ignore[misc,name-defined]
        """Панель с фоном поверхности и внутренними отступами."""

        def __init__(
            self,
            master: "tk.Misc",
            theme: Dict[str, str],
            padding: int = 18,
            **kwargs: Any,
        ) -> None:
            kwargs.setdefault("bd", 0)
            kwargs.setdefault("highlightthickness", 0)
            super().__init__(master, bg=theme["surface"], **kwargs)
            self.theme = theme
            self.body = tk.Frame(self, bg=theme["surface"])
            self.body.pack(fill="both", expand=True, padx=padding, pady=padding)

        def set_theme(self, theme: Dict[str, str]) -> None:
            self.theme = theme
            self.configure(bg=theme["surface"])
            self.body.configure(bg=theme["surface"])

    return _TkCard


_CARD_CLASS: Optional[type] = None


class Card:
    """Фабрика карточек: фактический подкласс зависит от наличия Tk."""

    def __new__(cls, master: Any = None, theme: Dict[str, str] | None = None,
                padding: int = 18, **kwargs: Any) -> Any:
        global _CARD_CLASS
        if _CARD_CLASS is None:
            _CARD_CLASS = _make_card_class()
        return _CARD_CLASS(master, theme, padding, **kwargs)

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.body.configure(bg=theme["surface"])


def theme_of(name: str) -> Dict[str, str]:
    return get_theme(name)


def join_clue(clue: Iterable[int]) -> str:
    values = list(clue)
    return " ".join(str(v) for v in values) if values else "0"
