"""Вкладка «Звук»: общий выключатель, громкость и проверка звука."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict

from ui import font
from ui.components.slider import Slider
from ui.components.toggle import Toggle


class SoundTab(tk.Frame):
    def __init__(self, master: tk.Misc, app: Any, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.app = app
        self.theme = theme
        self._build()

    def _build(self) -> None:
        theme = self.theme
        pad = {"padx": 4, "pady": 6}

        row = tk.Frame(self, bg=theme["surface"])
        row.pack(fill="x", **pad)
        self.enabled_label = tk.Label(
            row, text=self.app.t("settings.sound.enabled"), bg=theme["surface"],
            fg=theme["text"], font=font(12), anchor="w",
        )
        self.enabled_label.pack(side="left")
        self.enabled_toggle = Toggle(
            row, theme, value=not self.app.settings.muted, command=self._on_toggle
        )
        self.enabled_toggle.pack(side="right")

        self.volume_label = tk.Label(
            self, text=self.app.t("settings.sound.volume"), bg=theme["surface"],
            fg=theme["text"], font=font(12), anchor="w",
        )
        self.volume_label.pack(fill="x", pady=(12, 0))
        self.volume_slider = Slider(
            self, theme, value=self.app.settings.sfx_volume, command=self._on_volume
        )
        self.volume_slider.pack(fill="x")

        self.test_button = tk.Button(
            self, text=self.app.t("settings.sound.test"), command=lambda: self.app.play("win"),
            bg=theme["surface_alt"], fg=theme["text"], relief="flat", bd=0,
            highlightthickness=0, padx=12, pady=6, font=font(11), cursor="hand2",
            activebackground=theme["accent_soft"], activeforeground=theme["text"],
        )
        self.test_button.pack(anchor="w", pady=(14, 0))

        self.status_label = tk.Label(
            self, text="", bg=theme["surface"], fg=theme["muted"], font=font(10), anchor="w",
        )
        self.status_label.pack(fill="x", pady=(10, 0))
        self._refresh_status()

    def _on_toggle(self, value: bool) -> None:
        self.app.settings.muted = not value
        self.app.apply_settings()
        self._refresh_status()

    def _on_volume(self, value: int) -> None:
        self.app.settings.sfx_volume = value
        self.app.apply_settings()
        self._refresh_status()

    def _refresh_status(self) -> None:
        status = self.app.sound.status()
        keys = {
            "off": "settings.sound.off",
            "unavailable": "settings.sound.off",
            "no-files": "settings.sound.off",
            "ready": "settings.sound.volume",
        }
        text = self.app.t(keys.get(status, "settings.sound.volume"))
        if status == "ready":
            text = f"{self.app.t('settings.sound.volume')}: {self.volume_slider.get()}%"
        self.status_label.configure(text=text)

    def apply_language(self) -> None:
        self.enabled_label.configure(text=self.app.t("settings.sound.enabled"))
        self.volume_label.configure(text=self.app.t("settings.sound.volume"))
        self.test_button.configure(text=self.app.t("settings.sound.test"))
        self._refresh_status()

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.enabled_label.configure(bg=theme["surface"], fg=theme["text"])
        self.volume_label.configure(bg=theme["surface"], fg=theme["text"])
        self.status_label.configure(bg=theme["surface"], fg=theme["muted"])
        self.test_button.configure(
            bg=theme["surface_alt"], fg=theme["text"], activebackground=theme["accent_soft"]
        )
        self.volume_slider.set_theme(theme)
        self.enabled_toggle.set_theme(theme)
