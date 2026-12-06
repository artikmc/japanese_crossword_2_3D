"""Фон окна и анимация лепестков сакуры.

BackgroundCanvas занимает всё окно и рисует:
* фоновое изображение (background.jpg) или градиент из темы;
* падающие лепестки — PhotoImage из data/assets/particles.

Анимация использует один цикл after() и автоматически останавливается,
когда окно скрыто, чтобы не тратить ресурсы.
"""
from __future__ import annotations

import math
import random
import tkinter as tk
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import IMAGES_DIR, PARTICLES_DIR

PETAL_FILES = ("sakura_petal.png", "sakura_petal_1.png", "sakura_petal_2.png", "sakura_petal_3.png")
FRAME_MS = 40


class BackgroundCanvas(tk.Canvas):
    """Холст с фоном и лепестками; поверх него размещаются экраны игры."""

    def __init__(self, master: tk.Misc, theme: Dict[str, str], **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.theme = theme
        self._background_image = None
        self._gradient_items: List[int] = []
        self._petals: List[Dict[str, Any]] = []
        self._petal_images: List[Any] = []
        self._animation_job: Optional[str] = None
        self._running = False
        self._particles_enabled = True
        self._density = 32
        self._mode = "sakura"
        self._size = (1, 1)
        self.bind("<Configure>", self._on_resize)
        self._load_images()

    # ------------------------------------------------------------- загрузка
    def _load_images(self) -> None:
        self._background_source = IMAGES_DIR / "background.jpg"
        self._background_cache: dict = {}
        self._background_image = self._load_photo(IMAGES_DIR / "background.jpg")
        images = []
        for name in PETAL_FILES:
            photo = self._load_photo(PARTICLES_DIR / name)
            if photo is not None:
                images.append(photo)
        self._petal_images = images

    @staticmethod
    def _load_photo(path: Path) -> Any:
        if not path.is_file():
            return None
        try:
            from PIL import Image, ImageTk

            return ImageTk.PhotoImage(Image.open(path))
        except Exception:
            try:
                return tk.PhotoImage(file=str(path))
            except Exception:
                return None

    # -------------------------------------------------------------- настройка
    def configure_style(
        self,
        theme: Dict[str, str],
        mode: str = "sakura",
        particles: bool = True,
        density: int = 32,
    ) -> None:
        self.theme = theme
        self._mode = mode
        self._particles_enabled = bool(particles)
        self._density = max(0, min(120, int(density)))
        self.configure(bg=theme["bg"])
        self._draw_background()
        self._rebuild_petals()

    def _on_resize(self, event: tk.Event) -> None:
        self._size = (max(1, event.width), max(1, event.height))
        self._draw_background()
        self._rebuild_petals()

    # ---------------------------------------------------------------- рисунок
    def _draw_background(self) -> None:
        width, height = self._size
        self.delete("bg")
        self._gradient_items = []
        if self._mode == "sakura" and self._background_image is not None:
            image = self._background_for(width, height)
            self.create_image(0, 0, image=image, anchor="nw", tags="bg")
            # На тёмных темах пейзаж приглушается вуалью, чтобы панели читались.
            # Светлая «классическая» тема рассчитана на сам пейзаж: без вуали.
            if str(self.theme.get("scenic", "0")) != "1":
                veil = self.theme["overlay"]
                self.create_rectangle(0, 0, width, height, fill=veil, stipple="gray50",
                                      outline="", tags="bg")
            self.tag_lower("bg")
            return
        if self._mode == "gradient":
            top, bottom = self.theme["bg"], self.theme["panel"]
            steps = 40
            for index in range(steps):
                ratio = index / max(1, steps - 1)
                color = _mix(top, bottom, ratio)
                y0 = int(height * index / steps)
                y1 = int(height * (index + 1) / steps) + 1
                item = self.create_rectangle(0, y0, width, y1, fill=color, outline="", tags="bg")
                self._gradient_items.append(item)
        self.tag_lower("bg")

    def _background_for(self, width: int, height: int):
        """Фон, обрезанный/уменьшенный под текущий размер окна.

        Исходник 1600×1000 больше окна, поэтому его нельзя рисовать как есть:
        правый и нижний край обрезались бы. Кадр кэшируется по размеру.
        """
        key = (max(1, width), max(1, height))
        if key in self._background_cache:
            return self._background_cache[key]
        try:
            from PIL import Image, ImageTk

            if not self._background_source.is_file():
                return self._background_image
            source = Image.open(self._background_source).convert("RGB")
            # Заполняем окно целиком: масштаб «по большей стороне» + центральный кроп.
            scale = max(key[0] / source.width, key[1] / source.height)
            size = (max(key[0], int(source.width * scale + 0.5)),
                    max(key[1], int(source.height * scale + 0.5)))
            resized = source.resize(size, Image.LANCZOS)
            left = (size[0] - key[0]) // 2
            top = (size[1] - key[1]) // 2
            cropped = resized.crop((left, top, left + key[0], top + key[1]))
            photo = ImageTk.PhotoImage(cropped)
            # Держим только последние два размера, чтобы не расти в памяти.
            if len(self._background_cache) >= 2:
                self._background_cache.pop(next(iter(self._background_cache)))
            self._background_cache[key] = photo
            return photo
        except Exception:
            return self._background_image

    def _rebuild_petals(self) -> None:
        for item in self._petals:
            try:
                self.delete(item["id"])
            except tk.TclError:
                pass
        self._petals = []
        self.stop()
        if not self._particles_enabled or not self._petal_images or self._density <= 0:
            return
        width, height = self._size
        count = max(0, int(self._density))
        rnd = random.Random(20261205)
        for _ in range(count):
            self._petals.append(self._spawn_petal(width, height, rnd, initial=True))
        self.start()

    def _spawn_petal(self, width: int, height: int, rnd: random.Random, initial: bool = False) -> Dict[str, Any]:
        image = rnd.choice(self._petal_images)
        x = rnd.uniform(-40, width)
        y = rnd.uniform(0, height) if initial else rnd.uniform(-80, -20)
        item = self.create_image(x, y, image=image, anchor="center", tags="petal")
        return {
            "id": item,
            "image": image,
            "x": x,
            "y": y,
            "vx": rnd.uniform(-0.5, 0.9),
            "vy": rnd.uniform(0.6, 1.9),
            "phase": rnd.uniform(0, math.tau),
            "sway": rnd.uniform(0.3, 1.2),
            "angle": rnd.uniform(0, 360),
        }

    # -------------------------------------------------------------- анимация
    def start(self) -> None:
        if self._running or not self._petals:
            return
        self._running = True
        self._tick()

    def stop(self) -> None:
        self._running = False
        if self._animation_job is not None:
            try:
                self.after_cancel(self._animation_job)
            except tk.TclError:
                pass
            self._animation_job = None

    def _tick(self) -> None:
        if not self._running:
            return
        width, height = self._size
        for petal in self._petals:
            petal["phase"] += 0.02
            petal["y"] += petal["vy"]
            petal["x"] += petal["vx"] + math.sin(petal["phase"]) * petal["sway"]
            if petal["y"] > height + 40 or petal["x"] < -80 or petal["x"] > width + 80:
                fresh = self._spawn_petal(width, height, random.Random(int(petal["phase"] * 1000) % 10**6))
                petal.update({k: fresh[k] for k in ("x", "y", "vx", "vy", "phase", "sway", "image")})
                try:
                    self.itemconfigure(petal["id"], image=petal["image"])
                except tk.TclError:
                    continue
            try:
                self.coords(petal["id"], petal["x"], petal["y"])
            except tk.TclError:
                continue
        try:
            self.tag_raise("petal")
            self._animation_job = self.after(FRAME_MS, self._tick)
        except tk.TclError:
            self._running = False


def _mix(color_a: str, color_b: str, ratio: float) -> str:
    from . import mix as mix_colors

    return mix_colors(color_a, color_b, ratio)
