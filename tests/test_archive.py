"""Тесты сборки поставочного архива.

Регрессия, ради которой они написаны: ручная упаковка однажды не положила
в архив ``data/progress.py``, и игра падала на старте с
``ModuleNotFoundError: No module named 'data.progress'``. Тесты проверяют,
что сборщик берёт в архив все файлы проекта и что проверка состава
действительно замечает пропажу.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import build_archive


class CollectorTests(unittest.TestCase):
    def test_includes_every_python_module_without_pycache(self):
        files = build_archive.collect_files(ROOT)
        collected = {str(item) for item in files}

        on_disk = {
            str(path.relative_to(ROOT))
            for path in ROOT.rglob("*.py")
            if "__pycache__" not in path.parts
        }
        self.assertEqual(on_disk - collected, set(), "часть модулей не попала в список архива")

    def test_includes_progress_module(self):
        """Тот самый файл, из-за которого падал импорт."""
        collected = {str(item) for item in build_archive.collect_files(ROOT)}
        self.assertIn("data/progress.py", collected)

    def test_excludes_service_and_player_state(self):
        collected = {str(item) for item in build_archive.collect_files(ROOT)}
        for unwanted in ("data/settings.json", "data/progress.json"):
            self.assertNotIn(unwanted, collected)
        for name in collected:
            self.assertNotIn("__pycache__", name)
            self.assertFalse(name.endswith(".pyc"), name)
            self.assertFalse(name.startswith("data/generated"), name)

    def test_includes_levels_and_assets(self):
        collected = {str(item) for item in build_archive.collect_files(ROOT)}
        levels = {name for name in collected if name.startswith("data/levels/") and name.endswith(".json")}
        levels3d = {name for name in collected if name.startswith("data/levels3d/") and name.endswith(".json")}
        self.assertGreaterEqual(len(levels), 10)
        self.assertGreaterEqual(len(levels3d), 10)
        self.assertIn("data/assets/sounds/click.wav", collected)


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="archive-test-"))
        self.addCleanup(shutil.rmtree, self.temp, True)

    def test_built_archive_matches_project(self):
        target = self.temp / "game.zip"
        code = build_archive.build(target)
        self.assertEqual(code, 0)
        self.assertEqual(build_archive.verify(target), [])

    def test_verify_reports_missing_module(self):
        """Проверка состава обязана заметить ровно ту ошибку, что была в поставке."""
        target = self.temp / "broken.zip"
        root_name = build_archive.ROOT_NAME
        victim = f"{root_name}/data/progress.py"

        files = build_archive.collect_files(ROOT)
        with zipfile.ZipFile(target, "w") as handle:
            for relative in files:
                arcname = f"{root_name}/{relative}"
                if arcname == victim:
                    continue
                handle.write(ROOT / relative, arcname=arcname)

        problems = build_archive.verify(target)
        self.assertTrue(any("data/progress.py" in line for line in problems), problems)

    def test_verify_reports_extra_file(self):
        target = self.temp / "extra.zip"
        with zipfile.ZipFile(target, "w") as handle:
            handle.writestr(f"{build_archive.ROOT_NAME}/ui/stranger.py", "# лишний\n")
        problems = build_archive.verify(target)
        self.assertTrue(any("лишний файл" in line for line in problems), problems)

    def test_check_fails_on_archive_without_progress(self):
        target = self.temp / "old.zip"
        with zipfile.ZipFile(target, "w") as handle:
            handle.writestr(f"{build_archive.ROOT_NAME}/Japanese_crossword_main.py", "")
        self.assertEqual(build_archive.main(["--check", "--out", str(target)]), 2)


if __name__ == "__main__":
    unittest.main()
