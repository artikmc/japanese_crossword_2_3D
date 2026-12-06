"""Изометрия куба: проекция, видимые грани, подсказки и выбор клетки.

Модуль не зависит от tkinter и Pillow: им пользуются игровой экран,
инструмент предпросмотра и тесты геометрии. Он только считает, что и где
рисовать; сами полигоны и текст выводят вызывающие.

Соглашения:
* мир — куб ``n×n×n``, клетка ``(x, y, z)`` занимает объём
  ``[x, x+1] × [y, y+1] × [z, z+1]``; x — вправо, y — вниз, z — вглубь;
* камера смотрит вдоль +z, поэтому меньшая глубина — ближе к зрителю;
* подсказка линии печатается на грани блока, который является концом
  линии со стороны зрителя (как числа на блоках в Picross 3D).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.grid3d import AXES, Cell3D, Puzzle3D, line_cells

Point = Tuple[float, float]
Vec3 = Tuple[int, int, int]

# Нормали граней и коэффициент освещения: свет падает сверху-слева-спереди.
NORMALS: Tuple[Vec3, ...] = (
    (0, 0, -1),
    (0, 0, 1),
    (-1, 0, 0),
    (1, 0, 0),
    (0, -1, 0),
    (0, 1, 0),
)
SHADE: Dict[Vec3, float] = {
    (0, 0, -1): 1.00,
    (0, 0, 1): 0.70,
    (-1, 0, 0): 0.78,
    (1, 0, 0): 0.92,
    (0, -1, 0): 1.16,
    (0, 1, 0): 0.55,
}
AXIS_OF_NORMAL: Dict[Vec3, str] = {
    (0, 0, -1): "z",
    (0, 0, 1): "z",
    (-1, 0, 0): "x",
    (1, 0, 0): "x",
    (0, -1, 0): "y",
    (0, 1, 0): "y",
}
LOW_NORMAL: Dict[str, Vec3] = {"x": (-1, 0, 0), "y": (0, -1, 0), "z": (0, 0, -1)}
HIGH_NORMAL: Dict[str, Vec3] = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
AXIS_INDEX: Dict[str, int] = {"x": 0, "y": 1, "z": 2}

# Углы обзора по умолчанию: видно переднюю, правую и верхнюю грани.
ISO_YAW = 0.62
ISO_PITCH = 0.52
FACE_YAW = 0.0
FACE_PITCH = 0.0
MAX_PITCH = 1.45


@dataclass(frozen=True)
class Camera:
    """Ортографическая камера: поворот, масштаб и центр на холсте."""

    yaw: float = ISO_YAW
    pitch: float = ISO_PITCH
    scale: float = 40.0
    cx: float = 0.0
    cy: float = 0.0


@dataclass
class SceneFace:
    """Грань блока, подготовленная к отрисовке."""

    cell: Tuple[int, int, int]
    normal: Vec3
    axis: str
    quad: Tuple[Point, Point, Point, Point]
    center: Point
    depth: float
    area: float
    bbox: Tuple[float, float, float, float]
    clue: str = ""
    clue_done: bool = False
    clue_zero: bool = False
    clue_size: int = 0
    clue_center: Point = (0.0, 0.0)
    kind: str = "solid"

    def drawable_clue(self) -> bool:
        return bool(self.clue) and self.clue_size > 0 and self.kind == "solid"


@dataclass
class Scene:
    """Результат сборки: грани от дальних к ближним."""

    faces: List[SceneFace] = field(default_factory=list)
    size: Tuple[float, float] = (0.0, 0.0)

    @property
    def hints(self) -> List[SceneFace]:
        """Подсвеченные грани — часть общего списка, чтобы перекрытие было верным."""
        return [face for face in self.faces if face.kind == "hint"]

    def find_face(self, x: float, y: float) -> Optional[SceneFace]:
        """Ближайшая грань под точкой (грани идут от дальних к ближним)."""
        for face in reversed(self.faces):
            if point_in_polygon(x, y, face.quad):
                return face
        return None


# ------------------------------------------------------------------ геометрия


def rotate_vector(vector: Tuple[float, float, float], camera: Camera) -> Tuple[float, float, float]:
    """Повернуть вектор: сначала вокруг вертикали (yaw), затем вокруг x (pitch)."""
    vx, vy, vz = vector
    cos_y, sin_y = math.cos(camera.yaw), math.sin(camera.yaw)
    x1 = vx * cos_y + vz * sin_y
    z1 = -vx * sin_y + vz * cos_y
    cos_p, sin_p = math.cos(camera.pitch), math.sin(camera.pitch)
    y1 = vy * cos_p - z1 * sin_p
    z2 = vy * sin_p + z1 * cos_p
    return x1, y1, z2


def project(point: Tuple[float, float, float], size: int, camera: Camera) -> Tuple[float, float, float]:
    """Проекция точки мира на экран: (x, y, глубина)."""
    half = size / 2.0
    rel = (point[0] - half, point[1] - half, point[2] - half)
    x1, y1, depth = rotate_vector(rel, camera)
    return (
        camera.cx + x1 * camera.scale,
        camera.cy - y1 * camera.scale,
        depth,
    )


def face_quad(cell: Tuple[int, int, int], normal: Vec3) -> Tuple[Tuple[float, float, float], ...]:
    """Четыре угла грани клетки в мировых координатах."""
    x, y, z = cell
    if normal == (0, 0, -1):
        return ((x, y, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z))
    if normal == (0, 0, 1):
        return ((x, y, z + 1), (x, y + 1, z + 1), (x + 1, y + 1, z + 1), (x + 1, y, z + 1))
    if normal == (-1, 0, 0):
        return ((x, y, z), (x, y + 1, z), (x, y + 1, z + 1), (x, y, z + 1))
    if normal == (1, 0, 0):
        return ((x + 1, y, z), (x + 1, y, z + 1), (x + 1, y + 1, z + 1), (x + 1, y + 1, z))
    if normal == (0, -1, 0):
        return ((x, y, z), (x, y, z + 1), (x + 1, y, z + 1), (x + 1, y, z))
    if normal == (0, 1, 0):
        return ((x, y + 1, z), (x + 1, y + 1, z), (x + 1, y + 1, z + 1), (x, y + 1, z + 1))
    raise ValueError(f"Неизвестная нормаль: {normal!r}")


def face_is_visible(normal: Vec3, camera: Camera) -> bool:
    """Смотрит ли грань на камеру."""
    return rotate_vector(normal, camera)[2] < -1e-6


def facing_normal(camera: Camera) -> Vec3:
    """Нормаль, которая сильнее всех смотрит на камеру."""
    return min(NORMALS, key=lambda normal: rotate_vector(normal, camera)[2])


def polygon_area(quad: Sequence[Point]) -> float:
    """Площадь многоугольника на экране (абсолютная)."""
    total = 0.0
    for index, (x1, y1) in enumerate(quad):
        x2, y2 = quad[(index + 1) % len(quad)]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def point_in_polygon(x: float, y: float, quad: Sequence[Point]) -> bool:
    """Точка внутри выпуклого многоугольника (трассировка луча)."""
    inside = False
    count = len(quad)
    for index in range(count):
        x1, y1 = quad[index]
        x2, y2 = quad[(index + 1) % count]
        if (y1 > y) != (y2 > y):
            cross_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < cross_x:
                inside = not inside
    return inside


def fit_camera(
    size: int,
    width: float,
    height: float,
    yaw: float,
    pitch: float,
    margin: float = 0.9,
) -> Camera:
    """Камера, при которой куб целиком помещается в холст."""
    camera = Camera(yaw=yaw, pitch=pitch, scale=1.0, cx=0.0, cy=0.0)
    xs: List[float] = []
    ys: List[float] = []
    for corner in (
        (0, 0, 0), (size, 0, 0), (0, size, 0), (size, size, 0),
        (0, 0, size), (size, 0, size), (0, size, size), (size, size, size),
    ):
        px, py, _ = project(corner, size, camera)
        xs.append(px)
        ys.append(py)
    span_x = max(1.0, max(xs) - min(xs))
    span_y = max(1.0, max(ys) - min(ys))
    scale = min(width * margin / span_x, height * margin / span_y)
    return Camera(yaw=yaw, pitch=pitch, scale=scale, cx=width / 2.0, cy=height / 2.0)


# Небольшой наклон «фокусного» вида: выбранная грань остаётся главной, но
# соседние грани видны настолько, чтобы читались подсказки всех трёх осей.
FOCUS_TILT = 0.30


def snap_angles(normal: Vec3) -> Tuple[float, float]:
    """Углы камеры, при которых грань с данной нормалью смотрит на зрителя.

    Вид не строго фронтальный: грань повёрнута на ``FOCUS_TILT``, иначе
    подсказки двух других осей встали бы ребром и пропали с экрана.
    """
    if normal == (0, 0, -1):
        return -FOCUS_TILT, FOCUS_TILT
    if normal == (0, 0, 1):
        return math.pi - FOCUS_TILT, FOCUS_TILT
    if normal == (-1, 0, 0):
        return -math.pi / 2 + FOCUS_TILT, FOCUS_TILT
    if normal == (1, 0, 0):
        return math.pi / 2 - FOCUS_TILT, FOCUS_TILT
    if normal == (0, -1, 0):
        return -FOCUS_TILT, MAX_PITCH
    if normal == (0, 1, 0):
        return -FOCUS_TILT, -MAX_PITCH
    raise ValueError(f"Неизвестная нормаль: {normal!r}")


def shortest_turn(current: float, target: float) -> float:
    """Кратчайшая разница углов в диапазоне (-pi, pi]."""
    return (target - current + math.pi) % (2 * math.pi) - math.pi


def clamp_pitch(pitch: float) -> float:
    return max(-MAX_PITCH, min(MAX_PITCH, pitch))


# --------------------------------------------------------------------- цвета


def _hex_to_rgb(value: str) -> Tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _rgb_to_hex(rgb: Sequence[float]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def shade_color(base: str, factor: float) -> str:
    """Осветлить (factor > 1) или затемнить (factor < 1) цвет."""
    r, g, b = _hex_to_rgb(base)
    if factor >= 1.0:
        amount = min(1.0, (factor - 1.0) * 2.2)
        rgb = [v + (255 - v) * amount for v in (r, g, b)]
    else:
        rgb = [v * factor for v in (r, g, b)]
    return _rgb_to_hex(rgb)


def face_fill(theme: Dict[str, str], normal: Vec3, kind: str = "solid") -> str:
    """Цвет грани с учётом освещения."""
    if kind == "hint":
        return shade_color(theme["warning"], SHADE.get(normal, 1.0))
    if kind == "wrong":
        return shade_color(theme["danger"], SHADE.get(normal, 1.0))
    return shade_color(theme["cell_filled"], SHADE.get(normal, 1.0))


def text_colors(theme: Dict[str, str], fill: str) -> Tuple[str, str]:
    """(цвет текста, цвет тени). Тень может быть пустой строкой."""
    r, g, b = _hex_to_rgb(fill)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    if luminance > 170:
        return "#221827", ""
    return "#fffafc", "#4a1b2c"


# ------------------------------------------------------------------- сцена


def _is_solid(board: Optional[Any], cell: Tuple[int, int, int]) -> bool:
    if board is None:
        return True
    return board.get(cell[0], cell[1], cell[2]) == Cell3D.SOLID


def _is_exposed(board: Optional[Any], cell: Tuple[int, int, int], normal: Vec3, size: int) -> bool:
    if board is None:
        return True
    mx = cell[0] + normal[0]
    my = cell[1] + normal[1]
    mz = cell[2] + normal[2]
    if not (0 <= mx < size and 0 <= my < size and 0 <= mz < size):
        return True
    return board.get(mx, my, mz) == Cell3D.CHIPPED


def _clue_marks(
    puzzle: Puzzle3D,
    board: Optional[Any],
) -> Dict[Tuple[Tuple[int, int, int], Vec3], Tuple[str, bool]]:
    """Подсказки на гранях концов линий: {(клетка, нормаль): (текст, готово)}."""
    size = puzzle.size
    marks: Dict[Tuple[Tuple[int, int, int], Vec3], Tuple[str, bool]] = {}
    for axis in AXES:
        for i in range(size):
            for j in range(size):
                cells = line_cells(axis, i, j, size)
                solid = [cell for cell in cells if _is_solid(board, cell)]
                if not solid:
                    continue
                index = AXIS_INDEX[axis]
                low = min(solid, key=lambda cell: cell[index])
                high = max(solid, key=lambda cell: cell[index])
                clue = puzzle.line_clue(axis, i, j)
                text = " ".join(str(value) for value in clue) if clue else "0"
                # Галочка — признак прогресса: линия собрана, но хотя бы одну
                # клетку в ней уже скололи. Иначе весь куб на старте был бы
                # в галочках (полные линии совпадают с подсказкой и так).
                chipped = any(
                    board is not None and board.get(*cell) == Cell3D.CHIPPED
                    for cell in cells
                )
                done = bool(board is not None and chipped and board.line_done(axis, i, j))
                marks[(low, LOW_NORMAL[axis])] = (text, done)
                marks[(high, HIGH_NORMAL[axis])] = (text, done)
    return marks


def _make_face(
    cell: Tuple[int, int, int],
    normal: Vec3,
    size: int,
    camera: Camera,
) -> Optional[SceneFace]:
    points = face_quad(cell, normal)
    projected = [project(point, size, camera) for point in points]
    quad = tuple((px, py) for px, py, _ in projected)
    area = polygon_area(quad)
    if area < 1.0:
        return None
    xs = [p[0] for p in quad]
    ys = [p[1] for p in quad]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    center = (sum(xs) / 4.0, sum(ys) / 4.0)
    depth = sum(p[2] for p in projected) / 4.0
    return SceneFace(
        cell=cell,
        normal=normal,
        axis=AXIS_OF_NORMAL[normal],
        quad=quad,  # type: ignore[arg-type]
        center=center,
        depth=depth,
        area=area,
        bbox=bbox,
    )


def _apply_clue(face: SceneFace, text: str, done: bool, base_font: int) -> None:
    face.clue = text
    face.clue_done = done
    face.clue_zero = text == "0"
    label = ("✓ " + text) if done else text
    x0, y0, x1, y1 = face.bbox
    width = max(1.0, x1 - x0)
    height = max(1.0, y1 - y0)
    needed = max(1, len(label))
    size = min(base_font, int(height * 0.82), int(width / (needed * 0.62 + 0.6)))
    if size < 7 or width < 14 or height < 10:
        face.clue_size = 0
        return
    face.clue = label
    face.clue_size = size
    face.clue_center = face.center


def build_scene(
    puzzle: Puzzle3D,
    board: Optional[Any],
    camera: Camera,
    base_font: int = 11,
    wrong_cells: Sequence[Tuple[int, int, int]] = (),
    hint_cells: Sequence[Tuple[int, int, int]] = (),
) -> Scene:
    """Собрать видимые грани куба, подсказки и метки ошибок.

    ``board=None`` рисует цельный куб (предпросмотр уровня). ``wrong_cells``
    добавляет к сцене рамки сколотых по ошибке блоков: по ним можно
    кликнуть и вернуть блок. ``hint_cells`` — клетки для подсветки.
    """
    size = puzzle.size
    # Предпросмотр цельного куба (board=None) рисуется без чисел: на
    # миниатюре они всё равно нечитаемы.
    marks = _clue_marks(puzzle, board) if board is not None else {}
    faces: List[SceneFace] = []
    for z in range(size):
        for y in range(size):
            for x in range(size):
                cell = (x, y, z)
                if not _is_solid(board, cell):
                    continue
                for normal in NORMALS:
                    if not face_is_visible(normal, camera):
                        continue
                    if not _is_exposed(board, cell, normal, size):
                        continue
                    face = _make_face(cell, normal, size, camera)
                    if face is None:
                        continue
                    mark = marks.get((cell, normal))
                    if mark is not None:
                        _apply_clue(face, mark[0], mark[1], base_font)
                    faces.append(face)

    # Рамки ошибочно сколотых блоков и подсветка подсказки идут в общем
    # списке граней: так ближние блоки честно перекрывают дальние метки.
    # Рисуются все видимые грани клетки, а не только «самая передняя»:
    # блок может быть открыт сверху, а не спереди.
    for cells, kind in ((wrong_cells, "wrong"), (hint_cells, "hint")):
        for cell in cells:
            if not (0 <= cell[0] < size and 0 <= cell[1] < size and 0 <= cell[2] < size):
                continue
            for normal in NORMALS:
                if not face_is_visible(normal, camera):
                    continue
                if kind == "hint" and not _is_exposed(board, cell, normal, size):
                    continue
                face = _make_face(cell, normal, size, camera)
                if face is None:
                    continue
                face.kind = kind
                faces.append(face)

    # Дальние грани рисуются первыми, ближние — последними.
    faces.sort(key=lambda item: item.depth, reverse=True)

    if faces:
        min_x = min(face.bbox[0] for face in faces)
        min_y = min(face.bbox[1] for face in faces)
        max_x = max(face.bbox[2] for face in faces)
        max_y = max(face.bbox[3] for face in faces)
        extent = (max_x - min_x, max_y - min_y)
    else:
        extent = (0.0, 0.0)
    return Scene(faces=faces, size=extent)


def cell_clues(puzzle: Puzzle3D, cell: Optional[Tuple[int, int, int]]) -> List[Tuple[str, Tuple[int, ...]]]:
    """Подсказки трёх линий, проходящих через клетку."""
    if cell is None:
        return []
    x, y, z = cell
    return [
        ("x", tuple(puzzle.line_clue("x", y, z))),
        ("y", tuple(puzzle.line_clue("y", x, z))),
        ("z", tuple(puzzle.line_clue("z", x, y))),
    ]


def clue_text(clue: Sequence[int]) -> str:
    return " ".join(str(value) for value in clue) if clue else "0"
