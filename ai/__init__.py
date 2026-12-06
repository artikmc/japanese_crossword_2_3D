"""Модуль ИИ: подсказки игроку и генерация новых кроссвордов."""
from .generator import generate_puzzle, generate_solution
from .hints import HintResult, reveal_best_cell, reveal_line, suggest_hint

__all__ = [
    "generate_puzzle",
    "generate_solution",
    "HintResult",
    "suggest_hint",
    "reveal_best_cell",
    "reveal_line",
]
