"""Логика игры: модель сетки и алгоритмы проверки/решения."""
from .grid import Board, CellState, Puzzle, compute_line_clues, clues_from_solution

__all__ = ["Board", "CellState", "Puzzle", "compute_line_clues", "clues_from_solution"]
