"""Библиотека трёхмерных уровней: встроенные JSON и сгенерированные кубы.

Встроенные уровни читаются из data/levels3d/*.json при первом обращении.
Сгенерированные живут в памяти сессии и по желанию пишутся в
data/generated3d, чтобы игрок вернулся к ним позже.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from config import LEVELS3D_DIR
from core.grid3d import Puzzle3D

GENERATED_DIR = Path(LEVELS3D_DIR).parent / "generated3d"
SIZE_ORDER = (4, 5, 6)
DIFFICULTY_ORDER = ("easy", "medium", "hard")


def _sort_key(puzzle: Puzzle3D):
    size_index = SIZE_ORDER.index(puzzle.size) if puzzle.size in SIZE_ORDER else 99
    difficulty_index = (
        DIFFICULTY_ORDER.index(puzzle.difficulty)
        if puzzle.difficulty in DIFFICULTY_ORDER
        else 99
    )
    return (size_index, difficulty_index, puzzle.id)


class Level3DLibrary:
    """Каталог кубов с фильтрацией по размеру, сложности и источнику."""

    def __init__(self, levels_dir: Optional[Path] = None) -> None:
        self.levels_dir = Path(levels_dir) if levels_dir else Path(LEVELS3D_DIR)
        self._builtin: List[Puzzle3D] = []
        self._generated: List[Puzzle3D] = []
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
                            self._builtin.append(Puzzle3D.from_dict(item))
                    elif isinstance(data, dict):
                        self._builtin.append(Puzzle3D.from_dict(data))
                except (OSError, ValueError, KeyError, TypeError) as error:
                    self._errors.append(f"{path.name}: {error}")
        self._builtin.sort(key=_sort_key)
        self._loaded = True

    def load_generated(self, directory: Optional[Path] = None) -> None:
        target = Path(directory) if directory else GENERATED_DIR
        if not target.is_dir():
            return
        existing = {puzzle.id for puzzle in self._generated}
        for path in sorted(target.glob("*.json")):
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                puzzle = Puzzle3D.from_dict(data)
                if puzzle.id not in existing:
                    self._generated.append(puzzle)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self._generated.sort(key=_sort_key)

    @property
    def errors(self) -> List[str]:
        return list(self._errors)

    # --------------------------------------------------------------- доступ
    def builtin(self) -> List[Puzzle3D]:
        self.load()
        return list(self._builtin)

    def generated(self) -> List[Puzzle3D]:
        return list(self._generated)

    def all(self) -> List[Puzzle3D]:
        return self.builtin() + self.generated()

    def sizes(self) -> List[int]:
        return sorted({puzzle.size for puzzle in self.all()})

    def get(self, level_id: str) -> Optional[Puzzle3D]:
        for puzzle in self.all():
            if puzzle.id == level_id:
                return puzzle
        return None

    def filter(
        self,
        size: Optional[int] = None,
        difficulty: Optional[str] = None,
        source: Optional[str] = None,
    ) -> List[Puzzle3D]:
        items = self.all()
        if size:
            items = [puzzle for puzzle in items if puzzle.size == size]
        if difficulty:
            items = [puzzle for puzzle in items if puzzle.difficulty == difficulty]
        if source == "builtin":
            items = [puzzle for puzzle in items if puzzle.source != "generated"]
        elif source == "generated":
            items = [puzzle for puzzle in items if puzzle.source == "generated"]
        return items

    def next_level(self, current_id: str) -> Optional[Puzzle3D]:
        ordered = sorted(self.all(), key=_sort_key)
        for index, puzzle in enumerate(ordered):
            if puzzle.id == current_id and index + 1 < len(ordered):
                return ordered[index + 1]
        return None

    # ---------------------------------------------------- сгенерированные
    def add_generated(self, puzzle: Puzzle3D, persist: bool = True) -> Puzzle3D:
        self._generated = [item for item in self._generated if item.id != puzzle.id]
        self._generated.append(puzzle)
        self._generated.sort(key=_sort_key)
        if persist:
            try:
                target = GENERATED_DIR / f"{puzzle.id}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    json.dumps(puzzle.to_dict(), ensure_ascii=False, separators=(",", ":")) + "\n",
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


_LIBRARY3D: Optional[Level3DLibrary] = None


def get_library3d() -> Level3DLibrary:
    global _LIBRARY3D
    if _LIBRARY3D is None:
        _LIBRARY3D = Level3DLibrary()
        _LIBRARY3D.load()
        _LIBRARY3D.load_generated()
    return _LIBRARY3D
