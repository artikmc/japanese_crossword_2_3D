"""Библиотека уровней: встроенные JSON, сгенерированные игроком и импорт.

Встроенные уровни читаются из data/levels/*.json при первом обращении.
Сгенерированные уровни хранятся в памяти и (по желанию) записываются в
data/generated, чтобы игрок мог вернуться к ним позже.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from config import LEVELS_DIR
from core.grid import Puzzle

GENERATED_DIR = Path(LEVELS_DIR).parent / "generated"
SIZE_ORDER = (5, 10, 15)
DIFFICULTY_ORDER = ("easy", "medium", "hard")


def _sort_key(puzzle: Puzzle):
    size_index = SIZE_ORDER.index(puzzle.rows) if puzzle.rows in SIZE_ORDER else 99
    difficulty_index = (
        DIFFICULTY_ORDER.index(puzzle.difficulty)
        if puzzle.difficulty in DIFFICULTY_ORDER
        else 99
    )
    return (size_index, difficulty_index, puzzle.id)


class LevelLibrary:
    """Каталог уровней с фильтрацией по размеру, сложности и источнику."""

    def __init__(self, levels_dir: Optional[Path] = None) -> None:
        self.levels_dir = Path(levels_dir) if levels_dir else Path(LEVELS_DIR)
        self._builtin: List[Puzzle] = []
        self._generated: List[Puzzle] = []
        self._loaded = False
        self._errors: List[str] = []

    # ------------------------------------------------------------- загрузка
    def load(self, force: bool = False) -> None:
        if self._loaded and not force:
            return
        self._builtin = []
        self._errors = []
        if self.levels_dir.is_dir():
            for path in sorted(self.levels_dir.glob("*.json")):
                try:
                    with open(path, "r", encoding="utf-8") as handle:
                        data = json.load(handle)
                    if isinstance(data, list):
                        for item in data:
                            self._builtin.append(Puzzle.from_dict(item))
                    elif isinstance(data, dict):
                        self._builtin.append(Puzzle.from_dict(data))
                except (OSError, ValueError, KeyError, TypeError) as error:
                    self._errors.append(f"{path.name}: {error}")
        self._builtin.sort(key=_sort_key)
        self._loaded = True

    def load_generated(self, directory: Optional[Path] = None) -> None:
        """Подхватить ранее сохранённые сгенерированные уровни."""
        target = Path(directory) if directory else GENERATED_DIR
        if not target.is_dir():
            return
        existing = {puzzle.id for puzzle in self._generated}
        for path in sorted(target.glob("*.json")):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                puzzle = Puzzle.from_dict(data)
                if puzzle.id not in existing:
                    self._generated.append(puzzle)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self._generated.sort(key=_sort_key)

    @property
    def errors(self) -> List[str]:
        return list(self._errors)

    # --------------------------------------------------------------- доступ
    def builtin(self) -> List[Puzzle]:
        self.load()
        return list(self._builtin)

    def generated(self) -> List[Puzzle]:
        return list(self._generated)

    def all(self) -> List[Puzzle]:
        return self.builtin() + self.generated()

    def sizes(self) -> List[int]:
        values = {puzzle.rows for puzzle in self.all()}
        return sorted(values)

    def get(self, level_id: str) -> Optional[Puzzle]:
        for puzzle in self.all():
            if puzzle.id == level_id:
                return puzzle
        return None

    def filter(
        self,
        size: Optional[int] = None,
        difficulty: Optional[str] = None,
        source: Optional[str] = None,
    ) -> List[Puzzle]:
        items = self.all()
        if size:
            items = [puzzle for puzzle in items if puzzle.rows == size and puzzle.cols == puzzle.rows]
        if difficulty:
            items = [puzzle for puzzle in items if puzzle.difficulty == difficulty]
        if source == "builtin":
            items = [puzzle for puzzle in items if puzzle.source != "generated"]
        elif source == "generated":
            items = [puzzle for puzzle in items if puzzle.source == "generated"]
        return items

    def by_size(self, size: int) -> List[Puzzle]:
        return [puzzle for puzzle in self.all() if puzzle.rows == size]

    def next_level(self, current_id: str) -> Optional[Puzzle]:
        """Следующий уровень той же сложности и размера (или любой следующий)."""
        ordered = sorted(self.all(), key=_sort_key)
        for index, puzzle in enumerate(ordered):
            if puzzle.id == current_id and index + 1 < len(ordered):
                return ordered[index + 1]
        return None

    # ---------------------------------------------------- сгенерированные
    def add_generated(self, puzzle: Puzzle, persist: bool = True) -> Puzzle:
        """Добавить сгенерированный уровень в каталог (и, по желанию, на диск)."""
        self._generated = [item for item in self._generated if item.id != puzzle.id]
        self._generated.append(puzzle)
        self._generated.sort(key=_sort_key)
        if persist:
            try:
                target = GENERATED_DIR / f"{puzzle.id}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                data = puzzle.to_dict()
                data["row_clues"] = [list(clue) for clue in puzzle.row_clues]
                data["col_clues"] = [list(clue) for clue in puzzle.col_clues]
                target.write_text(
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8",
                )
            except OSError:
                # Уровень остаётся доступным в памяти текущей сессии.
                pass
        return puzzle

    def clear_generated(self, remove_files: bool = True) -> None:
        self._generated = []
        if remove_files and GENERATED_DIR.is_dir():
            for path in GENERATED_DIR.glob("*.json"):
                try:
                    path.unlink()
                except OSError:
                    continue

    def count(self) -> Dict[str, int]:
        items = self.all()
        return {
            "total": len(items),
            "builtin": sum(1 for puzzle in items if puzzle.source != "generated"),
            "generated": sum(1 for puzzle in items if puzzle.source == "generated"),
        }


_LIBRARY: Optional[LevelLibrary] = None


def get_library() -> LevelLibrary:
    global _LIBRARY
    if _LIBRARY is None:
        _LIBRARY = LevelLibrary()
        _LIBRARY.load()
        _LIBRARY.load_generated()
    return _LIBRARY
