"""Минимальная заглушка tkinter для проверки логики построения интерфейса.

Настоящий tkinter в среде разработки может отсутствовать. Заглушка
повторяет только те методы, которые вызывают экраны игры, и позволяет
поймать ошибки вроде опечаток в атрибутах, неверных ключей локализации и
конструкторов, вызывающих несуществующие методы.

Заглушка НЕ проверяет отрисовку: реальный вид нужно смотреть на машине с Tk.
"""
from __future__ import annotations

import sys
import types


class _Photo:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class _Call:
    def __init__(self):
        self.args = ()
        self.kwargs = {}

    def __call__(self, *args, **kwargs):
        return self

    def __getattr__(self, name):
        return _Call()


class _Widget:
    """Универсальный виджет: принимает любые опции и методы."""

    def __init__(self, master=None, **kwargs):
        self.master = master
        self.kwargs = dict(kwargs)
        self.children = []
        self.bindings = {}
        self._placed = False
        if master is not None and hasattr(master, "children"):
            try:
                master.children.append(self)
            except Exception:
                pass

    # ------------------------------------------------------------- геометрия
    def pack(self, *args, **kwargs):
        return None

    def grid(self, *args, **kwargs):
        return None

    def place(self, *args, **kwargs):
        return None

    def place_forget(self):
        return None

    def pack_forget(self):
        return None

    def grid_forget(self):
        return None

    def grid_propagate(self, *args, **kwargs):
        return None

    def pack_propagate(self, *args, **kwargs):
        return None

    def place_propagate(self, *args, **kwargs):
        return None

    def winfo_ismapped(self):
        return 1

    def winfo_class(self):
        return "Frame"

    def lift(self, *args, **kwargs):
        return None

    def destroy(self):
        return None

    def winfo_exists(self):
        return 1

    def winfo_children(self):
        return list(self.children)

    def winfo_width(self):
        return 900

    def winfo_height(self):
        return 600

    def winfo_reqwidth(self):
        return 400

    def winfo_reqheight(self):
        return 300

    def winfo_rootx(self):
        return 0

    def winfo_rooty(self):
        return 0

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def winfo_toplevel(self):
        return self

    def winfo_id(self):
        return 1

    def update_idletasks(self):
        return None

    def update(self):
        return None

    # --------------------------------------------------------------- события
    def bind(self, *args, **kwargs):
        """Запомнить привязку: (последовательность, обработчик).

        Заглушка не умеет ждать событий от оконной системы, но хранит
        обработчики, чтобы тест мог их вызвать вручную.
        """
        if len(args) >= 2 and callable(args[1]):
            self.bindings[args[0]] = args[1]
            return "bind-id"
        return None

    def unbind(self, sequence=None, *args, **kwargs):
        self.bindings.pop(sequence, None)
        return None

    def bind_all(self, *args, **kwargs):
        return None

    def unbind_all(self, *args, **kwargs):
        return None

    def fire(self, sequence, event=None):
        """Вызвать сохранённый обработчик — эмуляция нажатия клавиши."""
        handler = self.bindings.get(sequence)
        if handler is not None:
            handler(event or _Event())
            return True
        return False

    def after(self, delay, callback=None, *args):
        return "after-id"

    def after_idle(self, callback=None, *args):
        """Заглушка: отложенный вызов не выполняется.

        Настоящий Tk выполнит callback, когда очередь событий опустеет.
        Тесту это не нужно: отложенная перерисовка проверяется отдельно,
        вызовом _draw_board() напрямую.
        """
        return "after-idle"

    def after_cancel(self, job):
        return None

    def focus_set(self, *args, **kwargs):
        return None

    def grab_set(self, *args, **kwargs):
        return None

    def grab_release(self, *args, **kwargs):
        return None

    def iconphoto(self, *args, **kwargs):
        return None

    def protocol(self, *args, **kwargs):
        return None

    def title(self, *args, **kwargs):
        return None

    def geometry(self, *args, **kwargs):
        return None

    def minsize(self, *args, **kwargs):
        return None

    def resizable(self, *args, **kwargs):
        return None

    def overrideredirect(self, *args, **kwargs):
        return None

    def attributes(self, *args, **kwargs):
        return "-fullscreen 0"

    def transient(self, *args, **kwargs):
        return None

    def mainloop(self, *args, **kwargs):
        return None

    def configure(self, *args, **kwargs):
        self.kwargs.update(kwargs)
        return None

    config = configure

    def cget(self, key):
        return self.kwargs.get(key, "")

    def columnconfigure(self, *args, **kwargs):
        return None

    def rowconfigure(self, *args, **kwargs):
        return None

    def grid_columnconfigure(self, *args, **kwargs):
        return None

    def grid_rowconfigure(self, *args, **kwargs):
        return None

    # к Canvas
    def delete(self, *args, **kwargs):
        return None

    def create_rectangle(self, *args, **kwargs):
        return 1

    def create_oval(self, *args, **kwargs):
        return 1

    def create_polygon(self, *args, **kwargs):
        return 1

    def create_line(self, *args, **kwargs):
        return 1

    def create_text(self, *args, **kwargs):
        return 1

    def create_image(self, *args, **kwargs):
        return 1

    def create_window(self, *args, **kwargs):
        return 1

    def coords(self, *args, **kwargs):
        return None

    def itemconfigure(self, *args, **kwargs):
        return None

    def itemconfig(self, *args, **kwargs):
        return None

    def tag_raise(self, *args, **kwargs):
        return None

    def tag_lower(self, *args, **kwargs):
        return None

    def tag_bind(self, *args, **kwargs):
        return None

    def yview(self, *args, **kwargs):
        return None

    def yview_scroll(self, *args, **kwargs):
        return None

    def xview(self, *args, **kwargs):
        return None

    def bbox(self, *args, **kwargs):
        return (0, 0, 100, 100)

    def clipboard_clear(self, *args, **kwargs):
        return None

    def clipboard_append(self, *args, **kwargs):
        return None

    def scrollregion(self, *args, **kwargs):
        return None

    # к Scale / Label
    def set(self, *args, **kwargs):
        return None

    def get(self):
        return "50"


