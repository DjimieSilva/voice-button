"""Windows, sem bibliotecas: janelas transparentes, rato e teclas em qualquer app, sons, cofre das chaves e arranque.
Tudo por aviso do Windows; nada aqui fica a perguntar de x em x tempo."""
import ctypes, os, shutil, sys, threading, time, winreg, winsound
from ctypes import wintypes as w

from PIL import Image

NAME = "windows"
SELF = -1                                         # só serve no Mac: a nossa app sem janela em uso
u, k, g = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.gdi32

# -- letra e ícones
UI, ICONS = "Segoe UI", "Segoe MDL2 Assets"
FILES = {"text": "C:/Windows/Fonts/segoeui.ttf", "icons": "C:/Windows/Fonts/segmdl2.ttf"}


def bold(size):
    return "Segoe UI Semibold", size


def I(char):
    """O ícone, tal como está na letra do Windows (o Mac troca-o por outro)."""
    return char


# -- arranque
def prepare():
    ctypes.windll.shcore.SetProcessDpiAwareness(1)        # texto nítido


def scale(root):
    return root.winfo_fpixels("1i") / 96


def only_one(name, _folder):
    """False se a app já está aberta."""
    only_one.mutex = k.CreateMutexW(None, False, name)
    return k.GetLastError() != 183


RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart(on=None, command=()):
    """Sem argumentos: diz se abre com o computador. Com on: liga ou desliga."""
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_READ | winreg.KEY_WRITE) as r:
        if on:
            winreg.SetValueEx(r, "Voice Button", 0, winreg.REG_SZ, " ".join(f'"{c}"' for c in command))
        elif on is not None:
            try:
                winreg.DeleteValue(r, "Voice Button")
            except FileNotFoundError:
                pass
        try:
            return bool(winreg.QueryValueEx(r, "Voice Button")[0])
        except FileNotFoundError:
            return False


def missing():
    """Autorizações que faltam: [(explicação, o que fazer)]. O Windows não pede nenhuma."""
    return []


def ask_permissions():
    pass


class _Memory(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("load", w.DWORD), ("total", ctypes.c_uint64), ("rest", ctypes.c_uint64 * 6)]


def memory_gb():
    m = _Memory(ctypes.sizeof(_Memory))
    k.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total / 2**30


def open_path(path):
    os.startfile(path)


HIDDEN = {"creationflags": 0x08000000}                     # processo sem janela preta


def can_film():
    """Gravar o ecrã precisa do ffmpeg, que não vem com a app."""
    return shutil.which("ffmpeg") is not None


# -- sons
def beep(freq, ms):
    try:
        winsound.Beep(freq, ms)
    except RuntimeError:                                   # computador sem som
        pass


def ring(on):
    try:
        winsound.PlaySound("C:/Windows/Media/Alarm01.wav" if on else None,
                           winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP if on else 0)
    except RuntimeError:                                   # sem som: o cartão chega
        pass


# -- chaves: Gestor de Credenciais
class _Cred(ctypes.Structure):
    _fields_ = [("flags", w.DWORD), ("type", w.DWORD), ("target", w.LPWSTR), ("comment", w.LPWSTR), ("written", w.FILETIME),
                ("size", w.DWORD), ("blob", ctypes.POINTER(ctypes.c_ubyte)), ("persist", w.DWORD), ("count", w.DWORD),
                ("attrs", ctypes.c_void_p), ("alias", w.LPWSTR), ("user", w.LPWSTR)]


_a = ctypes.WinDLL("advapi32", use_last_error=True)
_a.CredWriteW.argtypes = [ctypes.POINTER(_Cred), w.DWORD]
_a.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.POINTER(ctypes.POINTER(_Cred))]
_a.CredDeleteW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD]
_a.CredFree.argtypes = [ctypes.c_void_p]
VAULT = "Voice Button/"


