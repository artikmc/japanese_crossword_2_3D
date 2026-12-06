"""Настройки игры: пути к ресурсам, темы оформления, размеры и параметры игрока.

Модуль не импортирует tkinter: его значения нужны и тестам, и консольным
утилитам, которые работают без графической среды.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

APP_NAME = "Japanese Crossword"
APP_TITLE = "Японский кроссворд"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LEVELS_DIR = DATA_DIR / "levels"
LEVELS3D_DIR = DATA_DIR / "levels3d"
SETTINGS_FILE = DATA_DIR / "settings.json"
PROGRESS_FILE = DATA_DIR / "progress.json"
ASSETS_DIR = DATA_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
FLAGS_DIR = IMAGES_DIR / "flags"
PARTICLES_DIR = ASSETS_DIR / "particles"
FONTS_DIR = ASSETS_DIR / "fonts"
SOUNDS_DIR = ASSETS_DIR / "sounds"

GRID_SIZES: Tuple[int, ...] = (5, 10, 15)
GRID3D_SIZES: Tuple[int, ...] = (4, 5)
DEFAULT_CUBE_SIZE = 5
MIN_CELL_SIZE = 22
MAX_CELL_SIZE = 52
DEFAULT_CELL_SIZE = 42
CLUE_RATIO = 0.62
DEFAULT_LANGUAGE = "ru"
BACKGROUND_MODES = ("sakura", "gradient", "plain")

# Палитры тем. Один и тот же набор ключей обязателен для всех тем:
# на него опираются компоненты интерфейса.
THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "bg": "#12101c",
        "surface": "#1b1830",
        "surface_alt": "#241f3d",
        "panel": "#171427",
        "text": "#f2eefc",
        "muted": "#a49cc4",
        "accent": "#e26a8d",
        "accent_soft": "#f7b7c8",
        "accent_text": "#1a1020",
        "cell_bg": "#262044",
        "cell_filled": "#e26a8d",
        "cell_mark": "#7d76a6",
        "cell_hover": "#332b57",
        "grid_line": "#332c52",
        "grid_line_strong": "#5a4f8a",
        "clue": "#c9c2e6",
        "clue_done": "#7ee0b0",
        "success": "#7ee0b0",
        "danger": "#ff7b7b",
        "warning": "#ffcc66",
        "shadow": "#000000",
        "overlay": "#0b0912",
        "title": "#e8a45c",
        "scenic": "0",
    },
    "light": {
        "bg": "#f7f2f6",
        "surface": "#ffffff",
        "surface_alt": "#f3ecf2",
        "panel": "#efe6ee",
        "text": "#2a2233",
        "muted": "#7a7088",
        "accent": "#c8446e",
        "accent_soft": "#f3c3d2",
        "accent_text": "#ffffff",
        "cell_bg": "#f0e9f0",
        "cell_filled": "#c8446e",
        "cell_mark": "#b0a6bb",
        "cell_hover": "#e6dbe6",
        "grid_line": "#ddd2e0",
        "grid_line_strong": "#a394ae",
        "clue": "#514858",
        "clue_done": "#2f9e6b",
        "success": "#2f9e6b",
        "danger": "#d64545",
        "warning": "#c98a12",
        "shadow": "#b7a9bd",
        "overlay": "#ffffff",
        "title": "#b4611f",
        "scenic": "0",
    },
    "sakura": {
        "bg": "#fff5f8",
        "surface": "#ffffff",
        "surface_alt": "#ffe9f0",
        "panel": "#ffe1ea",
        "text": "#4a2334",
        "muted": "#9b7386",
        "accent": "#e05a86",
        "accent_soft": "#ffd0de",
        "accent_text": "#ffffff",
        "cell_bg": "#ffe7ee",
        "cell_filled": "#e05a86",
        "cell_mark": "#d9a6b7",
        "cell_hover": "#ffd9e4",
        "grid_line": "#f3cfda",
        "grid_line_strong": "#d79db0",
        "clue": "#6d3c4f",
        "clue_done": "#3f9a70",
        "success": "#3f9a70",
        "danger": "#cf3f4f",
        "warning": "#b97a12",
        "shadow": "#e2b8c6",
        "overlay": "#fff5f8",
        "title": "#c2456d",
        "scenic": "0",
    },
}


# Классическая тема: светлый пейзаж с горами, крупные тёмно-синие кнопки,
# золотистый заголовок и изумрудная рамка — повторяет оформление эталонной
# версии игры. Метка scenic="1" включает фоновый пейзаж и ветку сакуры.
THEMES["classic"] = {
    "bg": "#e8eef6",
    "surface": "#ffffff",
    "surface_alt": "#e4ebf4",
    "panel": "#f4f7fb",
    "text": "#1d2a38",
    "muted": "#5c6b7e",
    "accent": "#393e69",
    "accent_soft": "#c9d6e8",
    "accent_text": "#ffffff",
    "cell_bg": "#f2f5f9",
    "cell_filled": "#39406b",
    "cell_mark": "#8f9cb0",
    "cell_hover": "#e2e9f3",
    "grid_line": "#c3cedd",
    "grid_line_strong": "#7c8ba1",
    "clue": "#3a4757",
    "clue_done": "#217a53",
    "success": "#217a53",
    "danger": "#c0392b",
    "warning": "#c98a12",
    "shadow": "#b9c5d6",
    "overlay": "#e8eef6",
    "title": "#cd7f32",
    "scenic": "1",
}

THEME_ORDER = ("classic", "dark", "light", "sakura")


def get_theme(name: str) -> Dict[str, str]:
    """Вернуть палитру темы; неизвестное имя заменяется тёмной темой."""
    return dict(THEMES.get(name, THEMES["dark"]))


@dataclass
class Settings:
    """Пользовательские настройки. Все значения сериализуются в JSON."""

    language: str = DEFAULT_LANGUAGE
    theme: str = "classic"
    sfx_volume: int = 70
    muted: bool = False
    particles: bool = True
    particle_density: int = 36
    animations: bool = True
    background: str = "sakura"
    cell_size: int = DEFAULT_CELL_SIZE
    fullscreen: bool = False
    auto_cross: bool = True
    check_errors: bool = True
    show_timer: bool = True

    # ------------------------------------------------------------------ утилиты
    def copy(self) -> "Settings":
        return Settings(**asdict(self))

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def clamp(self) -> None:
        """Привести значения к допустимым диапазонам."""
        self.sfx_volume = _clamp_int(self.sfx_volume, 0, 100, 70)
        self.particle_density = _clamp_int(self.particle_density, 0, 120, 36)
        self.cell_size = _clamp_int(self.cell_size, MIN_CELL_SIZE, MAX_CELL_SIZE, DEFAULT_CELL_SIZE)
        if self.theme not in THEMES:
            self.theme = "classic"
        if self.background not in BACKGROUND_MODES:
            self.background = "sakura"
        if not isinstance(self.language, str) or not re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2,4})?", self.language):
            self.language = DEFAULT_LANGUAGE
        for name in ("muted", "particles", "animations", "fullscreen", "auto_cross",
                     "check_errors", "show_timer"):
            setattr(self, name, bool(getattr(self, name)))

    def update_from(self, data: Dict[str, Any]) -> List[str]:
        """Обновить известные поля из словаря. Вернуть список изменённых полей."""
        changed: List[str] = []
        known = {f.name: f for f in fields(self)}
        for name, raw in (data or {}).items():
            if name not in known:
                continue
            current = getattr(self, name)
            try:
                if isinstance(current, bool):
                    value = _as_bool(raw)
                elif isinstance(current, int):
                    value = int(raw)
                elif isinstance(current, str):
                    value = str(raw)
                else:  # pragma: no cover - защита от новых типов полей
                    value = raw
            except (TypeError, ValueError):
                continue
            if value != current:
                setattr(self, name, value)
                changed.append(name)
        self.clamp()
        return changed

    # ------------------------------------------------------------- сохранение
    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Settings":
        """Прочитать настройки; отсутствующий или битый файл даёт значения по умолчанию."""
        settings = cls()
        target = Path(path) if path else SETTINGS_FILE
        try:
            with open(target, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                settings.update_from(data)
        except (OSError, ValueError):
            pass
        settings.clamp()
        return settings

    def save(self, path: Optional[Path] = None) -> Path:
        """Атомарно сохранить настройки (временный файл + замена)."""
        target = Path(path) if path else SETTINGS_FILE
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.as_dict(), ensure_ascii=False, indent=2)
        handle = tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=str(target.parent), prefix=".settings-", delete=False
        )
        try:
            with handle:
                handle.write(payload)
            os.replace(handle.name, target)
        except OSError:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
            raise
        return target


def _clamp_int(value: Any, low: int, high: int, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in ("1", "true", "yes", "on", "да")


def format_time(seconds: float) -> str:
    """Секунды в формат MM:SS (для таймера и статистики)."""
    total = max(0, int(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


def register_bundled_fonts() -> None:
    """Зарегистрировать шрифты из data/assets/fonts в системе (Windows).

    На других платформах шрифт нужно установить в систему; если он не найден,
    интерфейс использует системный шрифт из FONT_FALLBACKS.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        FR_PRIVATE = 0x10
        for font_path in sorted(Path(FONTS_DIR).glob("*.ttf")):
            ctypes.windll.gdi32.AddFontResourceExW(str(font_path), FR_PRIVATE, 0)
    except Exception:
        # Отсутствие шрифта не должно мешать запуску игры.
        pass


# Порядок важен: сначала шрифт из комплекта, затем системные.
# Roboto в комплект не входит (лицензионный файл не скачивался); если положить
# Roboto-Regular.ttf и Roboto-Bold.ttf в data/assets/fonts, они подхватятся сами.
FONT_FALLBACKS: Tuple[str, ...] = (
    "Roboto",
    "DejaVu Sans",
    "Segoe UI",
    "Arial",
    "Helvetica",
)


def pick_font_family(root: Any = None) -> str:
    """Выбрать первое доступное семейство из FONT_FALLBACKS.

    Без графической среды (нет tkinter) возвращается DejaVu Sans: этот
    шрифт поставляется в комплекте, а Tk подставит ближайший системный.
    """
    try:
        import tkinter.font as tkfont

        families = set(tkfont.families(root))
    except Exception:
        families = set()
    if not families:
        return "DejaVu Sans"
    for family in FONT_FALLBACKS:
        if family in families:
            return family
    return "TkDefaultFont"