class _Event:
    def __init__(self, **kwargs):
        self.x = kwargs.get("x", 0)
        self.y = kwargs.get("y", 0)
        self.width = kwargs.get("width", 900)
        self.height = kwargs.get("height", 600)
        self.delta = kwargs.get("delta", 0)
        self.widget = kwargs.get("widget")


class _Root(_Widget):
    pass


def install():
    """Подменить tkinter и подмодули заглушкой, если настоящего нет."""
    try:
        import tkinter  # noqa: F401
        import tkinter.font  # noqa: F401

        return False
    except Exception:
        pass

    tk = types.ModuleType("tkinter")

    class TclError(Exception):
        pass

    tk.Tk = _Root
    tk.Toplevel = _Root
    tk.Frame = _Widget
    tk.Label = _Widget
    tk.Button = _Widget
    tk.Canvas = _Widget
    tk.Scale = _Widget
    tk.Scrollbar = _Widget
    tk.Entry = _Widget
    tk.Text = _Widget
    tk.Menu = _Widget
    tk.PhotoImage = _Photo
    tk.Event = _Event
    tk.TclError = TclError
    tk.StringVar = _Call
    tk.IntVar = _Call
    tk.BooleanVar = _Call

    font_mod = types.ModuleType("tkinter.font")
    font_mod.families = lambda *args, **kwargs: ("DejaVu Sans", "TkDefaultFont")
    font_mod.Font = _Widget
    tk.font = font_mod

    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.askyesno = lambda *args, **kwargs: True
    messagebox.showinfo = lambda *args, **kwargs: None
    messagebox.showerror = lambda *args, **kwargs: None
    tk.messagebox = messagebox

    ttk = types.ModuleType("tkinter.ttk")
    tk.ttk = ttk

    sys.modules["tkinter"] = tk
    sys.modules["tkinter.font"] = font_mod
    sys.modules["tkinter.messagebox"] = messagebox
    sys.modules["tkinter.ttk"] = ttk
    return True
