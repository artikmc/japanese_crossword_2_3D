"""Менеджер флагов языков.

Флаги лежат в data/assets/images/flags и называются по коду языка:
``ru_flag.png``, ``en_flag.png`` и т.д. Для tkinter нужны объекты
``PhotoImage``, которые нельзя создавать без корневого окна, поэтому
менеджер лениво создаёт их при первом обращении и кэширует.

Модуль не импортирует tkinter на уровне модуля: тесты и консольные утилиты
могут им пользоваться без графической среды.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from config import FLAGS_DIR
from data.localization.languages import LANGUAGES, LANGUAGE_ORDER, normalize_code


class FlagManager:
    """Загружает флаги и отдаёт их в виде, пригодном для tkinter."""

    def __init__(self, flags_dir: Optional[Path] = None, root: Any = None) -> None:
        self.flags_dir = Path(flags_dir) if flags_dir else FLAGS_DIR
        self.root = root
        self._cache: Dict[str, Any] = {}
        self._sizes: Dict[tuple, Dict[str, Any]] = {}
        self._missing: set = set()

    def path_for(self, code: str) -> Path:
        """Путь к файлу флага языка."""
        info = LANGUAGES.get(normalize_code(code), LANGUAGES["ru"])
        return self.flags_dir / info["flag"]

    def exists(self, code: str) -> bool:
        return self.path_for(code).is_file()

    def available_codes(self) -> list:
        """Коды языков, для которых есть файл флага."""
        return [code for code in LANGUAGE_ORDER if self.exists(code)]

    # ------------------------------------------------------------- tkinter
    def photo(self, code: str) -> Any:
        """PhotoImage полного размера (кэшируется на всё время работы)."""
        code = normalize_code(code)
        if code in self._cache:
            return self._cache[code]
        image = self._load_photo(code)
        if image is not None:
            self._cache[code] = image
        return image

    def thumbnail(self, code: str, width: int, height: int) -> Any:
        """PhotoImage уменьшенного размера — для кнопок выбора языка."""
        code = normalize_code(code)
        key = (width, height)
        bucket = self._sizes.setdefault(key, {})
        if code in bucket:
            return bucket[code]
        source = self.photo(code)
        if source is None:
            return None
        try:
            from PIL import Image, ImageTk

            image = Image.open(self.path_for(code)).convert("RGBA").resize(
                (max(1, width), max(1, height)), Image.LANCZOS
            )
            photo = ImageTk.PhotoImage(image)
        except Exception:
            return source
        bucket[code] = photo
        return photo

    def _load_photo(self, code: str) -> Any:
        if self.root is None:
            return None
        path = self.path_for(code)
        if not path.is_file():
            self._missing.add(code)
            return None
        try:
            return self._make_photo(path)
        except Exception:
            self._missing.add(code)
            return None

    def _make_photo(self, path: Path) -> Any:
        """Создать PhotoImage: сначала Pillow (PNG/JPEG), затем tkinter.PhotoImage."""
        try:
            from PIL import Image, ImageTk

            return ImageTk.PhotoImage(Image.open(path).convert("RGBA"))
        except Exception:
            import tkinter as tk

            return tk.PhotoImage(file=str(path), master=self.root)

    def missing_codes(self) -> list:
        return sorted(self._missing)


_MANAGER: Optional[FlagManager] = None


def get_flag_manager(root: Any = None) -> FlagManager:
    """Глобальный менеджер флагов; окно передаётся лениво."""
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = FlagManager(root=root)
    elif root is not None and _MANAGER.root is None:
        _MANAGER.root = root
    return _MANAGER
