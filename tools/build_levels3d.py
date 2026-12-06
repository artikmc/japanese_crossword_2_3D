"""Сборка встроенных трёхмерных уровней.

Эскизы хранятся как слои строк; скрипт проверяет уровень (нет полостей,
решается логикой, проходим по правилу «только открытые клетки») и пишет
JSON в data/levels3d. Запуск:

    python3 -m tools.build_levels3d            # пересобрать всё
    python3 -m tools.build_levels3d --check    # только отчёт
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

from core.grid3d import Puzzle3D, validate_cube  # noqa: E402
from core.solver3d import exposed_logic_solvable, is_solved_by_logic3d  # noqa: E402

LEVELS_DIR = ROOT / "data" / "levels3d"

# key: (название-ключ, сложность, палитра, слои от переднего к заднему)
DESIGNS: Dict[str, Tuple[str, str, str, List[List[str]]]] = {
    "cube_gem_4": ("level3d.gem", "easy", "sakura", [
        ["0000", "0110", "0110", "0000"],
        ["0110", "1111", "1111", "0110"],
        ["0110", "1111", "1111", "0110"],
        ["0000", "0110", "0110", "0000"],
    ]),
    "cube_cross_4": ("level3d.cross", "easy", "sakura", [
        ["0000", "0110", "0110", "0000"],
        ["0000", "0110", "0110", "0000"],
        ["0000", "0110", "0110", "0000"],
        ["0000", "0110", "0110", "0000"],
    ]),
    "cube_pyramid_4": ("level3d.pyramid", "medium", "sakura", [
        ["0000", "0000", "0000", "0000"],
        ["0000", "0110", "0110", "0000"],
        ["0000", "0110", "0110", "0000"],
        ["0110", "1111", "1111", "0110"],
    ]),
    "cube_ring_4": ("level3d.ring", "medium", "sakura", [
        ["0000", "0000", "0000", "0000"],
        ["0000", "1111", "1111", "0000"],
        ["0000", "1111", "1111", "0000"],
        ["0000", "0000", "0000", "0000"],
    ]),
    "cube_tower_4": ("level3d.tower", "easy", "sakura", [
        ["1001", "0000", "0000", "1001"],
        ["1001", "0000", "0000", "1001"],
        ["1001", "0000", "0000", "1001"],
        ["1111", "1111", "1111", "1111"],
    ]),
    "cube_diamond_5": ("level3d.diamond", "medium", "sakura", [
        ["00000", "00000", "00100", "00000", "00000"],
        ["00000", "00100", "01110", "00100", "00000"],
        ["00100", "01110", "11111", "01110", "00100"],
        ["00000", "00100", "01110", "00100", "00000"],
        ["00000", "00000", "00100", "00000", "00000"],
    ]),
    "cube_ring_5": ("level3d.ring5", "hard", "sakura", [
        ["00000", "00000", "00000", "00000", "00000"],
        ["00000", "01110", "01110", "01110", "00000"],
        ["00000", "01110", "01110", "01110", "00000"],
        ["00000", "01110", "01110", "01110", "00000"],
        ["00000", "00000", "00000", "00000", "00000"],
    ]),
    "cube_pyramid_5": ("level3d.pyramid5", "medium", "sakura", [
        ["00000", "00000", "00100", "00000", "00000"],
        ["00000", "00100", "01110", "00100", "00000"],
        ["00100", "01110", "11111", "01110", "00100"],
        ["01110", "11111", "11111", "11111", "01110"],
        ["11111", "11111", "11111", "11111", "11111"],
    ]),
    "cube_tower_5": ("level3d.tower5", "medium", "sakura", [
        ["10001", "00000", "00000", "00000", "10001"],
        ["10001", "00000", "00000", "00000", "10001"],
        ["10001", "00000", "00000", "00000", "10001"],
        ["10001", "00000", "00000", "00000", "10001"],
        ["11111", "11111", "11111", "11111", "11111"],
    ]),
    "cube_heart_5": ("level3d.heart", "hard", "sakura", [
        ["01110", "11111", "11111", "01110", "00100"],
        ["01110", "11111", "11111", "01110", "00100"],
        ["01110", "11111", "11111", "01110", "00100"],
        ["01110", "11111", "11111", "01110", "00100"],
        ["01110", "11111", "11111", "01110", "00100"],
    ]),
    "cube_gem_5": ("level3d.gem5", "hard", "sakura", [
        ["00000", "00000", "00000", "00000", "00000"],
        ["00000", "01110", "01110", "01110", "00000"],
        ["00000", "01110", "11111", "01110", "00000"],
        ["00000", "01110", "01110", "01110", "00000"],
        ["00000", "00000", "00000", "00000", "00000"],
    ]),
}


def build_one(key: str, design: Tuple[str, str, str, List[List[str]]]) -> Puzzle3D:
    title_key, difficulty, palette, layers = design
    return Puzzle3D(
        id=key,
        size=len(layers),
        solution=tuple(tuple(tuple(ch == "1" for ch in row) for row in layer) for layer in layers),  # type: ignore[arg-type]
        title_key=title_key,
        difficulty=difficulty,
        palette=palette,
    )


def check_all(verbose: bool = True) -> int:
    problems = 0
    for key, design in DESIGNS.items():
        puzzle = build_one(key, design)
        issues = validate_cube(puzzle)
        logic = is_solved_by_logic3d(puzzle)
        playable = exposed_logic_solvable(puzzle)
        status = "ok"
        if issues or not logic or not playable:
            status = "ПРОБЛЕМА"
            problems += 1
        if verbose:
            print(
                f"{key:16s} {puzzle.size}³ filled={puzzle.filled_count:3d}/{puzzle.cell_count:<3d} "
                f"logic={'да' if logic else 'нет'} playable={'да' if playable else 'нет'} {status}"
            )
            for issue in issues:
                print(f"    · {issue}")
    return problems


def write_levels() -> None:
    LEVELS_DIR.mkdir(parents=True, exist_ok=True)
    for key, design in DESIGNS.items():
        puzzle = build_one(key, design)
        target = LEVELS_DIR / f"{key}.json"
        target.write_text(
            json.dumps(puzzle.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Сборка трёхмерных уровней")
    parser.add_argument("--check", action="store_true", help="только проверить, без записи")
    args = parser.parse_args(argv)
    problems = check_all()
    if args.check:
        return 1 if problems else 0
    if problems:
        print("Есть проблемные уровни — запись отменена.")
        return 1
    write_levels()
    print(f"Записано уровней: {len(DESIGNS)} в {LEVELS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
