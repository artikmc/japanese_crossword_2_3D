"""Вкладка «Графика»: фон, лепестки, анимации, размер клетки."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict

from config import BACKGROUND_MODES, MAX_CELL_SIZE, MIN_CELL_SIZE
from ui import font
from ui.components.dropdown import Dropdown
from ui.components.slider import Slider
from ui.components.toggle import Toggle


class GraphicsTab(tk.Frame):
    def __init__(self, master: tk.Misc, app: Any, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["surface"], **kwargs)
        self.app = app
        self.theme = theme
        self._build()

    def _label(self, key: str) -> tk.Label:
        return tk.Label(
            self, text=self.app.t(key), bg=self.theme["surface"], fg=self.theme["text"],
            font=font(12), anchor="w",
        )

    def _build(self) -> None:
        theme = self.theme
        self.background_label = self._label("settings.graphics.background")
        self.background_label.pack(fill="x", pady=(0, 4))
        self.background_dropdown = Dropdown(
            self,
            theme,
            [(mode, self.app.t(f"settings.bg.{mode}")) for mode in BACKGROUND_MODES],
            command=self._on_background,
            value=self.app.settings.background,
        )
        self.background_dropdown.pack(fill="x", pady=(0, 14))

        row = tk.Frame(self, bg=theme["surface"])
        row.pack(fill="x", pady=(0, 4))
        self.particles_label = tk.Label(
            row, text=self.app.t("settings.graphics.particles"), bg=theme["surface"],
            fg=theme["text"], font=font(12), anchor="w",
        )
        self.particles_label.pack(side="left")
        self.particles_toggle = Toggle(
            row, theme, value=self.app.settings.particles, command=self._on_particles
        )
        self.particles_toggle.pack(side="right")

        self.density_label = self._label("settings.graphics.density")
        self.density_label.pack(fill="x", pady=(12, 0))
        self.density_slider = Slider(
            self, theme, value=self.app.settings.particle_density,
            command=self._on_density, suffix="",
        )
        self.density_slider.pack(fill="x", pady=(0, 14))

        row2 = tk.Frame(self, bg=theme["surface"])
        row2.pack(fill="x", pady=(0, 4))
        self.animations_label = tk.Label(
            row2, text=self.app.t("settings.graphics.animations"), bg=theme["surface"],
            fg=theme["text"], font=font(12), anchor="w",
        )
        self.animations_label.pack(side="left")
        self.animations_toggle = Toggle(
            row2, theme, value=self.app.settings.animations, command=self._on_animations
        )
        self.animations_toggle.pack(side="right")

        self.cell_label = self._label("settings.graphics.cell_size")
        self.cell_label.pack(fill="x", pady=(12, 0))
        self.cell_slider = Slider(
            self, theme, value=self.app.settings.cell_size, minimum=MIN_CELL_SIZE,
            maximum=MAX_CELL_SIZE, command=self._on_cell_size, suffix=" px",
        )
        self.cell_slider.pack(fill="x")

    def _on_background(self, value: str) -> None:
        self.app.settings.background = value
        self.app.apply_settings()

    def _on_particles(self, value: bool) -> None:
        self.app.settings.particles = value
        self.app.apply_settings()

    def _on_density(self, value: int) -> None:
        self.app.settings.particle_density = value
        self.app.apply_settings()

    def _on_animations(self, value: bool) -> None:
        self.app.settings.animations = value
        self.app.apply_settings()

    def _on_cell_size(self, value: int) -> None:
        self.app.settings.cell_size = value
        self.app.apply_settings()

    def apply_language(self) -> None:
        self.background_label.configure(text=self.app.t("settings.graphics.background"))
        self.particles_label.configure(text=self.app.t("settings.graphics.particles"))
        self.density_label.configure(text=self.app.t("settings.graphics.density"))
        self.animations_label.configure(text=self.app.t("settings.graphics.animations"))
        self.cell_label.configure(text=self.app.t("settings.graphics.cell_size"))
        self.background_dropdown.set_values(
            [(mode, self.app.t(f"settings.bg.{mode}")) for mode in BACKGROUND_MODES],
            self.app.settings.background,
        )

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        for label in (
            self.background_label, self.particles_label, self.density_label,
            self.animations_label, self.cell_label,
        ):
            label.configure(bg=theme["surface"], fg=theme["text"])
        for label in (self.particles_label, self.animations_label):
            label.master.configure(bg=theme["surface"])
        self.background_dropdown.set_theme(theme)
        self.density_slider.set_theme(theme)
        self.cell_slider.set_theme(theme)
        self.particles_toggle.set_theme(theme)
        self.animations_toggle.set_theme(theme)
