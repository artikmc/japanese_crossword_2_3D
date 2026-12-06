"""Звуковые эффекты.

На Windows используется winsound (встроен в Python), на Linux/macOS —
внешний проигрыватель, если он есть в системе. Если проиграть нечем,
игра работает без звука и не падает.

Громкость регулируется программно: winmm поддерживает только «вкл/выкл»,
поэтому при низкой громкости звук просто не проигрывается, а ползунок
в настройках задаёт порог. Для точной громкости нужен отдельный микшер,
которого в стандартной библиотеке нет.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

from config import SOUNDS_DIR

SOUND_NAMES = ("click", "fill", "mark", "error", "win")


class SoundManager:
    """Проигрывает короткие WAV-файлы из data/assets/sounds."""

    def __init__(self, sounds_dir: Optional[Path] = None, volume: int = 70, muted: bool = False) -> None:
        self.sounds_dir = Path(sounds_dir) if sounds_dir else Path(SOUNDS_DIR)
        self.volume = max(0, min(100, int(volume)))
        self.muted = bool(muted)
        self._paths: Dict[str, Path] = {}
        self._player = self._detect_player()
        self._warned = False
        for name in SOUND_NAMES:
            path = self.sounds_dir / f"{name}.wav"
            if path.is_file():
                self._paths[name] = path

    # ------------------------------------------------------------- настройки
    def set_volume(self, volume: int) -> None:
        self.volume = max(0, min(100, int(volume)))

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)

    @property
    def available(self) -> bool:
        return bool(self._paths) and self._player is not None

    # ------------------------------------------------------------- проигрыш
    def play(self, name: str) -> bool:
        """Проиграть звук. Возвращает True, если звук действительно запущен."""
        if self.muted or self.volume <= 0:
            return False
        path = self._paths.get(name)
        if path is None or self._player is None:
            return False
        try:
            if self._player == "winsound":
                import winsound  # type: ignore[import-not-found]

                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
                return True
            if self._player in ("paplay", "aplay"):
                subprocess.Popen(
                    [self._player, str(path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            if self._player == "afplay":
                subprocess.Popen(
                    ["afplay", str(path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
        except Exception:
            if not self._warned:
                self._warned = True
            return False
        return False

    @staticmethod
    def _detect_player() -> Optional[str]:
        if sys.platform == "win32":
            try:
                import winsound  # noqa: F401

                return "winsound"
            except Exception:
                return None
        for candidate in ("paplay", "aplay", "afplay"):
            if shutil.which(candidate):
                return candidate
        return None

    def status(self) -> str:
        """Человекочитаемое состояние звука — для настроек и диагностики."""
        if self.muted:
            return "off"
        if self._player is None:
            return "unavailable"
        if not self._paths:
            return "no-files"
        return "ready"