def saved_key(name):
    p = ctypes.POINTER(_Cred)()
    if not _a.CredReadW(VAULT + name, 1, 0, ctypes.byref(p)):
        return ""
    try:
        return ctypes.string_at(p.contents.blob, p.contents.size).decode("utf-8")
    finally:
        _a.CredFree(p)


def save_key(name, value):
    raw = value.encode("utf-8")
    c = _Cred(type=1, target=VAULT + name, size=len(raw), persist=2, user="Voice Button",
              blob=ctypes.cast(ctypes.create_string_buffer(raw, len(raw)), ctypes.POINTER(ctypes.c_ubyte)))
    if not _a.CredWriteW(ctypes.byref(c), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def drop_key(name):
    _a.CredDeleteW(VAULT + name, 1, 0)


def env_key(name):
    """Lida no registo a cada uso: trocar a variável não obriga a reiniciar a app."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as r:
            return winreg.QueryValueEx(r, name)[0].strip()
    except OSError:
        return os.environ.get(name, "").strip()


# -- janelas
NOACTIVATE, TOOL, LAYERED = 0x08000000, 0x80, 0x80000
u.GetDC.restype = g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = g.SelectObject.restype = ctypes.c_void_p
u.ReleaseDC.argtypes = [w.HWND, ctypes.c_void_p]
g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
g.DeleteObject.argtypes = g.DeleteDC.argtypes = [ctypes.c_void_p]
g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
g.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, w.DWORD]
u.UpdateLayeredWindow.argtypes = [w.HWND, ctypes.c_void_p, ctypes.POINTER(w.POINT), ctypes.POINTER(w.SIZE), ctypes.c_void_p,
                                  ctypes.POINTER(w.POINT), w.DWORD, ctypes.c_void_p, w.DWORD]


def handle(win):
    return u.GetParent(win.winfo_id())


def foreground():
    return u.GetForegroundWindow()


def activate(h):
    u.SetForegroundWindow(h)


def exists(h):
    return bool(u.IsWindow(h or 0))


def behind(own):
    """A janela normal mais acima no ecrã, a seguir às nossas."""
    h = u.GetTopWindow(None)
    while h:
        ex = u.GetWindowLongW(h, -20)
        if (h not in own and u.IsWindowVisible(h) and u.IsWindowEnabled(h) and not u.IsIconic(h)
                and u.GetWindowTextLengthW(h) and not ex & (TOOL | NOACTIVATE)):
            return h
        h = u.GetWindow(h, 2)
    return 0


def work_area(_root):
    """O ecrã sem a barra de tarefas: esquerda, cima, direita, baixo."""
    area = w.RECT()
    u.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
    return area.left, area.top, area.right, area.bottom


def style(hwnd, keyboard=False):
    """Janela nossa: fora da barra de tarefas e, sem keyboard, sem nunca ficar ativa. Conserva o LAYERED: sem ele perde a transparência."""
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) & LAYERED | TOOL | (0 if keyboard else NOACTIVATE))


def cloak(hwnd, on):
    """Tapa a janela sem a fechar: o Windows guarda-a já pintada e o rato passa por ela. Devolve False se não conseguiu."""
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(w.HWND(hwnd), 13, ctypes.byref(ctypes.c_int(on)), 4) == 0


def _color(c):
    return int(c[5:7] + c[3:5] + c[1:3], 16)               # o Windows quer azul, verde, vermelho


def bare(win):
    """Sem moldura, mas onde se pode escrever."""
    win.overrideredirect(True)


def frame(win, line, bar=None, ink=None):
    """Cantos redondos e contorno (Windows 11); bar e ink: cores da barra do título. Devolve a janela."""
    h = handle(win)
    for attr, v in ((33, 2), (34, _color(line)), (35, bar and _color(bar)), (36, ink and _color(ink))):
        if v is not None:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(h, attr, ctypes.byref(ctypes.c_int(v)), 4)
    return h


def cursor():
    p = w.POINT()
    u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


class _Info(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bits", w.WORD), ("rest", w.DWORD * 6)]


class Layer:
    """Janela desenhada com transparência a sério (cantos lisos), que recebe cliques mas nunca o teclado."""
    def __init__(self, win, width, height, x, y):
        self.win, self.size = win, (width, height)
        win.withdraw(); win.overrideredirect(True); win.attributes("-topmost", True)
        win.geometry(f"{width}x{height}+{x}+{y}")
        win.update_idletasks()
        self.hwnd = handle(win)
        u.SetWindowLongW(self.hwnd, -20, u.GetWindowLongW(self.hwnd, -20) | NOACTIVATE | TOOL | LAYERED)
        screen = u.GetDC(None)
        self.dc = g.CreateCompatibleDC(screen)
        bits = ctypes.c_void_p()
        info = _Info(40, width, -height, 1, 32)
        self.bitmap = g.CreateDIBSection(self.dc, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        self.first = g.SelectObject(self.dc, self.bitmap)
        u.ReleaseDC(None, screen)
        self.bits = bits.value
        self.push(Image.new("RGBA", self.size))
        win.deiconify()

    def push(self, im):
        raw = im.convert("RGBa").tobytes("raw", "BGRa")
        ctypes.memmove(self.bits, raw, len(raw))
        blend = (ctypes.c_ubyte * 4)(0, 0, 255, 1)
        u.UpdateLayeredWindow(self.hwnd, None, None, ctypes.byref(w.SIZE(*self.size)), self.dc,
                              ctypes.byref(w.POINT(0, 0)), 0, ctypes.byref(blend), 2)

    def part(self, x, y, width, height, sx, sy):
        """Mostra só um pedaço do desenho, a partir de (sx, sy), noutro sítio do ecrã. O Windows faz tudo: nada é redesenhado."""
        blend = (ctypes.c_ubyte * 4)(0, 0, 255, 1)
        u.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(w.POINT(x, y)), ctypes.byref(w.SIZE(width, height)), self.dc,
                              ctypes.byref(w.POINT(sx, sy)), 0, ctypes.byref(blend), 2)

    def free(self):
        """Fecha a janela e devolve a memória do desenho."""
        self.win.destroy()
        g.SelectObject(self.dc, self.first)
        g.DeleteObject(self.bitmap)
        g.DeleteDC(self.dc)


# -- rato: botões laterais em qualquer app, e a janela em uso
LRESULT = ctypes.c_ssize_t
HOOK = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)
FRONT = ctypes.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
u.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOK, w.HINSTANCE, w.DWORD]
u.SetWindowsHookExW.restype = w.HANDLE
u.CallNextHookEx.argtypes = [w.HANDLE, ctypes.c_int, w.WPARAM, w.LPARAM]
u.CallNextHookEx.restype = LRESULT
u.SetWinEventHook.argtypes = [w.DWORD, w.DWORD, w.HMODULE, FRONT, w.DWORD, w.DWORD, w.DWORD]
u.SetWinEventHook.restype = w.HANDLE
k.GetModuleHandleW.restype = w.HMODULE
k.GetModuleHandleW.argtypes = [w.LPCWSTR]
XDOWN, XUP = 0x020B, 0x020C


class _Mouse(ctypes.Structure):
    _fields_ = [("pt", w.POINT), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


def listen(_root, on_button, on_front, failed):
    """on_button(botão, carregado) devolve True para a app por baixo não receber o clique (None: não interessa o rato); on_front(janela) quando se muda de janela."""
    def mouse(code, msg, data):
        if code == 0 and (msg == XDOWN or msg == XUP):
            try:
                if on_button(ctypes.cast(data, ctypes.POINTER(_Mouse)).contents.data >> 16, msg == XDOWN):
                    return 1
            except Exception as e:
                failed(e)
        return u.CallNextHookEx(None, code, msg, data)

    def front(_h, _event, hwnd, *_):
        try:
            on_front(hwnd or 0)
        except Exception as e:
            failed(e)

    def run():
        listen.keep = HOOK(mouse), FRONT(front)            # têm de continuar vivos
        a = u.SetWindowsHookExW(14, listen.keep[0], k.GetModuleHandleW(None), 0) if on_button else True
        b = u.SetWinEventHook(3, 3, None, listen.keep[1], 0, 0, 0)
        if not a or not b:
            failed("o Windows recusou a ligação ao rato ou às janelas")
        msg = w.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
    threading.Thread(target=run, daemon=True).start()


# -- teclas
UP = 2
CTRL, ENTER, V, MASK = 0x11, 0x0D, 0x56, 0xE8     # MASK: tecla sem função; impede o Alt ou o Win sozinhos de abrirem menus
MAGIC = 0x766F6963                                # marca das teclas que somos nós a enviar
MODS = {"ctrl": (0xA2, 0xA3, 0x11), "alt": (0xA4, 0x12), "shift": (0xA0, 0xA1, 0x10), "win": (0x5B, 0x5C)}
CODE = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B}
WHICH = {vk: name for name, vks in MODS.items() for vk in vks} | {0xA5: "altgr"}
NAMES = {**{c: chr(c).lower() for c in [*range(0x30, 0x3A), *range(0x41, 0x5B)]}, **{0x6F + n: f"f{n}" for n in range(1, 25)}}
ESC = 0x1B
EXAMPLE = "Like Ctrl+Z Z (hold Ctrl, tap Z twice), Ctrl+Shift+1 or F8"


class _KeyInput(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _Input(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("key", _KeyInput), ("rest", ctypes.c_ubyte * 8)]


class _Key(ctypes.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


def send(keys):
    """keys: [(código, 0 ou UP)], enviadas juntas e com a nossa marca, para as deixarmos passar."""
    every = (_Input * len(keys))(*(_Input(1, _KeyInput(c, u.MapVirtualKeyW(c, 0), f, 0, MAGIC)) for c, f in keys))
    u.SendInput(len(keys), every, ctypes.sizeof(_Input))


def tap(*keys):
    send([(c, 0) for c in keys] + [(c, UP) for c in reversed(keys)])


def quiet_mods(mods):
    """Uma tecla nossa com Alt ou Win: sem isto, largar o Alt abria o menu da app."""
    if "alt" in mods or "win" in mods:
        tap(MASK)


def enter():
    tap(ENTER)


def paste_keys(then_enter=False):
    tap(CTRL, V)
    if then_enter:
        time.sleep(0.15)
        enter()


def held():
    """Ctrl, Alt, Shift e Win carregados agora. O AltGr escreve @ e €, por isso com ele nada é nosso (None)."""
    down = lambda c: u.GetAsyncKeyState(c) & 0x8000
    return None if down(0xA5) else tuple(m for m in MODS if any(down(c) for c in MODS[m][:2 if m != "alt" else 1]))


class KeyHook:
    """Avisa de cada tecla: each(código, carregada, modificadores) devolve True para a app por baixo não a receber."""
    def __init__(self, each, failed):
        self.each, self.failed = each, failed
        ready = threading.Event()
        self.thread = threading.Thread(target=self.run, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(2)

    def stop(self):
        u.PostThreadMessageW(self.thread.native_id, 0x12, 0, 0)

    def run(self, ready):
        def every(code, msg, data):
            if code == 0:
                try:
                    e = ctypes.cast(data, ctypes.POINTER(_Key)).contents
                    if e.extra != MAGIC and self.each(e.vk, not e.flags & 0x80, held()):
                        return 1
                except Exception as err:
                    self.failed(err)
            return u.CallNextHookEx(None, code, msg, data)
        fn, msg = HOOK(every), w.MSG()
        u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        h = u.SetWindowsHookExW(13, fn, k.GetModuleHandleW(None), 0)
        if not h:
            self.failed("o Windows recusou a ligação ao teclado")
        ready.set()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        u.UnhookWindowsHookEx(w.HANDLE(h))
