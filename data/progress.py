"""Рекорды и прогресс игрока: лучшие времена по уровням.

Хранится компактный JSON: ``{"levels": {id: {"best_time": сек, "best_hints": n,
"best_errors": n, "solved": 1}}, "last_level": id}``.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import PROGRESS_FILE


class Progress:
    """Прогресс по уровням с атомарным сохранением."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else PROGRESS_FILE
        self.data: Dict[str, Any] = {"levels": {}, "last_level": None}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        levels = data.get("levels")
        if isinstance(levels, dict):
            cleaned: Dict[str, Dict[str, Any]] = {}
            for level_id, record in levels.items():
                if not isinstance(record, dict):
                    continue
                entry: Dict[str, Any] = {}
                try:
                    entry["best_time"] = max(0, int(record.get("best_time", 0)))
                except (TypeError, ValueError):
                    entry["best_time"] = 0
                for key in ("best_hints", "best_errors", "solved"):
                    try:
                        entry[key] = max(0, int(record.get(key, 0)))
                    except (TypeError, ValueError):
                        entry[key] = 0
                cleaned[str(level_id)] = entry
            self.data["levels"] = cleaned
        last = data.get("last_level")
        if isinstance(last, str):
            self.data["last_level"] = last

    def save(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.data, ensure_ascii=False, indent=2)
        handle = tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=str(self.path.parent), prefix=".progress-", delete=False
        )
        try:
            with handle:
                handle.write(payload)
            os.replace(handle.name, self.path)
        except OSError:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
            raise
        return self.path

    # ------------------------------------------------------------- записи
    def record(self, level_id: str, seconds: float, hints: int = 0, errors: int = 0) -> bool:
        """Записать результат. Возвращает True, если это новый рекорд времени."""
        seconds = max(1, int(round(seconds)))
        levels = self.data.setdefault("levels", {})
        entry = levels.get(level_id)
        is_best = False
        if not isinstance(entry, dict):
            levels[level_id] = {
                "best_time": seconds,
                "best_hints": int(hints),
                "best_errors": int(errors),
                "solved": 1,
            }
            is_best = True
        else:
            entry["solved"] = int(entry.get("solved", 0)) + 1
            if not entry.get("best_time") or seconds < entry["best_time"]:
                entry["best_time"] = seconds
                entry["best_hints"] = int(hints)
                entry["best_errors"] = int(errors)
                is_best = True
        self.save()
        return is_best

    def best_time(self, level_id: str) -> Optional[int]:
        entry = self.data.get("levels", {}).get(level_id)
        if isinstance(entry, dict):
            value = entry.get("best_time")
            return int(value) if value else None
        return None

    def solved_count(self) -> int:
        return sum(
            1 for entry in self.data.get("levels", {}).values()
            if isinstance(entry, dict) and entry.get("solved")
        )

    def is_solved(self, level_id: str) -> bool:
        entry = self.data.get("levels", {}).get(level_id)
        return bool(isinstance(entry, dict) and entry.get("solved"))

    def set_last(self, level_id: Optional[str]) -> None:
        self.data["last_level"] = level_id
        self.save()

    def last_level(self) -> Optional[str]:
        value = self.data.get("last_level")
        return str(value) if value else None

    def clear_generated(self, prefix: str = "gen-") -> None:
        levels = self.data.get("levels", {})
        for key in list(levels):
            if key.startswith(prefix):
                del levels[key]
        self.save()

    def records(self) -> List[Dict[str, Any]]:
        """Список рекордов, отсортированный по времени."""
        items = []
        for level_id, entry in self.data.get("levels", {}).items():
            if isinstance(entry, dict):
                items.append({"id": level_id, **entry})
        items.sort(key=lambda item: item.get("best_time") or 10**9)
        return items
