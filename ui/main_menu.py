"""Главное меню в стиле эталонного оформления.

Композиция повторяет эталон: флаги языков сверху, крупный заголовок,
большие скруглённые кнопки по центру и подпись внизу. Всё меню рисуется на
одном Canvas — так скруглённые кнопки и подсветка при наведении выглядят
одинаково на любой платформе, а не зависят от оформления системных кнопок.

Быстрый старт (размер и сложность), список уровней, 3D-кубы, настройки,
генератор, справка и выход остаются на месте: механика экрана не менялась.
"""
from __future__ import annotations

import math
import tkinter as tk
import webbrowser
from typing import Any, Callable, Dict, List, Optional, Tuple

from config import APP_VERSION
from core.grid import Puzzle
from ui import font, mix, rounded_rect
from ui.menu_layout import AUTHOR_URL, Item, MenuLayout, credits_color, menu_layout

SIZE_VALUES = (5, 10, 15)
DIFFICULTY_VALUES = ("easy", "medium", "hard")


def _load_petal(path: Any, size: int) -> Any:
    """Уменьшенный лепесток для анимации на канве меню."""
    try:
        from PIL import Image, ImageTk

        image = Image.open(path).convert("RGBA")
        ratio = size / max(image.width, image.height)
        resized = image.resize((max(1, int(image.width * ratio)), max(1, int(image.height * ratio))),
                               Image.LANCZOS)
        return ImageTk.PhotoImage(resized)
    except Exception:
        return None


