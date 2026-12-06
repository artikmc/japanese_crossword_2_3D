"""Модули, которые запускают напрямую: python ui/<файл>.py.

Ошибка, которую ловит тест: при прямом запуске файла Python кладёт в
``sys.path`` каталог самого файла (``ui/``), а не корень проекта. Импорты
``ai``, ``core``, ``config``, ``data``, ``flags`` тогда не находятся, и
модуль падает с ``ModuleNotFoundError: No module named 'ai'``. Через
``Japanese_crossword_main.py`` этого не видно: точка входа сама добавляет
корень в путь.

Запускаемые отдельно модули приводят путь в порядок заголовком::

    if __package__ in (None, ""):
        _ROOT = Path(__file__).resolve().parent.parent
        if str(_ROOT) not in sys.path:
            sys.path.insert(0, str(_ROOT))

Тест не запускает GUI. Он повторяет окружение прямого запуска: текущий
каталог — каталог самого модуля, корня проекта в ``sys.path`` нет.
"""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Модули, которые пользователь запускает отдельно (из IDE или командой).
# Остальные модули ui/ — части пакета: их импортирует приложение, а прямой
# запуск для них не предусмотрен.
LAUNCHABLE = (
    "ui/app.py",
    "ui/game_window.py",
    "ui/game_window_3d.py",
)

# Подставной tkinter: настоящего Tk в песочнице нет, и падение на нём
# маскировало бы проверяемую ошибку импорта. Классы нужны, чтобы
# `class X(tk.Frame)` на уровне модуля выполнился.
FAKE_TK = """
import sys, types

m = types.ModuleType('tkinter')
m.TclError = type('TclError', (Exception,), {})
for _name in ('Frame', 'Tk', 'Toplevel', 'Canvas', 'Label', 'Button',
              'Entry', 'Scale', 'Scrollbar', 'Text', 'Menu', 'PhotoImage',
              'StringVar', 'IntVar', 'BooleanVar', 'Event', 'Misc', 'Widget'):
    setattr(m, _name, type(_name, (), {}))
sys.modules['tkinter'] = m

font_mod = types.ModuleType('tkinter.font')
font_mod.Font = type('Font', (), {})
sys.modules['tkinter.font'] = font_mod
"""

PROBE = """
import importlib.util, sys

spec = importlib.util.spec_from_file_location('probe', {path!r})
mod = importlib.util.module_from_spec(spec)
sys.modules['probe'] = mod
spec.loader.exec_module(mod)
print('OK')
"""


class DirectRunTests(unittest.TestCase):
    def _import_like_direct_run(self, module_path: str) -> subprocess.CompletedProcess:
        """Импортировать модуль в условиях прямого запуска.

        ``python ui/game_window.py`` даёт ``sys.path[0] == ui/`` и не даёт
        корня проекта. Тот же эффект: ``python -c`` с ``cwd`` = каталог
        модуля (для ``-c`` в путь попадает текущий каталог).
        """
        path = ROOT / module_path
        script = FAKE_TK + PROBE.format(path=str(path))
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=str(path.parent),
            capture_output=True,
            text=True,
            env=env,
        )

    def test_launchable_modules_import_without_project_root(self):
        """Запускаемые модули ui/ не падают без корня проекта в sys.path."""
        failures = []
        for module in LAUNCHABLE:
            result = self._import_like_direct_run(module)
            if "OK" not in result.stdout:
                tail = (result.stderr or "").strip().splitlines()[-1:]
                failures.append(f"{module}: {tail[0] if tail else 'нет вывода'}")
        self.assertEqual(failures, [], "модули не запускаются напрямую:\n" + "\n".join(failures))

    def test_game_window_reports_no_missing_ai(self):
        """Исходная ошибка: ModuleNotFoundError: No module named 'ai'."""
        result = self._import_like_direct_run("ui/game_window.py")
        self.assertNotIn("No module named 'ai'", result.stderr)
        self.assertIn("OK", result.stdout, result.stderr[-600:])

    def test_game_window_3d_reports_no_missing_ai(self):
        result = self._import_like_direct_run("ui/game_window_3d.py")
        self.assertNotIn("No module named 'ai'", result.stderr)
        self.assertIn("OK", result.stdout, result.stderr[-600:])

    def test_app_reports_no_missing_data(self):
        result = self._import_like_direct_run("ui/app.py")
        self.assertNotIn("No module named 'core'", result.stderr)
        self.assertNotIn("No module named 'data'", result.stderr)
        self.assertIn("OK", result.stdout, result.stderr[-600:])

    def test_bootstrap_present_in_launchable_modules(self):
        """Заголовок с добавлением корня есть в каждом запускаемом модуле."""
        for module in LAUNCHABLE:
            source = (ROOT / module).read_text(encoding="utf-8")
            self.assertIn(
                'if __package__ in (None, ""):', source,
                f"{module}: нет заголовка для прямого запуска",
            )
            self.assertIn("sys.path.insert(0, str(_ROOT))", source, module)

    def test_launchable_modules_start_the_game(self):
        """При прямом запуске модуль запускает игру, а не молчит."""
        for module in LAUNCHABLE:
            source = (ROOT / module).read_text(encoding="utf-8")
            self.assertIn(
                'if __name__ == "__main__":', source,
                f"{module}: запуск ничего не делает",
            )
            tail = source.split('if __name__ == "__main__":')[1]
            self.assertIn("run()", tail, f"{module}: нет вызова run()")


if __name__ == "__main__":
    unittest.main()
