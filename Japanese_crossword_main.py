"""Запуск игры «Японский кроссворд».

    python Japanese_crossword_main.py

Требуется Python 3.9+ с tkinter и Pillow (для изображений и флагов).
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def main() -> int:
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print(
            "tkinter не установлен. Установите пакет python3-tk (Linux) "
            "или переустановите Python с компонентом Tcl/Tk (Windows).",
            file=sys.stderr,
        )
        return 1
    try:
        from ui.app import run
    except ImportError as error:
        print(f"Не удалось загрузить игру: {error}", file=sys.stderr)
        return 1
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
