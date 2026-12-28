"""Só no Windows. O ícone ao lado do relógio do Windows (na setinha), com o seu menu, e os recados entre a voz e as notas.
Vive no seu próprio fio e só acorda quando lhe tocam."""
import ctypes, threading
from ctypes import wintypes as w

import pastas
from sempre import ID

u, s, k = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.kernel32
LRESULT = ctypes.c_ssize_t
PROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
TOUCH, SAY, END = 0x8001, 0x8002, 0x8003
HELLO, STATE, TALK, NOTE = 1, 2, 3, 4              # recados: «cheguei», a voz mudou (0 parada, 1 a ditar, 2 a falar uma nota), falar uma nota, nota pronta


class _Class(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", w.HINSTANCE), ("icon", w.HICON),
                ("cursor", w.HANDLE), ("back", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class _Icon(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("hwnd", w.HWND), ("id", w.UINT), ("flags", w.UINT), ("msg", w.UINT), ("icon", w.HICON), ("tip", w.WCHAR * 128),
                ("state", w.DWORD), ("mask", w.DWORD), ("info", w.WCHAR * 256), ("ver", w.UINT), ("title", w.WCHAR * 64), ("iflags", w.DWORD),
                ("guid", ctypes.c_ubyte * 16), ("balloon", w.HICON)]


u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.DefWindowProcW.restype = LRESULT
u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4, w.HWND, w.HMENU, w.HINSTANCE, ctypes.c_void_p]
u.CreateWindowExW.restype = u.FindWindowW.restype = w.HWND
u.FindWindowW.argtypes = [w.LPCWSTR, w.LPCWSTR]
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
u.LoadImageW.restype = w.HANDLE
u.CreatePopupMenu.restype = w.HMENU
u.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
u.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, ctypes.c_void_p]
u.DestroyMenu.argtypes = [w.HMENU]
u.SetForegroundWindow.argtypes = u.DestroyWindow.argtypes = [w.HWND]
k.GetModuleHandleW.argtypes = [w.LPCWSTR]
k.GetModuleHandleW.restype = w.HMODULE
s.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(_Icon)]


def window(app):
    return f"{app}-tray-{ID}"


def say(app, what, value=0):
    """Recado para a outra app. False se ela não está aberta."""
    h = u.FindWindowW(window(app), None)
    return bool(h and u.PostMessageW(h, SAY, what, value))


class Tray:
    """menu(): [(texto, marcado, ação)], None para um traço; uma lista no lugar da ação abre ao lado.
    chosen(ação) e heard(recado, valor) são chamados neste fio: quem os recebe passa-os ao seu."""
    def __init__(self, app, name, menu, chosen, heard, failed):
        self.app, self.name, self.menu, self.chosen, self.heard, self.failed = app, name, menu, chosen, heard, failed
        self.hwnd, ready = None, threading.Event()
        self.thread = threading.Thread(target=self.run, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(3)

    def close(self):
        """Tira o ícone. Sem isto ficava lá um fantasma até lhe passarem o rato por cima."""
        u.PostMessageW(self.hwnd, END, 0, 0)
        self.thread.join(2)

    def run(self, ready):
        self.reborn = u.RegisterWindowMessageW("TaskbarCreated")
        try:                                       # menu escuro quando o Windows está escuro
            ctypes.windll.uxtheme[135](1)
        except (AttributeError, OSError):
            pass
        inst = k.GetModuleHandleW(None)
        self.keep = PROC(self.message)
        c = _Class(proc=self.keep, inst=inst, name=window(self.app))
        u.RegisterClassW(ctypes.byref(c))
        self.hwnd = u.CreateWindowExW(0x80, window(self.app), self.name, 0, 0, 0, 0, 0, None, None, inst, None)
        size = u.GetSystemMetrics(49)
        icon = u.LoadImageW(None, str(pastas.APP / "icones" / f"{self.app}.ico"), 1, size, size, 0x10)
        self.icon = _Icon(size=ctypes.sizeof(_Icon), hwnd=self.hwnd, id=1 if self.app == "voice" else 2, flags=7, msg=TOUCH, icon=icon, tip=self.name)
        self.show()
        ready.set()
        msg = w.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))

    def show(self):
        """Ao ligar o computador pode ainda não haver barra: o Windows avisa quando ela aparece (reborn)."""
        s.Shell_NotifyIconW(0, ctypes.byref(self.icon))

    def message(self, h, msg, a, b):
        try:
            if msg == TOUCH and b in (0x202, 0x205):           # largou o botão esquerdo ou o direito
                self.open()
            elif msg == SAY:
                self.heard(a, b)
            elif msg == self.reborn:
                self.show()
            elif msg == END:
                s.Shell_NotifyIconW(2, ctypes.byref(self.icon))
                u.DestroyWindow(h)
                u.PostQuitMessage(0)
            else:
                return u.DefWindowProcW(h, msg, a, b)
        except Exception as e:
            self.failed(e)
        return 0

    def build(self, items, acts):
        m = u.CreatePopupMenu()
        for it in items:
            if it is None:
                u.AppendMenuW(m, 0x800, 0, None)
            elif isinstance(it[2], list):
                u.AppendMenuW(m, 0x10, self.build(it[2], acts), it[0])
            else:
                acts.append(it[2])
                u.AppendMenuW(m, 8 if it[1] else 0, len(acts), it[0])
        return m

    def open(self):
        acts, p = [], w.POINT()
        m = self.build(self.menu(), acts)
        u.GetCursorPos(ctypes.byref(p))
        u.SetForegroundWindow(self.hwnd)                       # sem isto o menu não fechava ao clicar fora
        n = u.TrackPopupMenu(m, 0x100 | 0x20 | 2, p.x, p.y, 0, self.hwnd, None)
        u.PostMessageW(self.hwnd, 0, 0, 0)
        u.DestroyMenu(m)
        self.chosen(acts[n - 1] if n else None)