class MainMenu(tk.Frame):
    """Экран главного меню: один Canvas и зоны нажатия по раскладке."""

    def __init__(self, master: tk.Misc, app: Any, theme: Optional[Dict[str, str]] = None, **kwargs: Any) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        theme = theme or app.theme
        super().__init__(master, bg=theme["bg"], **kwargs)
        self.app = app
        self.theme = theme
        self._layout: Optional[MenuLayout] = None
        self._hover: Optional[str] = None
        self._sakura_cache: Optional[Tuple[Tuple[int, int], Any]] = None
        self._background_cache: Optional[Tuple[Tuple[int, int], Any]] = None
        self._petals: List[Dict[str, Any]] = []
        self._petal_job: Optional[str] = None
        self._petal_size: Tuple[int, int] = (0, 0)
        # Подсветка подписи автора: наведение и нажатие.
        self._credits_hover = False
        self._credits_press = False

        self.canvas = tk.Canvas(self, bg=theme["bg"], bd=0, highlightthickness=0, cursor="arrow")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self._redraw())
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    # ------------------------------------------------------------------ данные
    def _size_index(self) -> int:
        try:
            return SIZE_VALUES.index(self.app.quick_size)
        except ValueError:
            return 1

    def _difficulty_index(self) -> int:
        try:
            return DIFFICULTY_VALUES.index(self.app.quick_difficulty)
        except ValueError:
            return 1

    def _progress_text(self) -> str:
        total = len(self.app.library.all())
        done = sum(1 for puzzle in self.app.library.all() if self.app.progress.is_solved(puzzle.id))
        return self.app.t("levels.progress", done=done, total=total)

    def _flag_photo(self, code: str, size: Tuple[int, int]) -> Any:
        try:
            return self.app.flags.thumbnail(code, size[0], size[1])
        except Exception:
            return None

    # ----------------------------------------------------------------- рисунок
    def _redraw(self) -> None:
        width = max(320, self.canvas.winfo_width())
        height = max(360, self.canvas.winfo_height())
        layout = menu_layout(width, height)
        self._layout = layout
        theme = self.theme
        canvas = self.canvas
        canvas.delete("all")

        self._draw_background(width, height)
        self._draw_petals()
        self._draw_sakura(width, height)

        canvas.create_text(
            width / 2, layout.title_y,
            text=self.app.t("app.title"),
            fill=theme.get("title", theme["accent"]),
            font=font(layout.title_size, "bold"), anchor="center",
        )

        self._draw_flags(layout)
        for item in layout.chips:
            self._draw_chip(item)
        for item in layout.primary:
            self._draw_primary(item)
        for item in layout.links:
            self._draw_link(item)

        # На пейзажном фоне низ тёмный: подписи идут светлым с тенью,
        # иначе серый цвет теряется на горах.
        scenic = str(theme.get("scenic", "0")) == "1"
        color = "#f4f8fc" if scenic else theme["muted"]
        shadow = "#20303f" if scenic else ""
        if shadow:
            canvas.create_text(width / 2 + 1, layout.progress_y + 1,
                               text=self._progress_text(), fill=shadow,
                               font=font(11), anchor="center")
        canvas.create_text(width / 2, layout.progress_y, text=self._progress_text(),
                           fill=color, font=font(11), anchor="center")

        # Подпись автора — ссылка на boosty: наведение и нажатие меняют вид.
        self._draw_credits(layout, shadow=shadow)

    def _draw_credits(self, layout: MenuLayout, shadow: str) -> None:
        """Нарисовать «© Artik_MC» внизу меню как ссылку.

        Цвет в покое — золотой ``title`` из темы (как в эталоне), при
        наведении и нажатии — светлее и с подчёркиванием. Для светлых тем
        золото смешивается с ``text``: на белом фоне чистый #cd7f32 даёт
        контраст 2.7:1 и читается плохо.
        """
        item = layout.credits
        if item is None:
            return
        theme = self.theme
        text = self.app.t("menu.credits")
        active = self._credits_hover or self._credits_press
        color = credits_color(theme, active)
        size = max(9, int(item.h * 0.52))

        if shadow:
            self.canvas.create_text(item.cx + 1, item.cy + 1, text=text, fill=shadow,
                                    font=font(size, "bold" if active else "normal"),
                                    anchor="center")
        self.canvas.create_text(
            item.cx, item.cy, text=text, fill=color,
            font=font(size, "bold" if active else "normal"), anchor="center",
        )
        if active:
            y = item.cy + item.h * 0.42
            self.canvas.create_line(item.x + 6, y, item.x + item.w - 6, y, fill=color)

    def _hit_credits(self, x: float, y: float) -> bool:
        """Попадание в подпись автора. Зона чуть шире текста: по тонкой
        строке внизу трудно попасть мышью."""
        layout = self._layout
        if layout is None or layout.credits is None:
            return False
        item = layout.credits
        pad_y, pad_x = 4.0, 10.0
        return (item.x - pad_x <= x <= item.x + item.w + pad_x
                and item.y - pad_y <= y <= item.y + item.h + pad_y)

    def _is_active(self, item: Item) -> bool:
        if item.key.startswith("size"):
            return int(item.key[4:]) == self._size_index()
        if item.key.startswith("difficulty"):
            return int(item.key[10:]) == self._difficulty_index()
        return False

    def _chip_label(self, item: Item) -> str:
        if item.key.startswith("size"):
            return self.app.t("size.label", n=SIZE_VALUES[int(item.key[4:])])
        return self.app.t(f"difficulty.{DIFFICULTY_VALUES[min(2, int(item.key[10:]))]}")

    def _draw_chip(self, item: Item) -> None:
        theme = self.theme
        active = self._is_active(item)
        hover = self._hover == item.key
        if active:
            fill, text_color = theme["accent"], theme["accent_text"]
        elif hover:
            fill, text_color = mix(theme["bg"], theme["accent"], 0.18), theme["text"]
        else:
            fill, text_color = theme["surface"], theme["text"]
        rounded_rect(self.canvas, item.x, item.y, item.x + item.w, item.y + item.h,
                     radius=item.h / 2, fill=fill, outline=theme["grid_line"], width=1)
        self.canvas.create_text(
            item.cx, item.cy, text=self._chip_label(item), fill=text_color,
            font=font(10, "bold" if active else "normal"), anchor="center",
        )

    def _draw_primary(self, item: Item) -> None:
        theme = self.theme
        hover = self._hover == item.key
        base = theme["accent"]
        fill = mix(base, "#ffffff", 0.16) if hover else base
        radius = item.h * 0.30
        rounded_rect(self.canvas, item.x + 2, item.y + 5, item.x + item.w + 2, item.y + item.h + 5,
                     radius=radius, fill=mix(theme["bg"], "#000000", 0.16), outline="")
        rounded_rect(self.canvas, item.x, item.y, item.x + item.w, item.y + item.h,
                     radius=radius, fill=fill, outline="")
        if hover:
            rounded_rect(self.canvas, item.x, item.y, item.x + item.w, item.y + item.h,
                         radius=radius, fill="", outline=theme["accent_soft"], width=2)
        self.canvas.create_text(
            item.cx, item.cy, text=self.app.t(item.label_key),
            fill=theme["accent_text"], font=font(max(13, int(item.h * 0.36)), "bold"),
            anchor="center",
        )

    def _draw_link(self, item: Item) -> None:
        theme = self.theme
        hover = self._hover == item.key
        color = theme["accent"] if hover else theme["muted"]
        self.canvas.create_text(
            item.cx, item.cy, text=self.app.t(item.label_key), fill=color,
            font=font(11, "bold" if hover else "normal"), anchor="center",
        )
        if hover:
            y = item.cy + item.h * 0.36
            self.canvas.create_line(item.x + 4, y, item.x + item.w - 4, y, fill=color)

    def _draw_flags(self, layout: MenuLayout) -> None:
        theme = self.theme
        current = self.app.settings.language
        for item in layout.flags:
            if item.key == current:
                self.canvas.create_rectangle(item.x - 3, item.y - 3, item.x + item.w + 3, item.y + item.h + 3,
                                             outline=theme["clue_done"], width=2)
            photo = self._flag_photo(item.key, (int(item.w), int(item.h)))
            if photo is not None:
                self.canvas.create_image(item.cx, item.cy, image=photo, anchor="center")
            else:
                self.canvas.create_rectangle(item.x, item.y, item.x + item.w, item.y + item.h,
                                             fill=theme["accent_soft"], outline="")
                self.canvas.create_text(item.cx, item.cy, text=item.key.upper(),
                                        fill=theme["text"], font=font(9, "bold"))
            if self._hover == item.key:
                name = self.app.localization.language_info.get("native", item.key)
                self.canvas.create_text(item.cx, item.y + item.h + 13, text=name,
                                        fill=theme["text"], font=font(9))

    def _draw_background(self, width: int, height: int) -> None:
        """Пейзаж внутри меню: экран непрозрачный, фоновый холст под ним не виден."""
        if str(self.theme.get("scenic", "0")) != "1":
            return
        try:
            from PIL import Image, ImageTk
        except Exception:
            return
        from config import IMAGES_DIR

        path = IMAGES_DIR / "background.jpg"
        if not path.is_file():
            return
        key = (width, height)
        if self._background_cache is None or self._background_cache[0] != key:
            try:
                source = Image.open(path).convert("RGB")
                scale = max(width / source.width, height / source.height)
                size = (max(width, int(source.width * scale + 0.5)),
                        max(height, int(source.height * scale + 0.5)))
                resized = source.resize(size, Image.LANCZOS)
                left = (size[0] - width) // 2
                top = (size[1] - height) // 2
                photo = ImageTk.PhotoImage(resized.crop((left, top, left + width, top + height)))
            except Exception:
                return
            self._background_cache = (key, photo)
        self.canvas.create_image(0, 0, image=self._background_cache[1], anchor="nw")

    def _ensure_petals(self, width: int, height: int) -> None:
        """Создать лепестки при первом показе или после смены размера."""
        from config import PARTICLES_DIR

        if self._petal_size == (width, height) and self._petals:
            return
        self._petal_size = (width, height)
        self._petals = []
        if not self.app.settings.particles or self.app.settings.particle_density <= 0:
            return
        photos: List[Any] = []
        for name in ("sakura_petal.png", "sakura_petal_1.png", "sakura_petal_2.png", "sakura_petal_3.png"):
            photo = _load_petal(PARTICLES_DIR / name, 22)
            if photo is not None:
                photos.append(photo)
        if not photos:
            return
        count = min(26, max(6, int(self.app.settings.particle_density // 2)))
        seed = 12345
        for index in range(count):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x = (seed % max(1, width))
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            y = (seed % max(1, height))
            self._petals.append({
                "photo": photos[index % len(photos)],
                "x": float(x), "y": float(y),
                "vy": 0.5 + (index % 5) * 0.18,
                "vx": ((index % 3) - 1) * 0.25,
                "phase": (index % 7) * 0.9,
                "item": None,
            })
        self._schedule_petal_tick()

    def _draw_petals(self) -> None:
        width = max(320, self.canvas.winfo_width())
        height = max(360, self.canvas.winfo_height())
        self._ensure_petals(width, height)
        for petal in self._petals:
            petal["item"] = self.canvas.create_image(petal["x"], petal["y"],
                                                     image=petal["photo"], anchor="center")

    def _schedule_petal_tick(self) -> None:
        if self._petal_job is not None or not self._petals:
            return
        try:
            self._petal_job = self.after(60, self._tick_petals)
        except Exception:
            self._petal_job = None

    def _tick_petals(self) -> None:
        self._petal_job = None
        if not self._petals:
            return
        width = max(320, self.canvas.winfo_width())
        height = max(360, self.canvas.winfo_height())
        for petal in self._petals:
            petal["phase"] += 0.05
            petal["x"] += petal["vx"] + math.sin(petal["phase"]) * 0.35
            petal["y"] += petal["vy"]
            if petal["y"] > height + 24:
                petal["y"] = -24.0
                petal["x"] = float((petal["x"] * 7 + 131) % max(1, width))
            if petal["x"] < -30:
                petal["x"] = width + 20.0
            elif petal["x"] > width + 30:
                petal["x"] = -20.0
            item = petal.get("item")
            if item is not None:
                try:
                    self.canvas.coords(item, petal["x"], petal["y"])
                except Exception:
                    petal["item"] = None
        self._schedule_petal_tick()

    def destroy(self) -> None:
        if self._petal_job is not None:
            try:
                self.after_cancel(self._petal_job)
            except Exception:
                pass
            self._petal_job = None
        super().destroy()

    def _draw_sakura(self, width: int, height: int) -> None:
        """Ветка сакуры слева — только для темы с пейзажем."""
        if str(self.theme.get("scenic", "0")) != "1":
            return
        try:
            from PIL import Image, ImageTk
        except Exception:
            return
        from config import IMAGES_DIR

        path = IMAGES_DIR / "sakura.png"
        if not path.is_file():
            return
        target_w = max(220, int(width * 0.44))
        key = (target_w, height)
        if self._sakura_cache is None or self._sakura_cache[0] != key:
            try:
                image = Image.open(path).convert("RGBA")
                scale = target_w / image.width
                size = (target_w, max(1, int(image.height * scale)))
                photo = ImageTk.PhotoImage(image.resize(size, Image.LANCZOS))
            except Exception:
                return
            self._sakura_cache = (key, photo)
        # Ветка обрамляет левый край: центр остаётся свободным для кнопок.
        self.canvas.create_image(-target_w * 0.22, height * 1.02,
                                 image=self._sakura_cache[1], anchor="sw")

    # ------------------------------------------------------------------- ввод
    def _hit(self, x: float, y: float) -> Optional[Item]:
        layout = self._layout
        if layout is None:
            return None
        pad = 6.0
        for group in (layout.primary, layout.links, layout.chips, layout.flags):
            for item in group:
                if (item.x - pad <= x <= item.x + item.w + pad
                        and item.y - pad <= y <= item.y + item.h + pad):
                    return item
        return None

    def _on_motion(self, event: tk.Event) -> None:
        item = self._hit(event.x, event.y)
        key = item.key if item is not None else None
        over_credits = self._hit_credits(event.x, event.y)
        changed = key != self._hover or over_credits != self._credits_hover
        if not changed:
            return
        self._hover = key
        self._credits_hover = over_credits
        self.canvas.configure(cursor="hand2" if (item is not None or over_credits) else "arrow")
        self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        if self._hover is not None or self._credits_hover or self._credits_press:
            self._hover = None
            self._credits_hover = False
            self._credits_press = False
            self.canvas.configure(cursor="arrow")
            self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        # Подпись автора проверяем раньше остальных: она лежит ниже ссылок
        # и не входит в их группу, но зона нажатия расширена.
        if self._hit_credits(event.x, event.y):
            self._credits_press = True
            self.app.play("click")
            self._redraw()
            return
        item = self._hit(event.x, event.y)
        if item is None:
            return
        self.app.play("click")
        if item.kind == "flag":
            if item.key != self.app.settings.language:
                self.app.set_language(item.key)
                self._redraw()
            return
        if item.kind == "chip":
            self._on_chip(item.key)
            return
        actions: Dict[str, Callable[[], None]] = {
            "start": self._on_start,
            "levels": self.app.show_levels,
            "levels3d": self.app.show_levels3d,
            "settings": self.app.show_settings,
            "quit": self.app.quit_app,
            "generate": self._on_generate,
            "howto": self._on_howto,
            "about": self._on_about,
        }
        action = actions.get(item.key)
        if action is not None:
            action()

    def _on_release(self, event: tk.Event) -> None:
        """Открыть boosty, если кнопку отпустили над подписью.

        Переход — по отпусканию, как у обычной ссылки: начатое на подписи
        нажатие можно увести в сторону и отменить.
        """
        pressed, self._credits_press = self._credits_press, False
        if not pressed:
            return
        if self._hit_credits(event.x, event.y):
            self.open_author_page()
        self._credits_hover = self._hit_credits(event.x, event.y)
        self._redraw()

    def open_author_page(self) -> bool:
        """Открыть страницу автора в браузере. Возвращает True, если открыли.

        Ошибку не пробрасываем: браузера может не быть, игра при этом
        остаётся рабочей. Адрес возвращается в буфер и показывается в тосте,
        чтобы ссылку можно было открыть вручную.
        """
        try:
            opened = webbrowser.open(AUTHOR_URL)
        except Exception:
            opened = False
        if not opened:
            try:
                self.clipboard_clear()
                self.clipboard_append(AUTHOR_URL)
            except tk.TclError:
                pass
            self.app.show_toast(AUTHOR_URL)
        return bool(opened)

    def _on_chip(self, key: str) -> None:
        if key.startswith("size"):
            self.app.quick_size = SIZE_VALUES[int(key[4:])]
        else:
            self.app.quick_difficulty = DIFFICULTY_VALUES[min(2, int(key[10:]))]
        self._redraw()

    # -------------------------------------------------------------- действия
    def _on_start(self) -> None:
        puzzles = self.app.library.filter(size=self.app.quick_size, difficulty=self.app.quick_difficulty)
        if not puzzles:
            puzzles = self.app.library.filter(size=self.app.quick_size)
        if not puzzles:
            self._generate_and_start()
            return
        first = NextPuzzle(puzzles).next_for(self.app.progress)
        self.app.start_level(first)

    def _on_generate(self) -> None:
        self._generate_and_start()

    def _generate_and_start(self) -> None:
        puzzle = self.app.generate_level(self.app.quick_size, self.app.quick_difficulty)
        if puzzle is None:
            self.app.show_toast(self.app.t("levels.empty"))
            return
        self.app.show_toast(self.app.t("levels.new_generated"))
        self.app.start_level(puzzle)

    def _on_howto(self) -> None:
        body = self.app.t("howto.body") + "\n\n" + self.app.t("howto3d.title") + "\n" + self.app.t("howto3d.body")
        self.app.show_info(self.app.t("howto.title"), body)

    def _on_about(self) -> None:
        self.app.show_info(self.app.t("about.title"), self.app.t("about.body", version=APP_VERSION))

    # ----------------------------------------------------------- тема и язык
    def apply_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["bg"])
        self.canvas.configure(bg=theme["bg"])
        self._sakura_cache = None
        self._background_cache = None
        self._petal_size = (0, 0)
        self._petals = []
        self._redraw()

    def apply_language(self) -> None:
        self._redraw()


class NextPuzzle:
    """Выбор первого нерешённого уровня из набора."""

    def __init__(self, puzzles: List[Puzzle]) -> None:
        self.puzzles = puzzles

    def next_for(self, progress: Any) -> Puzzle:
        for puzzle in self.puzzles:
            if not progress.is_solved(puzzle.id):
                return puzzle
        return self.puzzles[0]
