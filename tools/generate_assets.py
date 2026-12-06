#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор графических и звуковых ассетов игры «Японский кроссворд».

Скрипт полностью автономен: сеть не используется, внешние изображения и
звуки не требуются — всё рисуется и синтезируется на лету.

Запуск:  python3 tools/generate_assets.py   (из корня проекта или любого каталога)

Создаёт (перезаписывает при повторном запуске):
    data/assets/images/background.jpg      1600x1000 JPG q92
    data/assets/images/sakura.png          700x700 RGBA
    data/assets/images/flags/*.png         96x60 RGBA (ru, en, de, fr)
    data/assets/images/icon.png            256x256 RGBA
    data/assets/particles/particle.png     64x64 RGBA
    data/assets/particles/sakura_petal*.png 64x64 RGBA (4 варианта)
    data/assets/sounds/*.wav               44100 Гц, 16 бит, моно

Детерминирован: фиксированное семя генератора случайных чисел.
"""
from __future__ import annotations

import math
import os
import random
import struct
import sys
import wave
from pathlib import Path
from typing import List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# --------------------------------------------------------------------------- константы

SEED = 20261205

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "data" / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
FLAGS_DIR = IMAGES_DIR / "flags"
PARTICLES_DIR = ASSETS_DIR / "particles"
SOUNDS_DIR = ASSETS_DIR / "sounds"
FONTS_DIR = ASSETS_DIR / "fonts"

# Палитра тёмной темы + сакура (см. config.py THEMES["dark"]).
BG_TOP = (0x15, 0x12, 0x28)
BG_BOTTOM = (0x3A, 0x1F, 0x3A)
SURFACE = (0x1B, 0x18, 0x30)
DEEP_BG = (0x12, 0x10, 0x1C)
ACCENT = (0xE2, 0x6A, 0x8D)
ACCENT_SOFT = (0xF7, 0xB7, 0xC8)
PETAL_PALE = (0xFF, 0xD7, 0xE3)
PETAL_MID = (0xEF, 0x9D, 0xB4)
MOON_LIGHT = (0xFF, 0xF2, 0xF6)
BARK = (0x6E, 0x44, 0x54)
BARK_DARK = (0x4E, 0x2F, 0x3C)

MOUNTAIN_LAYERS: Tuple[Tuple[Tuple[int, int, int], float, float, float], ...] = (
    # (цвет, базовая линия (доля высоты), амплитуда, частота)
    ((0x2E, 0x26, 0x54), 0.600, 0.055, 1.15),
    ((0x24, 0x1D, 0x43), 0.705, 0.048, 1.85),
    ((0x18, 0x13, 0x32), 0.822, 0.042, 2.70),
)

RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]

# --------------------------------------------------------------------------- мелкие утилиты


def hex_rgb(value: str) -> RGB:
    """'#rrggbb' -> (r, g, b)."""
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def with_alpha(color: RGB, alpha: int) -> RGBA:
    return (color[0], color[1], color[2], alpha)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix_rgb(a: RGB, b: RGB, t: float) -> RGB:
    return (
        int(round(lerp(a[0], b[0], t))),
        int(round(lerp(a[1], b[1], t))),
        int(round(lerp(a[2], b[2], t))),
    )


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def downscale(image: Image.Image, size: Tuple[int, int]) -> Image.Image:
    """Уменьшение с good resampling — основной способ сгладить края."""
    return image.resize(size, Image.Resampling.LANCZOS)


def supersample_canvas(size: Tuple[int, int], ss: int, mode: str = "RGBA") -> Tuple[Image.Image, ImageDraw.ImageDraw, int]:
    """Чистое полотно в ss раз больше целевого; возврат canvas, draw, ss."""
    canvas = Image.new(mode, (size[0] * ss, size[1] * ss), (0, 0, 0, 0) if mode == "RGBA" else 0)
    return canvas, ImageDraw.Draw(canvas), ss


# --------------------------------------------------------------------------- геометрия


def bezier_chain(points: Sequence[Sequence[Tuple[float, float]]], per_segment: int = 26) -> List[Tuple[float, float]]:
    """Сэмплировать цепочку кривых де Кастельжо.

    points — последовательность сегментов; каждый сегмент — список управляющих
    точек (кубика, квадратичная ...). Точки стыкуются: конец сегмента равен
    началу следующего.
    """
    path: List[Tuple[float, float]] = []
    for seg in points:
        seg = [tuple(map(float, p)) for p in seg]  # type: ignore[assignment]
        for i in range(per_segment + 1):
            t = i / per_segment
            ctrl = list(seg)
            while len(ctrl) > 1:
                ctrl = [
                    ((1.0 - t) * ctrl[j][0] + t * ctrl[j + 1][0],
                     (1.0 - t) * ctrl[j][1] + t * ctrl[j + 1][1])
                    for j in range(len(ctrl) - 1)
                ]
            if path and i == 0:
                continue
            path.append(ctrl[0])
    return path


def transform_points(pts: Sequence[Tuple[float, float]], sx: float, sy: float,
                     angle_deg: float, tx: float, ty: float) -> List[Tuple[float, float]]:
    """Масштаб -> поворот -> перенос единиц в пиксели слоя."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    out: List[Tuple[float, float]] = []
    for x, y in pts:
        X, Y = x * sx, y * sy
        out.append((tx + X * ca - Y * sa, ty + X * sa + Y * ca))
    return out


# Единичный контур лепестка сакуры: основание снизу, выемка на верхнем крае.
_PETAL_UNIT: List[List[Tuple[float, float]]] = [
    # правый бок: основание -> правое плечо
    [(0.00, 0.50), (0.30, 0.51), (0.50, 0.24), (0.46, -0.08)],
    # правое плечо -> правая вершина
    [(0.46, -0.08), (0.45, -0.36), (0.35, -0.52), (0.26, -0.49)],
    # правая вершина -> центр выемки
    [(0.26, -0.49), (0.16, -0.42), (0.07, -0.38), (0.00, -0.34)],
]


def petal_outline(cx: float, cy: float, length: float, width: float,
                  angle_deg: float) -> List[Tuple[float, float]]:
    """Контур лепестка с выемкой; (cx, cy) — центр ограничивающей рамки."""
    sx = sy = max(1.0, min(length, width))
    sx, sy = width, length
    right = bezier_chain(_PETAL_UNIT)
    left_mirror = [(-x, y) for x, y in reversed(right)][1:]  # без дубля центра выемки
    unit = right + left_mirror
    return transform_points(unit, sx, sy, angle_deg, cx, cy)


def petal_polygon_draw(draw: ImageDraw.ImageDraw, cx: float, cy: float, length: float,
                       width: float, angle_deg: float, fill: RGBA) -> None:
    draw.polygon(petal_outline(cx, cy, length, width, angle_deg), fill=fill)


# --------------------------------------------------------------------------- фоны и маски


def vertical_gradient(size: Tuple[int, int], top: RGB, bottom: RGB,
                      midpoint: RGB | None = None) -> Image.Image:
    """Вертикальный градиент (numpy), опционально через промежуточный тон."""
    w, h = size
    ys = np.linspace(0.0, 1.0, h, dtype=np.float64)
    if midpoint is None:
        channels = [np.linspace(top[c], bottom[c], h, dtype=np.float64) for c in range(3)]
    else:
        channels = []
        for c in range(3):
            curve = np.interp(ys, [0.0, 0.46, 1.0], [top[c], midpoint[c], bottom[c]])
            channels.append(curve)
    rows = np.stack(channels, axis=1)                      # (h, 3)
    arr = np.repeat(rows[:, None, :], w, axis=1)           # (h, w, 3)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def radial_glow(size: Tuple[int, int], center: Tuple[float, float], radius: float,
                power: float = 2.0) -> np.ndarray:
    """Мягкий радиальный спад 1->0 (float32, (h, w))."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / max(radius, 1e-3)
    return (1.0 - np.clip(d, 0.0, 1.0)) ** power


def vignette(size: Tuple[int, int], strength: float = 0.42, power: float = 2.4) -> np.ndarray:
    """Множитель яркости 1 в центре -> 1-strength по углам."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) / 2.0) / (w / 2.0)
    ny = (yy - (h - 1) / 2.0) / (h / 2.0)
    r = np.sqrt((nx * nx + ny * ny) / 2.0)
    return 1.0 - strength * np.clip(r, 0.0, 1.4) ** power


def rounded_mask(size: Tuple[int, int], radius: int) -> Image.Image:
    """Альфа-маска скруглённого прямоугольника (сглаженная, из 4x)."""
    canvas, draw, _ = supersample_canvas(size, 4, "L")
    draw.rounded_rectangle([0, 0, canvas.width - 1, canvas.height - 1], radius=radius * 4, fill=255)
    return canvas.resize(size, Image.Resampling.LANCZOS)


def star_field(size: Tuple[int, int], count: int, max_alpha: int = 90) -> Image.Image:
    """Единичные далёкие точки-звёзды очень низкой яркости."""
    layer, draw, ss = supersample_canvas(size, 2, "RGBA")
    for _ in range(count):
        x = random.uniform(0.02, 0.72) * size[0] * ss
        y = random.uniform(0.02, 0.50) * size[1] * ss
        r = random.uniform(0.9, 2.0) * ss
        a = int(random.uniform(max_alpha * 0.35, max_alpha))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 246, 250, a))
    return downscale(layer, size)


# --------------------------------------------------------------------------- сакура: цветы и ветви


def flower_sprite(radius: float, petal_color: RGB, accent_edge: RGB,
                  center_color: RGBA) -> Image.Image:
    """Один цветок сакуры (5 лепестков) как RGBA спрайт.

    Лепестки собираются в одну маску, затем раскрашиваются радиальным
    градиентом: так не появляется грязных перекрытий на стыках лепестков.
    """
    pad = int(math.ceil(radius * 2.9)) + 4
    size = (pad, pad)
    ss = 4
    mask = Image.new("L", (pad * ss, pad * ss), 0)
    draw = ImageDraw.Draw(mask)
    cx = cy = pad * ss / 2.0
    r = radius * ss
    for i in range(5):
        angle = i * 72.0 + 90.0
        petal_polygon_draw(draw, cx, cy, r * 1.42, r * 1.06, angle + 180.0, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(0.8, r * 0.020)))
    img = downscale(mask, size)
    m = np.asarray(img, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    d = np.sqrt((xx - size[0] / 2.0) ** 2 + (yy - size[1] / 2.0) ** 2) / max(radius, 1e-3)
    t = np.clip(d / 1.35, 0.0, 1.0)
    inner = mix_rgb(petal_color, (255, 255, 255), 0.55)
    outer = mix_rgb(petal_color, accent_edge, 0.45)
    chans = [np.interp(t, [0.0, 0.45, 1.0], [inner[c], petal_color[c], outer[c]]) for c in range(3)]
    rgb = np.stack(chans, axis=2)
    # мягкая тень под лепестками по внешнему краю
    rgb *= (0.90 + 0.10 * np.clip(1.0 - t, 0.0, 1.0))[..., None]

    out = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(m * 250.0, 0, 255).astype(np.uint8)
    sprite = Image.fromarray(out, "RGBA")

    # сердцевина и тычинки поверх (мелкие, низкой контрастности)
    detail = Image.new("RGBA", size, (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(detail)
    core = radius * 0.30
    ddraw.ellipse([cx / ss - core, cy / ss - core, cx / ss + core, cy / ss + core], fill=center_color)
    for i in range(6):
        a = math.radians(i * 60.0 + 18.0)
        sx = cx / ss + math.cos(a) * radius * 0.46
        sy = cy / ss + math.sin(a) * radius * 0.46
        rr = max(0.55, radius * 0.052)
        ddraw.line([cx / ss, cy / ss, sx, sy], fill=with_alpha(accent_edge, 110),
                   width=max(1, int(radius * 0.035)))
        ddraw.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=with_alpha(accent_edge, 190))
    sprite.alpha_composite(detail)
    return sprite


def paste_sprite(base: Image.Image, sprite: Image.Image, cx: float, cy: float) -> None:
    base.alpha_composite(sprite, (int(round(cx - sprite.width / 2.0)), int(round(cy - sprite.height / 2.0))))


def resample_path(pts: Sequence[Tuple[float, float]], step: float) -> List[Tuple[float, float]]:
    """Пройти ломаную с постоянным шагом — нужно для непрерывного «мазка»."""
    if len(pts) < 2 or step <= 0:
        return list(pts)
    out: List[Tuple[float, float]] = [pts[0]]
    carry = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 1e-9:
            continue
        pos = step - carry
        while pos <= seg:
            t = pos / seg
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            pos += step
        carry = seg - (pos - step)
    out.append(pts[-1])
    return out


def brush_stroke(draw: ImageDraw.ImageDraw, pts: Sequence[Tuple[float, float]],
                 w_start: float, w_end: float, color: RGBA) -> None:
    """Мазок кисти: плотные перекрывающиеся окружности с плавно убывающим радиусом.

    Даёт гладкую ветвь без стыков и «ступенек» между сегментами разной толщины.
    """
    if len(pts) < 2:
        return
    w_start = max(1.0, w_start)
    w_end = max(0.8, w_end)
    dense = resample_path(pts, max(0.8, w_end * 0.34))
    n = max(1, len(dense) - 1)
    for i, (x, y) in enumerate(dense):
        r = lerp(w_start, w_end, i / n) / 2.0
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def tangent_at(pts: Sequence[Tuple[float, float]], index: int) -> float:
    """Угол касательной (рад) в точке i, сглаженный по соседним точкам."""
    i0 = max(0, index - 1)
    i1 = min(len(pts) - 1, index + 1)
    dx = pts[i1][0] - pts[i0][0]
    dy = pts[i1][1] - pts[i0][1]
    return math.atan2(dy, dx)


def bud(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float,
        petal_color: RGB, sepal_color: RGB, angle_deg: float = -25.0) -> None:
    """Почка сакуры: гладкий каплевидный бутон, чуть темнее цветка.

    Никаких отдельных бликов и чашелистиков-секторов: на малом размере они
    складываются в «глаз». Объём даёт только мягкий градиент от основания.
    """
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    rx, ry = r * 0.60, r
    pts = []
    for i in range(28):
        t = 2.0 * math.pi * i / 28
        px, py = rx * math.cos(t), ry * (math.sin(t) - 0.22 * math.cos(t) ** 2)
        pts.append((cx + px * ca - py * sa, cy + px * sa + py * ca))
    draw.polygon(pts, fill=with_alpha(mix_rgb(petal_color, ACCENT, 0.55), 250))
    # основание темнее — бутон «примкнут» к ветке
    base = transform_points([(-rx * 0.9, ry * 0.35), (0.0, ry * 1.55), (rx * 0.9, ry * 0.35)],
                           1.0, 1.0, angle_deg, cx, cy)
    draw.polygon(base, fill=with_alpha(mix_rgb(sepal_color, ACCENT, 0.15), 235))


def sakura_branch(size: Tuple[int, int], ss: int, origin: Tuple[float, float],
                  reach: Tuple[float, float], curve: float,
                  trunk_width: float = 10.0, flowers: int = 12, buds: int = 6,
                  flower_scale: float = 14.0, quiet: bool = False,
                  twig_count: int = 6, twig_len: Tuple[float, float] = (0.055, 0.115),
                  ) -> Image.Image:
    """Ветка сакуры: основная ось + короткие боковые ответвления, цветы и почки.

    origin/reach — точки в долях size. Ответвления считаются от касательной к оси,
    поэтому ветка читается как единое целое, а не как набор случайных штрихов.
    Цветы собираются в небольшие кисти у кончиков ветвей.
    """
    layer, draw, _ = supersample_canvas(size, ss, "RGBA")
    W, H = size[0] * ss, size[1] * ss
    trunk = bezier_chain([[
        (origin[0] * W, origin[1] * H),
        ((lerp(origin[0], reach[0], 0.34)) * W, (origin[1] + curve * 0.12) * H),
        ((lerp(origin[0], reach[0], 0.72)) * W, (reach[1] - curve * 0.05) * H),
        (reach[0] * W, reach[1] * H),
    ]], per_segment=48)
    tapered = trunk_width * ss
    brush_stroke(draw, trunk, tapered * 1.22, tapered * 0.20, with_alpha(BARK_DARK, 255))
    brush_stroke(draw, trunk, tapered * 0.92, tapered * 0.12, with_alpha(BARK, 244))

    # Сколько веточек реально нарисовать: каждая должна заканчиваться кистью
    # цветов, иначе одинокий штрих читается как царапина. На кончик основной
    # ветки — 3 цветка, на каждую веточку — по 2.
    n = len(trunk)
    if quiet:
        twig_total = twig_count
        clusters: List[Tuple[float, float, int]] = []
    else:
        twig_total = int(max(0, min(twig_count, (flowers - 3) // 2)))
        clusters = [(trunk[-1][0], trunk[-1][1], 3)]
    slots = [int(n * f) for f in (0.36, 0.49, 0.62, 0.74, 0.85, 0.93)][:max(0, twig_total)]
    for k, idx in enumerate(slots):
        px, py = trunk[idx]
        ang = tangent_at(trunk, idx)
        side = 1.0 if k % 2 == 0 else -1.0
        side *= random.choice((1.0, 1.0, -1.0))
        spread = math.radians(random.uniform(28.0, 50.0)) * side
        direction = ang + spread
        length = random.uniform(*twig_len) * min(W, H)
        ex = px + math.cos(direction) * length
        ey = py + math.sin(direction) * length
        bow = random.uniform(0.10, 0.22) * length * side
        pts = bezier_chain([[
            (px, py),
            (px + math.cos(direction - spread * 0.3) * length * 0.42, py + math.sin(direction - spread * 0.3) * length * 0.42 - bow * 0.4),
            (px + math.cos(direction) * length * 0.78, py + math.sin(direction) * length * 0.78 - bow),
            (ex, ey),
        ]], per_segment=34)
        w0 = tapered * random.uniform(0.28, 0.40)
        brush_stroke(draw, pts, w0, max(1.0, w0 * 0.16), with_alpha(BARK_DARK, 250))
        brush_stroke(draw, pts, w0 * 0.74, max(0.8, w0 * 0.10), with_alpha(BARK, 240))
        if not quiet:
            clusters.append((ex, ey, 2))

    if quiet:
        return downscale(layer, size)

    # кисти цветов: в конце каждой ветви, оставшиеся цветы — на основную ось
    placed = 0
    for (tx, ty, want) in clusters:
        for g in range(want):
            if placed >= flowers:
                break
            radius = flower_scale * ss * random.uniform(0.86, 1.12)
            if g == 0:
                fx, fy = tx, ty
            else:
                a = random.uniform(0.0, 2 * math.pi)
                d = radius * random.uniform(1.55, 2.05)
                fx, fy = tx + math.cos(a) * d, ty + math.sin(a) * d
            sprite = flower_sprite(radius, random.choice([ACCENT_SOFT, PETAL_MID, ACCENT]),
                                   ACCENT, (255, 240, 246, 235))
            sprite = sprite.rotate(random.uniform(0, 360), resample=Image.Resampling.BICUBIC)
            paste_sprite(layer, sprite, fx, fy)
            placed += 1

    # остаток бюджета — мелкие кисти прямо на основной ветке
    while placed < flowers:
        bx, by = trunk[int(n * random.uniform(0.30, 0.95))]
        radius = flower_scale * ss * random.uniform(0.78, 0.95)
        sprite = flower_sprite(radius, random.choice([ACCENT_SOFT, PETAL_MID]), ACCENT,
                               (255, 240, 246, 235))
        sprite = sprite.rotate(random.uniform(0, 360), resample=Image.Resampling.BICUBIC)
        paste_sprite(layer, sprite, bx, by)
        placed += 1

    for i in range(buds):
        bx, by = trunk[int(n * random.uniform(0.28, 0.96))]
        bud(draw, bx + random.uniform(-1.0, 1.0) * flower_scale * ss * 0.45,
            by + random.uniform(-1.0, 1.0) * flower_scale * ss * 0.45,
            random.uniform(0.0090, 0.0120) * min(W, H), ACCENT_SOFT, BARK,
            angle_deg=random.uniform(-60.0, 60.0))

    return downscale(layer, size)


def scale_alpha(img: Image.Image, factor: float) -> Image.Image:
    """Умножить альфу спрайта на factor (для дальних/полупрозрачных объектов)."""
    if factor >= 0.999:
        return img
    r, g, b, a = img.split()
    return Image.merge("RGBA", (r, g, b, a.point(lambda v: int(v * factor))))


def petal_sprite(size: Tuple[int, int], color: RGB, angle: float, softness: float = 1.0,
                 alpha: float = 1.0) -> Image.Image:
    """Лепесток сакуры: маска формы с выемкой + мягкая градиентная раскраска.

    Раскраска считается по маске (а не слоями полупрозрачных полигонов), поэтому
    края остаются чистыми даже на тёмном фоне. Рисование в 4x с последующим
    уменьшением даёт сглаживание.
    """
    ss = 4
    w, h = size[0] * ss, size[1] * ss
    mask = Image.new("L", (w, h), 0)
    mdraw = ImageDraw.Draw(mask)
    length = h * 0.84
    petal_polygon_draw(mdraw, w / 2.0, h / 2.0, length, length * 0.92, angle, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(0.8, 0.55 * ss * softness)))
    m = np.asarray(downscale(mask, size), dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    dx = xx - size[0] / 2.0
    dy = yy - size[1] / 2.0
    a = math.radians(angle)
    lx = dx * math.cos(a) + dy * math.sin(a)      # локальная система лепестка
    ly = -dx * math.sin(a) + dy * math.cos(a)
    axis = np.clip((-ly - size[1] * 0.42) / (size[1] * 0.42), 0.0, 1.0)  # 0 у основания

    base = mix_rgb(color, (255, 255, 255), 0.34)
    tip = mix_rgb(color, ACCENT, 0.30)
    chans = [np.interp(axis, [0.0, 0.55, 1.0], [base[c], color[c], tip[c]]) for c in range(3)]
    rgb = np.stack(chans, axis=2)

    # центральная прожилка и лёгкое затемнение у самого края
    crease = np.exp(-((lx / max(1.0, size[0] * 0.055)) ** 2)) * (1.0 - axis)
    # Прожилка тонируется в розовый, а не в серый: иначе на светлом фоне
    # она читается как грязная полоса.
    shade = np.array(mix_rgb(color, ACCENT, 0.55), dtype=np.float32) / 255.0
    rgb = rgb * (1.0 - 0.10 * crease)[..., None] + (shade * 255.0) * (0.10 * crease)[..., None]
    rgb *= (0.86 + 0.14 * np.clip(m / 0.9, 0.0, 1.0))[..., None]

    out = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(m * 242.0 * alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def scatter_petals(size: Tuple[int, int], count: int, area: Tuple[float, float, float, float],
                   scale: Tuple[float, float], alpha_range: Tuple[float, float],
                   min_gap: float = 1.45,
                   avoid: Sequence[Tuple[float, float, float]] = ()) -> Image.Image:
    """Слой с редкими падающими лепестками заданной области (доли кадра).

    min_gap — минимальное расстояние между центрами (в долях размера лепестка):
    не даёт лепесткам складываться в случайные «банты» и прочую грязь.
    avoid — круги-исключения (cx, cy, r в тех же долях): лепесток не ставится
    поверх, например, диска луны, где его край читается как царапина.
    """
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    x0, y0, x1, y1 = area
    placed: List[Tuple[float, float, float]] = []
    for _ in range(count):
        for _attempt in range(24):
            d = random.uniform(*scale) * min(size)
            cx = random.uniform(x0, x1) * size[0]
            cy = random.uniform(y0, y1) * size[1]
            if any(math.hypot(cx - ax * size[0], cy - ay * size[1])
                   < (ar * min(size) + d * 0.75) for ax, ay, ar in avoid):
                continue
            if all(math.hypot(cx - px, cy - py) >= min_gap * (d + pd) / 2.0
                   for px, py, pd in placed):
                break
        else:
            continue
        placed.append((cx, cy, d))
        color = random.choice([PETAL_PALE, ACCENT_SOFT, PETAL_MID, ACCENT])
        sprite = petal_sprite((max(8, int(d)), max(8, int(d))), color,
                              random.uniform(0.0, 360.0), softness=1.15,
                              alpha=random.uniform(*alpha_range))
        paste_sprite(layer, sprite, cx, cy)
    return layer


# --------------------------------------------------------------------------- 1) background.jpg


def draw_mountains(draw: ImageDraw.ImageDraw, w: int, h: int) -> None:
    """3 слоя силуэтов гор: чем ближе, тем темнее."""
    for idx, (color, base_frac, amp_frac, freq) in enumerate(MOUNTAIN_LAYERS):
        phase = 1.7 * idx
        pts: List[Tuple[float, float]] = []
        for x in range(0, w + 1, 2):
            t = x / w
            y = (base_frac
                 - amp_frac * math.sin(math.pi * (t * freq + phase * 0.35)) * 0.62
                 - amp_frac * 0.40 * math.sin(math.pi * (t * freq * 2.7 + phase + 0.9))
                 - amp_frac * 0.22 * math.sin(math.pi * (t * freq * 5.3 + phase + 2.1)))
            pts.append((x, y * h))
        polygon = pts + [(w * 1.5, h * 1.6), (-w * 0.5, h * 1.6)]
        draw.polygon(polygon, fill=color)
        rim = mix_rgb(color, (0x6C, 0x57, 0x96), 0.55 - 0.14 * idx)
        draw.line(pts, fill=with_alpha(rim, 150), width=max(1, int(h * 0.0012)))


def draw_moon(base: np.ndarray, size: Tuple[int, int]) -> None:
    """Луна: мягкое розово-белое свечение + диск с лёгким лимбом."""
    w, h = size
    cx, cy = w * 0.822, h * 0.205
    radius = h * 0.098
    glow = radial_glow(size, (cx, cy), radius * 5.2, power=2.2)
    halo = radial_glow(size, (cx, cy), radius * 2.05, power=2.8)
    tint = np.array(MOON_LIGHT, dtype=np.float32)
    for c in range(3):
        base[:, :, c] += tint[c] * (glow * 0.34 + halo * 0.30)

    disc = Image.new("L", (w, h), 0)
    ddraw = ImageDraw.Draw(disc)
    ddraw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=255)
    disc = disc.filter(ImageFilter.GaussianBlur(max(1.5, radius * 0.045)))
    a = (np.asarray(disc, dtype=np.float32) / 255.0)[..., None]
    core = np.array((255, 244, 247), dtype=np.float32)
    edge = np.array((255, 224, 234), dtype=np.float32)
    # лёгкое внутреннее затенение, чтобы диск не выглядел плоским
    inner = radial_glow(size, (cx - radius * 0.18, cy - radius * 0.20), radius * 1.25, power=1.1)
    shade = core[None, None, :] * inner[..., None] + edge[None, None, :] * (1.0 - inner[..., None])
    base[:] = base * (1.0 - a) + shade * a


def make_background(path: Path) -> None:
    W, H = 1600, 1000
    mid = mix_rgb(BG_TOP, BG_BOTTOM, 0.55)
    base_img = vertical_gradient((W, H), BG_TOP, BG_BOTTOM, midpoint=mid)
    base = np.asarray(base_img, dtype=np.float32)
    # едва заметное свечение у горизонта слева — убирает «плоскость»
    horizon = radial_glow((W, H), (W * 0.30, H * 0.72), H * 0.62, power=2.6)
    base += np.array((0x40, 0x2A, 0x4A), dtype=np.float32)[None, None, :] * horizon[..., None] * 0.30
    draw_moon(base, (W, H))
    base = np.clip(base, 0, 255)
    img = Image.fromarray(base.astype(np.uint8), "RGB")
    img = Image.alpha_composite(img.convert("RGBA"), star_field((W, H), count=48, max_alpha=86))

    # дальние планы рисуем в 2x и уменьшаем — мягкие гребни без «лесенок»
    ss = 2
    scene, sdraw, _ = supersample_canvas((W, H), ss, "RGBA")
    draw_mountains(sdraw, W * ss, H * ss)
    img = Image.alpha_composite(img.convert("RGBA"), downscale(scene, (W, H)))

    branch = sakura_branch((W, H), ss=2, origin=(-0.055, 1.045), reach=(0.315, 0.700),
                           curve=0.905, trunk_width=11.0, flowers=11, buds=4,
                           flower_scale=12.0, twig_count=5, twig_len=(0.045, 0.085))
    img.alpha_composite(branch)

    # редкие падающие лепестки: мелкие, полупрозрачные, только в небе
    img.alpha_composite(scatter_petals((W, H), count=15, area=(0.08, 0.04, 0.97, 0.72),
                                       scale=(0.013, 0.026), alpha_range=(0.32, 0.68),
                                       avoid=((0.822, 0.205, 0.115),)))

    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    arr *= vignette((W, H), strength=0.40, power=2.3)[..., None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    img.save(path, "JPEG", quality=92, optimize=True, progressive=True)


# --------------------------------------------------------------------------- 2) sakura.png


def make_sakura(path: Path) -> None:
    size = (700, 700)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    branch = sakura_branch(size, ss=4, origin=(-0.045, 1.055), reach=(0.90, 0.105),
                           curve=0.86, trunk_width=13.0, flowers=16, buds=7,
                           flower_scale=15.0, twig_count=7, twig_len=(0.055, 0.105))
    img.alpha_composite(branch)
    img.alpha_composite(scatter_petals(size, count=7, area=(0.42, 0.42, 0.98, 0.98),
                                       scale=(0.045, 0.075), alpha_range=(0.55, 0.90)))
    img.save(path, "PNG", optimize=True)


# --------------------------------------------------------------------------- 3) флаги


def finish_flag(canvas: Image.Image, size: Tuple[int, int],
                border: RGBA = (255, 255, 255, 70)) -> Image.Image:
    """Скругление углов + тонкая полупрозрачная рамка."""
    img = downscale(canvas, size)
    mask = rounded_mask(size, 6)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    d = ImageDraw.Draw(out)
    d.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=6, outline=(0, 0, 0, 90), width=2)
    d.rounded_rectangle([1, 1, size[0] - 2, size[1] - 2], radius=5, outline=border, width=1)
    return out


def make_flag_ru(size: Tuple[int, int], ss: int) -> Image.Image:
    canvas, draw, _ = supersample_canvas(size, ss)
    w, h = size[0] * ss, size[1] * ss
    bands = [(0xF4, 0xF4, 0xF6), hex_rgb("#0039a6"), hex_rgb("#d52b1e")]
    for i, color in enumerate(bands):
        y0 = int(round(i * h / 3))
        y1 = int(round((i + 1) * h / 3))
        draw.rectangle([0, y0, w, y1], fill=color)
    return finish_flag(canvas, size)


def make_flag_de(size: Tuple[int, int], ss: int) -> Image.Image:
    canvas, draw, _ = supersample_canvas(size, ss)
    w, h = size[0] * ss, size[1] * ss
    bands = [(0x14, 0x14, 0x16), hex_rgb("#dd0000"), hex_rgb("#ffce00")]
    for i, color in enumerate(bands):
        y0 = int(round(i * h / 3))
        y1 = int(round((i + 1) * h / 3))
        draw.rectangle([0, y0, w, y1], fill=color)
    return finish_flag(canvas, size, border=(255, 255, 255, 86))


def make_flag_fr(size: Tuple[int, int], ss: int) -> Image.Image:
    canvas, draw, _ = supersample_canvas(size, ss)
    w, h = size[0] * ss, size[1] * ss
    bands = [hex_rgb("#0055a4"), (0xF4, 0xF4, 0xF6), hex_rgb("#ef4135")]
    for i, color in enumerate(bands):
        x0 = int(round(i * w / 3))
        x1 = int(round((i + 1) * w / 3))
        draw.rectangle([x0, 0, x1, h], fill=color)
    return finish_flag(canvas, size)


def make_flag_uk(size: Tuple[int, int], ss: int) -> Image.Image:
    """Упрощённый Union Jack (UK-флаг для английской локали)."""
    canvas, draw, _ = supersample_canvas(size, ss)
    w, h = size[0] * ss, size[1] * ss
    blue = hex_rgb("#012169")
    red = hex_rgb("#C8102E")
    white = (0xF7, 0xF7, 0xF9)
    draw.rectangle([0, 0, w, h], fill=blue)

    u = math.hypot(w, h)
    diag_white = u * 0.155
    diag_red = u * 0.052

    def diag(p0: Tuple[float, float], p1: Tuple[float, float], width: float, color: RGBA) -> None:
        draw.line([p0, p1], fill=color, width=int(round(width)))

    corners = [(0, 0), (w, 0), (w, h), (0, h)]
    for i in range(4):
        diag(corners[i], corners[(i + 2) % 4], diag_white, white)
    for i in range(4):
        diag(corners[i], corners[(i + 2) % 4], diag_red, red)

    cross_white_w = min(w, h) * 0.30
    cross_red_w = min(w, h) * 0.18
    draw.rectangle([(w - cross_white_w) / 2, 0, (w + cross_white_w) / 2, h], fill=white)
    draw.rectangle([0, (h - cross_white_w) / 2, w, (h + cross_white_w) / 2], fill=white)
    draw.rectangle([(w - cross_red_w) / 2, 0, (w + cross_red_w) / 2, h], fill=red)
    draw.rectangle([0, (h - cross_red_w) / 2, w, (h + cross_red_w) / 2], fill=red)
    return finish_flag(canvas, size, border=(255, 255, 255, 92))


def make_flags() -> None:
    size = (96, 60)
    ss = 8
    specs = {
        "ru_flag": make_flag_ru,
        "en_flag": make_flag_uk,
        "de_flag": make_flag_de,
        "fr_flag": make_flag_fr,
    }
    for name, builder in specs.items():
        builder(size, ss).save(FLAGS_DIR / f"{name}.png", "PNG", optimize=True)


# --------------------------------------------------------------------------- 4) частицы


def make_particle(path: Path, size: Tuple[int, int] = (64, 64)) -> None:
    """Мягкая светящаяся точка: радиальный градиент белый -> прозрачный."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (min(w, h) / 2.0)
    t = np.clip(r, 0.0, 1.0)
    core = np.exp(-(t * 4.2) ** 2)                    # плотное ядро
    halo = (1.0 - t) ** 2.6                           # широкое свечение
    a = np.clip(core * 0.55 + halo * 0.62, 0.0, 1.0)
    tint = (0.55 * core + 0.45 * (1.0 - t))
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    base = np.array((255, 246, 250), dtype=np.float32)
    warm = np.array((255, 214, 226), dtype=np.float32)
    rgb = base[None, None, :] * np.clip(tint, 0, 1)[..., None] + warm[None, None, :] * (1 - np.clip(tint, 0, 1))[..., None]
    arr[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[:, :, 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGBA").save(path, "PNG", optimize=True)


def make_petal_sprite(path: Path, color: RGB, angle: float, size: Tuple[int, int] = (64, 64)) -> None:
    """Лепесток сакуры для частиц: форма с выемкой, мягкие края (рисование в 4x)."""
    petal_sprite(size, color, angle, softness=0.95, alpha=1.0).save(path, "PNG", optimize=True)


def make_particles() -> None:
    make_particle(PARTICLES_DIR / "particle.png")
    variants = [
        ("sakura_petal.png", PETAL_PALE, 0.0),
        ("sakura_petal_1.png", ACCENT_SOFT, 28.0),
        ("sakura_petal_2.png", PETAL_MID, -34.0),
        ("sakura_petal_3.png", ACCENT, 58.0),
    ]
    for name, color, angle in variants:
        make_petal_sprite(PARTICLES_DIR / name, color, angle)


# --------------------------------------------------------------------------- 6) icon.png


ICON_FILLED = (
    (0, 1, 1, 0, 1),
    (1, 1, 0, 0, 1),
    (0, 1, 1, 1, 0),
    (1, 0, 0, 1, 1),
    (1, 0, 1, 1, 0),
)
ICON_CROSSED = ((1, 2), (3, 0))


def make_icon(path: Path, size: Tuple[int, int] = (256, 256)) -> None:
    ss = 4
    canvas, draw, _ = supersample_canvas(size, ss, "RGBA")
    w = h = size[0] * ss
    radius = w * 0.22
    # фон: тёмный скруглённый квадрат с диагональным градиентом
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip((xx + yy) / (w + h) * 1.25, 0, 1)
    a = np.array(DEEP_BG, dtype=np.float32)[None, None, :]
    b = np.array(SURFACE, dtype=np.float32)[None, None, :]
    c = np.array((0x2C, 0x21, 0x4C), dtype=np.float32)[None, None, :]
    bg = np.where(t[..., None] < 0.55,
                  a * (1 - t[..., None] / 0.55) + b * (t[..., None] / 0.55),
                  b * (1 - (t[..., None] - 0.55) / 0.45) + c * ((t[..., None] - 0.55) / 0.45))
    bg_img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB")
    canvas.paste(bg_img, (0, 0), rounded_mask((w, h), int(radius)))
    # тонкая розовая обводка
    draw.rounded_rectangle([ss, ss, w - ss, h - ss], radius=radius - ss,
                           outline=with_alpha(ACCENT, 120), width=3 * ss)

    margin = w * 0.17
    grid = w - 2 * margin
    cell = grid / 5.0
    line_minor = with_alpha(hex_rgb("#5A4F8A"), 205)
    for i in range(5):
        for j in range(5):
            x0 = margin + i * cell + cell * 0.10
            y0 = margin + j * cell + cell * 0.10
            x1 = margin + (i + 1) * cell - cell * 0.10
            y1 = margin + (j + 1) * cell - cell * 0.10
            if ICON_FILLED[j][i]:
                tone = mix_rgb(ACCENT, ACCENT_SOFT, 0.18 + 0.16 * ((i + j) % 3))
                draw.rounded_rectangle([x0, y0, x1, y1], radius=cell * 0.20, fill=with_alpha(tone, 250))
            elif (j, i) in ICON_CROSSED:
                pad = cell * 0.26
                lw = max(2, int(cell * 0.13))
                cx0, cy0 = x0 + pad, y0 + pad
                cx1, cy1 = x1 - pad, y1 - pad
                draw.line([cx0, cy0, cx1, cy1], fill=with_alpha(hex_rgb("#7D76A6"), 230), width=lw)
                draw.line([cx1, cy0, cx0, cy1], fill=with_alpha(hex_rgb("#7D76A6"), 230), width=lw)
            else:
                draw.rounded_rectangle([x0, y0, x1, y1], radius=cell * 0.20, outline=line_minor, width=max(1, int(cell * 0.05)))
    # маленький лепесток в правом нижнем углу как подпись стиля
    sprite = flower_sprite(cell * 0.30, ACCENT_SOFT, ACCENT, (255, 240, 246, 235))
    sprite = sprite.rotate(28, resample=Image.Resampling.BICUBIC)
    sprite = sprite.resize((int(sprite.width * 1.5), int(sprite.height * 1.5)), Image.Resampling.LANCZOS)
    paste_sprite(canvas, scale_alpha(sprite, 0.92), w * 0.855, h * 0.855)
    downscale(canvas, size).save(path, "PNG", optimize=True)


# --------------------------------------------------------------------------- 5) звуки


def write_wav(path: Path, samples: np.ndarray, rate: int = 44100) -> None:
    """16-bit моно WAV; нормализация к целевому пику выполняется вызывающим кодом."""
    data = np.clip(samples, -1.0, 1.0)
    pcm = (data * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(pcm.tobytes())


def envelope(n: int, attack: float, decay: float, hold: float = 0.0) -> np.ndarray:
    """Огибающая: мягкая атака, экспоненциальный спад, optional hold."""
    t = np.arange(n, dtype=np.float64) / max(1, n)
    env = np.ones(n, dtype=np.float64)
    if attack > 0:
        a_n = max(1, int(n * attack))
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, a_n))
        env[:a_n] *= ramp
        env[a_n:] = np.exp(-decay * np.linspace(0.0, 1.0, n - a_n))
    else:
        env *= np.exp(-decay * t)
    if hold > 0:
        env *= smoothstep((1.0 - t) / max(1e-6, hold))
    return env


def fade_edges(samples: np.ndarray, rate: int, ms: float = 4.0) -> np.ndarray:
    """Короткие затухания по краям — защита от щелчков."""
    n = max(1, int(rate * ms / 1000.0))
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, n))
    out = samples.copy()
    out[:n] *= ramp
    out[-n:] *= ramp[::-1]
    return out


def normalize_peak(samples: np.ndarray, peak: float) -> np.ndarray:
    m = float(np.max(np.abs(samples))) if samples.size else 0.0
    if m < 1e-9:
        return samples
    return samples * (peak / m)


def make_sounds() -> None:
    rate = 44100
    peak = 0.5
    specs: List[Tuple[str, np.ndarray]] = []

    # click: два тона 880 -> 1320 Гц, экспоненциальное затухание
    dur = 0.070
    n = int(rate * dur)
    t = np.arange(n) / rate
    half = n // 2
    freq = np.where(np.arange(n) < half, 880.0, 1320.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / rate
    sig = np.sin(phase) * envelope(n, attack=0.02, decay=6.5)
    specs.append(("click", normalize_peak(fade_edges(sig, 2.0), peak)))

    # fill: 520 Гц, мягкая атака
    dur = 0.090
    n = int(rate * dur)
    t = np.arange(n) / rate
    sig = (np.sin(2 * np.pi * 520.0 * t) + 0.22 * np.sin(2 * np.pi * 1040.0 * t)) * envelope(n, 0.16, 4.2)
    specs.append(("fill", normalize_peak(fade_edges(sig, rate), peak * 0.95)))

    # mark: 700 Гц, очень короткий
    dur = 0.060
    n = int(rate * dur)
    t = np.arange(n) / rate
    sig = (np.sin(2 * np.pi * 700.0 * t) + 0.18 * np.sin(2 * np.pi * 1400.0 * t)) * envelope(n, 0.10, 6.0)
    specs.append(("mark", normalize_peak(fade_edges(sig, rate), peak * 0.9)))

    # error: низкие 160 Гц с лёгким биением
    dur = 0.180
    n = int(rate * dur)
    t = np.arange(n) / rate
    sig = (np.sin(2 * np.pi * 160.0 * t) + np.sin(2 * np.pi * 168.0 * t)) * 0.5
    sig += 0.16 * np.sin(2 * np.pi * 80.0 * t)
    sig *= envelope(n, 0.05, 3.4)
    specs.append(("error", normalize_peak(fade_edges(sig, 6.0), peak)))

    # win: арпеджио C5-E5-G5-C6 с затуханием
    notes = (523.25, 659.26, 783.99, 1046.50)
    step = 0.150
    dur = 0.700
    n = int(rate * dur)
    sig = np.zeros(n, dtype=np.float64)
    for i, f in enumerate(notes):
        start = int(rate * i * step)
        seg_n = n - start
        if seg_n <= 0:
            continue
        tt = np.arange(seg_n) / rate
        tone = np.sin(2 * np.pi * f * tt) + 0.28 * np.sin(2 * np.pi * f * 2 * tt) + 0.10 * np.sin(2 * np.pi * f * 3 * tt)
        tone *= envelope(seg_n, 0.06, 5.2)
        sig[start:] += tone * (0.92 ** i)
    specs.append(("win", normalize_peak(fade_edges(sig, 12.0), peak)))

    for name, samples in specs:
        write_wav(SOUNDS_DIR / f"{name}.wav", samples)


# --------------------------------------------------------------------------- сборка


def ensure_dirs() -> None:
    for d in (IMAGES_DIR, FLAGS_DIR, PARTICLES_DIR, SOUNDS_DIR, FONTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def describe(paths: Sequence[Path]) -> None:
    print("Созданные ассеты:")
    for p in paths:
        size = p.stat().st_size
        hint = ""
        try:
            with Image.open(p) as im:
                hint = f"{im.width}x{im.height} {im.mode}"
        except Exception:
            try:
                with wave.open(str(p), "rb") as w:
                    frames = w.getnframes()
                    hint = (f"{w.getframerate()} Hz, {w.getsampwidth() * 8} bit, "
                            f"{w.getnchannels()} ch, {frames / w.getframerate() * 1000:.0f} мс")
            except Exception:
                hint = "-"
        print(f"  {p.relative_to(BASE_DIR)}  {size:>8} Б  {hint}")


def main() -> int:
    random.seed(SEED)
    np.random.seed(SEED)
    ensure_dirs()

    background = IMAGES_DIR / "background.jpg"
    sakura = IMAGES_DIR / "sakura.png"
    icon = IMAGES_DIR / "icon.png"

    make_background(background)
    make_sakura(sakura)
    make_flags()
    make_particles()
    make_icon(icon)
    make_sounds()

    paths = [background, sakura, icon,
             FLAGS_DIR / "ru_flag.png", FLAGS_DIR / "en_flag.png",
             FLAGS_DIR / "de_flag.png", FLAGS_DIR / "fr_flag.png",
             PARTICLES_DIR / "particle.png",
             PARTICLES_DIR / "sakura_petal.png", PARTICLES_DIR / "sakura_petal_1.png",
             PARTICLES_DIR / "sakura_petal_2.png", PARTICLES_DIR / "sakura_petal_3.png",
             SOUNDS_DIR / "click.wav", SOUNDS_DIR / "fill.wav", SOUNDS_DIR / "mark.wav",
             SOUNDS_DIR / "error.wav", SOUNDS_DIR / "win.wav"]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        print("ОТСУТСТВУЮТ: " + ", ".join(missing), file=sys.stderr)
        return 1
    describe(paths)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
