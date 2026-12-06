"""Библиотека языков интерфейса.

Каждый язык описывается кодом, названием на своём языке, английским
названием и файлом флага. Порядок LANGUAGE_ORDER задаёт список в настройках.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

LANGUAGES: Dict[str, Dict[str, str]] = {
    "ru": {"code": "ru", "native": "Русский", "english": "Russian", "flag": "ru_flag.png"},
    "en": {"code": "en", "native": "English", "english": "English", "flag": "en_flag.png"},
    "de": {"code": "de", "native": "Deutsch", "english": "German", "flag": "de_flag.png"},
    "fr": {"code": "fr", "native": "Français", "english": "French", "flag": "fr_flag.png"},
}

LANGUAGE_ORDER: Tuple[str, ...] = ("ru", "en", "de", "fr")
LANGUAGE_CODES: Tuple[str, ...] = tuple(LANGUAGES)


def normalize_code(code: str) -> str:
    """Свести «ru-RU», «RU» и подобные варианты к коду из библиотеки."""
    if not code:
        return "ru"
    base = str(code).strip().lower().replace("_", "-").split("-")[0]
    return base if base in LANGUAGES else "ru"


def language_name(code: str, in_own_language: bool = True) -> str:
    """Название языка — на своём языке или по-английски."""
    info = LANGUAGES.get(normalize_code(code), LANGUAGES["ru"])
    return info["native"] if in_own_language else info["english"]


def available_languages() -> List[Dict[str, str]]:
    """Упорядоченный список языков для интерфейса."""
    return [dict(LANGUAGES[code]) for code in LANGUAGE_ORDER]
