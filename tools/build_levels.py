"""Сборка встроенных уровней из ASCII-эскизов.

Скрипт проверяет, что каждый уровень решается логикой и имеет единственное
решение, после чего пишет JSON в data/levels. Запуск:

    python3 -m tools.build_levels            # пересобрать всё
    python3 -m tools.build_levels --check    # только отчёт, без записи
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid import Puzzle  # noqa: E402
from core.solver import count_solutions, is_solved_by_logic  # noqa: E402

LEVELS_DIR = ROOT / "data" / "levels"

# key: (название-ключ, сложность, палитра, эскиз)
DESIGNS: Dict[str, Tuple[str, str, str, List[str]]] = {
    "heart_5": ("level.heart", "easy", "sakura", [
        ".1.1.",
        "11111",
        "11111",
        ".111.",
        "..1..",
    ]),
    "arrow_5": ("level.arrow", "easy", "sakura", [
        "..1..",
        "...1.",
        "11111",
        "...1.",
        "..1..",
    ]),
    "cross_5": ("level.cross", "easy", "sakura", [
        "..1..",
        "..1..",
        "11111",
        "..1..",
        "..1..",
    ]),
    "diamond_5": ("level.diamond", "easy", "sakura", [
        "..1..",
        ".111.",
        "11111",
        ".111.",
        "..1..",
    ]),
    "house_10": ("level.house", "medium", "sakura", [
        "....11....",
        "...1111...",
        "..111111..",
        ".11111111.",
        "1111111111",
        ".11111111.",
        ".1......1.",
        ".1.1111.1.",
        ".1.1111.1.",
        ".11111111.",
    ]),
    "cat_10": ("level.cat", "medium", "sakura", [
        "..1....1..",
        "..11..11..",
        "..111111..",
        ".11111111.",
        ".11111111.",
        ".1.1111.1.",
        ".11111111.",
        "..111111..",
        "...1111...",
        "..........",
    ]),
    "mushroom_10": ("level.mushroom", "medium", "sakura", [
        "..111111..",
        ".11111111.",
        "1111111111",
        "1111111111",
        ".11111111.",
        "...1111...",
        "...1111...",
        "...1111...",
        "...1111...",
        "...1111...",
    ]),
    "rocket_15": ("level.rocket", "hard", "sakura", [
        ".......1.......",
        "......111......",
        "......111......",
        ".....11111.....",
        ".....11111.....",
        "....1111111....",
        "....1111111....",
        "...111111111...",
        "...111111111...",
        "..11111111111..",
        "..11111111111..",
        "..11.11111.11..",
        "..1...111...1..",
        ".11...111...11.",
        ".......1.......",
    ]),
    "umbrella_15": ("level.umbrella", "hard", "sakura", [
        ".......1.......",
        "......111......",
        ".....11111.....",
        "....1111111....",
        "...111111111...",
        "..11111111111..",
        ".1111111111111.",
        "111111111111111",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
    ]),
    "torii_15": ("level.torii", "hard", "sakura", [
        ".1111111111111.",
        "111111111111111",
        ".1111111111111.",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".1111111111111.",
        ".1111111111111.",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
        ".......1.......",
    ]),
    "flower_15": ("level.sakura", "hard", "sakura", [
        ".......1.......",
        "......111......",
        ".....11111.....",
        "....1111111....",
        "...111111111...",
        "..11111111111..",
        ".1111111111111.",
        "111111111111111",
        ".1111111111111.",
        "..11111111111..",
        "...111111111...",
        "....1111111....",
        ".....11111.....",
        "......111......",
        ".......1.......",
    ]),
}


def design_to_solution(rows: List[str]) -> Tuple[Tuple[bool, ...], ...]:
    width = len(rows[0])
    for index, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"Строка {index} длины {len(row)}, ожидалось {width}")
        bad = set(row) - {".", "1", "#", " "}
        if bad:
            raise ValueError(f"Строка {index} содержит недопустимые символы: {bad}")
    return tuple(tuple(ch in "1#" for ch in row) for row in rows)


def build_level(key: str, title_key: str, difficulty: str, palette: str, rows: List[str]) -> Puzzle:
    solution = design_to_solution(rows)
    puzzle = Puzzle(
        id=key,
        rows=len(solution),
        cols=len(solution[0]),
        solution=solution,
        title_key=title_key,
        difficulty=difficulty,
        source="builtin",
        palette=palette,
    )
    return puzzle


def analyze(puzzle: Puzzle) -> Dict[str, object]:
    unique = count_solutions(puzzle, limit=2, max_nodes=400_000)
    return {
        "id": puzzle.id,
        "size": f"{puzzle.rows}x{puzzle.cols}",
        "filled": puzzle.filled_count,
        "clue_cells": puzzle.clue_cells,
        "logic": is_solved_by_logic(puzzle.row_clues, puzzle.col_clues),
        "solutions": unique,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Сборка встроенных уровней")
    parser.add_argument("--check", action="store_true", help="только отчёт")
    args = parser.parse_args()

    LEVELS_DIR.mkdir(parents=True, exist_ok=True)
    accepted, rejected = [], []
    for key, (title_key, difficulty, palette, rows) in DESIGNS.items():
        puzzle = build_level(key, title_key, difficulty, palette, rows)
        report = analyze(puzzle)
        status = "OK" if report["logic"] and report["solutions"] == 1 else "REJECT"
        print(f"{status:6} {key:12} {report['size']:6} filled={report['filled']:3} logic={report['logic']} solutions={report['solutions']}")
        if status == "OK":
            accepted.append(puzzle)
        else:
            rejected.append(report)

    if rejected:
        print(f"\nНе прошли проверку: {[item['id'] for item in rejected]}")
    if not args.check:
        for puzzle in accepted:
            target = LEVELS_DIR / f"{puzzle.id}.json"
            data = puzzle.to_dict()
            data["row_clues"] = [list(clue) for clue in puzzle.row_clues]
            data["col_clues"] = [list(clue) for clue in puzzle.col_clues]
            target.write_text(
                json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
            print(f"written {target.name}")
    return 0 if not rejected else 1


if __name__ == "__main__":
    raise SystemExit(main())
