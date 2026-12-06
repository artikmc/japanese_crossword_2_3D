"""Менеджер локализации: текущий язык, перевод ключей и подписчики.

Интерфейс подписывается на изменения и перерисовывает подписи сам:

    manager = get_manager()
    manager.add_observer(window.apply_language)
    manager.set_language("en")

Модуль не импортирует tkinter, поэтому его можно тестировать без графики.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional

from .languages import LANGUAGE_CODES, LANGUAGES, available_languages, normalize_code
from .localization import TRANSLATIONS

Observer = Callable[[str], None]

DEFAULT_LANGUAGE = "ru"
FALLBACK_LANGUAGE = "ru"


class LocalizationManager:
    """Хранит активный язык и переводит ключи с подстановкой параметров."""

    def __init__(self, language: str = DEFAULT_LANGUAGE) -> None:
        self._language = normalize_code(language)
        self._observers: List[Observer] = []

    # ------------------------------------------------------------- состояние
    @property
    def language(self) -> str:
        return self._language

    @property
    def language_info(self) -> Dict[str, str]:
        return dict(LANGUAGES[self._language])

    def available_languages(self) -> List[Dict[str, str]]:
        return available_languages()

    def set_language(self, code: str) -> bool:
        """Сменить язык. Возвращает True, если подписчиков нужно уведомить."""
        code = normalize_code(code)
        if code == self._language:
            return False
        self._language = code
        for observer in list(self._observers):
            try:
                observer(code)
            except Exception:
                # Сбой одного подписчика не должен ломать смену языка.
                continue
        return True

    # ------------------------------------------------------------- перевод
    def t(self, key: str, **params: object) -> str:
        """Перевести ключ; при отсутствии — запасной язык, затем сам ключ."""
        text = self._lookup(self._language, key)
        if text is None:
            text = self._lookup(FALLBACK_LANGUAGE, key)
        if text is None:
            text = key
        if params:
            try:
                return text.format(**params)
            except (KeyError, IndexError, ValueError):
                return text
        return text

    def has(self, key: str) -> bool:
        return key in TRANSLATIONS.get(self._language, {}) or key in TRANSLATIONS.get(FALLBACK_LANGUAGE, {})

    @staticmethod
    def _lookup(code: str, key: str) -> Optional[str]:
        return TRANSLATIONS.get(code, {}).get(key)

    def missing_keys(self) -> Dict[str, List[str]]:
        """Ключи, отсутствующие в каком-либо языке (для тестов и отладки)."""
        base = set(TRANSLATIONS.get(FALLBACK_LANGUAGE, {}))
        report: Dict[str, List[str]] = {}
        for code in LANGUAGE_CODES:
            missing = sorted(base - set(TRANSLATIONS.get(code, {})))
            if missing:
                report[code] = missing
        return report

    # ----------------------------------------------------------- подписчики
    def add_observer(self, observer: Observer) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def remove_observer(self, observer: Observer) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def observers_count(self) -> int:
        return len(self._observers)


_MANAGER: Optional[LocalizationManager] = None


def get_manager() -> LocalizationManager:
    """Глобальный менеджер локализации (ленивая инициализация)."""
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = LocalizationManager()
    return _MANAGER


def set_language(code: str) -> bool:
    return get_manager().set_language(code)


def t(key: str, **params: object) -> str:
    return get_manager().t(key, **params)
