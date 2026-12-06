"""Тесты геометрии 3D: проекция, сортировка граней, выбор клетки, углы."""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid3d import Board3D, Puzzle3D
from ui.render3d import (
    FACE_PITCH,
    FACE_YAW,
    ISO_PITCH,
    ISO_YAW,
    Camera,
    build_scene,
    cell_clues,
    clamp_pitch,
    face_fill,
    face_is_visible,
    fit_camera,
    point_in_polygon,
    project,
    rotate_vector,
    shade_color,
    shortest_turn,
    snap_angles,
    text_colors,
)


def pyramid_4() -> Puzzle3D:
    c = 2

    def predicate(x, y, z):
        half = (y * c) // 3
        return abs(x - c) <= half and abs(z - c) <= half

    layers = tuple(
        tuple(tuple(bool(predicate(x, y, z)) for x in range(4)) for y in range(4))
        for z in range(4)
    )
    return Puzzle3D(id="pyr", size=4, solution=layers)


class ProjectionTests(unittest.TestCase):
    def test_center_stays_at_center(self):
        camera = Camera(yaw=ISO_YAW, pitch=ISO_PITCH, scale=40, cx=500, cy=300)
        x, y, _ = project((2, 2, 2), 4, camera)
        self.assertAlmostEqual(x, 500, places=6)
        self.assertAlmostEqual(y, 300, places=6)

    def test_rotation_is_rigid(self):
        camera = Camera(yaw=0.7, pitch=0.4)
        before = rotate_vector((1, 2, 3), camera)
        length_before = math.sqrt(sum(value ** 2 for value in before))
        self.assertAlmostEqual(length_before, math.sqrt(14), places=6)

    def test_visibility(self):
        front = Camera(yaw=0.0, pitch=0.0)
        self.assertTrue(face_is_visible((0, 0, -1), front))
        self.assertFalse(face_is_visible((0, 0, 1), front))
        # Верхняя грань при нулевом наклоне видна с ребра, а не плоскостью.
        self.assertFalse(face_is_visible((0, -1, 0), front))
        tilted = Camera(yaw=0.0, pitch=0.6)
        self.assertTrue(face_is_visible((0, -1, 0), tilted))

    def test_snap_angles_face_camera(self):
        for normal, angles in (
            ((1, 0, 0), snap_angles((1, 0, 0))),
            ((-1, 0, 0), snap_angles((-1, 0, 0))),
            ((0, 0, -1), snap_angles((0, 0, -1))),
        ):
            yaw, pitch = angles
            camera = Camera(yaw=yaw, pitch=pitch, scale=1.0)
            rotated = rotate_vector(normal, camera)
            # Вид слегка наклонён, чтобы не пропали подсказки соседних осей.
            self.assertLess(rotated[2], -0.85, f"грань {normal} не смотрит на камеру")

    def test_shortest_turn(self):
        self.assertAlmostEqual(shortest_turn(3.0, -3.0), 2 * math.pi - 6.0, places=6)
        self.assertAlmostEqual(shortest_turn(0.0, math.pi / 2), math.pi / 2)

    def test_clamp_pitch(self):
        self.assertLessEqual(clamp_pitch(3.0), 1.45)
        self.assertGreaterEqual(clamp_pitch(-3.0), -1.45)

    def test_point_in_polygon(self):
        square = ((0, 0), (10, 0), (10, 10), (0, 10))
        self.assertTrue(point_in_polygon(5, 5, square))
        self.assertFalse(point_in_polygon(15, 5, square))

    def test_camera_fits_cube(self):
        camera = fit_camera(5, 800, 600, ISO_YAW, ISO_PITCH, margin=0.8)
        corners = [(x * 5, y * 5, z * 5) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
        points = [project(corner, 5, camera) for corner in corners]
        self.assertGreaterEqual(min(p[0] for p in points), 0)
        self.assertLessEqual(max(p[0] for p in points), 800)
        self.assertGreaterEqual(min(p[1] for p in points), 0)
        self.assertLessEqual(max(p[1] for p in points), 600)


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.puzzle = pyramid_4()
        self.board = Board3D(self.puzzle)
        self.camera = fit_camera(4, 700, 560, ISO_YAW, ISO_PITCH)

    def test_only_visible_exposed_faces(self):
        scene = build_scene(self.puzzle, self.board, self.camera)
        self.assertTrue(scene.faces)
        size = 4
        for face in scene.faces:
            self.assertTrue(face_is_visible(face.normal, self.camera))
            mx = face.cell[0] + face.normal[0]
            my = face.cell[1] + face.normal[1]
            mz = face.cell[2] + face.normal[2]
            outside = not (0 <= mx < size and 0 <= my < size and 0 <= mz < size)
            self.assertTrue(outside or self.board.get(mx, my, mz) == 0)

    def test_faces_sorted_far_to_near(self):
        scene = build_scene(self.puzzle, self.board, self.camera)
        depths = [face.depth for face in scene.faces]
        self.assertEqual(depths, sorted(depths, reverse=True))

    def test_clues_are_printed(self):
        scene = build_scene(self.puzzle, self.board, self.camera, base_font=14)
        clued = [face for face in scene.faces if face.clue]
        self.assertTrue(clued)
        self.assertGreater(clued[0].clue_size, 0)

    def test_hit_test_finds_front_face(self):
        scene = build_scene(self.puzzle, self.board, self.camera)
        face = scene.find_face(self.camera.cx, self.camera.cy)
        self.assertIsNotNone(face)
        # Центр экрана — ближняя к зрителю клетка куба.
        self.assertEqual(face.normal, (0, 0, -1))

    def test_hit_test_outside(self):
        scene = build_scene(self.puzzle, self.board, self.camera)
        self.assertIsNone(scene.find_face(-50, -50))

    def test_preview_has_no_clues(self):
        scene = build_scene(self.puzzle, None, self.camera, base_font=14)
        self.assertTrue(scene.faces)
        self.assertEqual(sum(1 for face in scene.faces if face.clue), 0)

    def test_chips_change_scene(self):
        before = len(build_scene(self.puzzle, self.board, self.camera).faces)
        # Сколоть передний слой пирамиды.
        for x in range(4):
            for y in range(4):
                if self.board.is_exposed(x, y, 0):
                    self.board.chip(x, y, 0)
        after = len(build_scene(self.puzzle, self.board, self.camera).faces)
        self.assertNotEqual(before, after)

    def test_wrong_cells_add_outline(self):
        cell = (2, 2, 0)
        scene = build_scene(self.puzzle, self.board, self.camera, wrong_cells=[cell])
        outlines = [face for face in scene.faces if face.kind == "wrong"]
        # Рисуются все видимые грани клетки, а не только самая передняя.
        self.assertGreaterEqual(len(outlines), 1)
        self.assertTrue(all(face.cell == cell for face in outlines))

    def test_cell_clues(self):
        clues = cell_clues(self.puzzle, (2, 2, 2))
        self.assertEqual([name for name, _ in clues], ["x", "y", "z"])
        for _, clue in clues:
            self.assertIsInstance(clue, tuple)


class ColorTests(unittest.TestCase):
    def test_shade_color_roundtrip(self):
        self.assertEqual(shade_color("#ffffff", 1.0), "#ffffff")
        self.assertEqual(shade_color("#000000", 0.5), "#000000")
        darker = shade_color("#808080", 0.5)
        self.assertLess(int(darker[1:3], 16), 0x80)

    def test_text_contrast(self):
        theme = {"cell_filled": "#e05a86"}
        fill = face_fill(theme, (0, 0, -1))
        fg, shadow = text_colors(theme, fill)
        self.assertTrue(fg.startswith("#"))
        self.assertIsInstance(shadow, str)


if __name__ == "__main__":
    unittest.main()
