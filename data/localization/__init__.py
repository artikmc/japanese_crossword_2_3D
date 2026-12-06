"""Локализация интерфейса: языки, словари и менеджер текущего языка."""
from .languages import LANGUAGES, LANGUAGE_ORDER, LANGUAGE_CODES, normalize_code
from .localization import TRANSLATIONS
from .manager import LocalizationManager, get_manager, set_language, t

__all__ = [
    "LANGUAGES",
    "LANGUAGE_ORDER",
    "LANGUAGE_CODES",
    "TRANSLATIONS",
    "LocalizationManager",
    "get_manager",
    "set_language",
    "t",
    "normalize_code",
]
