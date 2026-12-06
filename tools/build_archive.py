"""Сборка поставочного архива проекта с самопроверкой состава.

    python -m tools.build_archive                 # japancrossword.zip рядом с проектом
    python -m tools.build_archive --out dist.zip  # другой путь
    python -m tools.build_archive --check         # только проверить готовый архив

Зачем нужен отдельный скрипт: ручная упаковка однажды потеряла
``data/progress.py``, и игра падала на старте с
``ModuleNotFoundError: No module named 'data.progress'``. Скрипт перечисляет
файлы по правилам (а не «что попало под руку»), кладёт их в архив и сразу
сверяет состав: каждый модуль, уровень и ассет проекта обязан оказаться
внутри. Любое расхождение — ненулевой код возврата.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ROOT_NAME = PROJECT_ROOT.name  # каталог верхнего уровня внутри архива

# Служебные каталоги и файлы: не входят в поставку.
EXCLUDED_DIRS = {"__pycache__", ".git", ".idea", ".vscode", ".mypy_cache", ".pytest_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
EXCLUDED_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
# Состояние игрока и сгенерированные уровни: создаются при запуске.
EXCLUDED_STATE_PREFIXES = ("settings", "progress")
EXCLUDED_STATE_DIRS = {"generated", "generated3d"}

# Обязательный минимум: без этих файлов игра не запускается.
REQUIRED_FILES = (
    "Japanese_crossword_main.py",
    "config.py",
    "data/__init__.py",
    "data/progress.py",
    "data/levels/__init__.py",
    "data/levels/levels.py",
    "data/levels3d/__init__.py",
    "data/levels3d/levels3d.py",
    "data/localization/__init__.py",
    "data/localization/localization.py",
    "flags/__init__.py",
    "flags/flags_manager.py",
    "ui/__init__.py",
    "ui/app.py",
    "ui/game_window.py",
    "ui/game_window_3d.py",
    "ui/render3d.py",
)


def is_excluded(relative: Path) -> bool:
    """Отбросить служебное и состояние игрока."""
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    if relative.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if relative.name in EXCLUDED_NAMES:
        return True
    parent = relative.parts[0] if len(relative.parts) > 1 else ""
    if parent == "data" and len(relative.parts) >= 2:
        second = relative.parts[1]
        if second in EXCLUDED_STATE_DIRS:
            return True
    if relative.stem.split(" ")[0] in EXCLUDED_STATE_PREFIXES and relative.suffix == ".json":
        return True
    return False


def collect_files(root: Path) -> list[Path]:
    """Все файлы поставки, отсортированные по пути."""
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if is_excluded(relative):
            continue
        files.append(relative)
    return files


def build(archive: Path, root: Path = PROJECT_ROOT) -> int:
    """Записать архив и проверить его состав. Возвращает код возврата."""
    files = collect_files(root)
    if not files:
        print(f"Нечего упаковывать: {root} пуст", file=sys.stderr)
        return 1

    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as handle:
        for relative in files:
            handle.write(root / relative, arcname=str(Path(ROOT_NAME) / relative))

    problems = verify(archive, root, files)
    print(f"Архив: {archive}")
    print(f"Файлов в проекте: {len(files)}")
    print(f"Размер: {archive.stat().st_size / 1024:.0f} КиБ")
    if problems:
        print("\nСОСТАВ НЕ СОВПАЛ:", file=sys.stderr)
        for line in problems:
            print(f"  - {line}", file=sys.stderr)
        return 2
    print("Проверка состава: все файлы проекта внутри, лишнего нет.")
    return 0


def verify(archive: Path, root: Path = PROJECT_ROOT, expected: list[Path] | None = None) -> list[str]:
    """Сверить архив с проектом. Возвращает список расхождений (пусто — всё цело)."""
    if expected is None:
        expected = collect_files(root)
    wanted = {str(Path(ROOT_NAME) / relative) for relative in expected}
    problems: list[str] = []

    try:
        with zipfile.ZipFile(archive) as handle:
            names = {info.filename for info in handle.infolist() if not info.is_dir()}
            bad = handle.testzip()
    except (OSError, zipfile.BadZipFile) as error:
        return [f"архив не читается: {error}"]

    if bad:
        problems.append(f"повреждённый файл в архиве: {bad}")

    missing = sorted(wanted - names)
    extra = sorted(names - wanted)
    for name in missing:
        problems.append(f"нет в архиве: {name}")
    for name in extra:
        problems.append(f"лишний файл: {name}")

    required = {str(Path(ROOT_NAME) / item) for item in REQUIRED_FILES}
    for name in sorted(required - names):
        if f"нет в архиве: {name}" not in problems:
            problems.append(f"нет обязательного файла: {name}")

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Собрать архив игры и проверить состав.")
    parser.add_argument(
        "--out",
        type=Path,
        default=PROJECT_ROOT.parent / "japanese_crossword.zip",
        help="путь архива (по умолчанию рядом с проектом)",
    )
    parser.add_argument("--check", action="store_true", help="только проверить существующий архив")
    args = parser.parse_args(argv)

    if args.check:
        problems = verify(args.out)
        if problems:
            print(f"Архив {args.out} неполон:", file=sys.stderr)
            for line in problems:
                print(f"  - {line}", file=sys.stderr)
            return 2
        print(f"Архив {args.out}: состав совпадает с проектом.")
        return 0

    return build(args.out)


if __name__ == "__main__":
    raise SystemExit(main())
