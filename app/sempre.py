"""O guardião: abre a voz e as notas com o computador e volta a abrir a que parar sem ser a pedido.
É um processo mínimo que dorme até o Windows o avisar de que uma delas acabou; as apps, por sua vez, voltam a abri-lo a ele.
O que cada app quer fica em Settings/on-voice.json e on-notes.json:
  always: abre com o computador e volta se parar (desligado até a pessoa o ligar)    open: false só quando a fecharam no menu"""
import ctypes, json, subprocess, sys, threading, time, zlib
from ctypes import wintypes as w
from pathlib import Path

import pastas, sistema

DIR = pastas.SETTINGS
ID = zlib.crc32(str(pastas.HOME).encode())         # outra pasta é outra app
APPS = {"voice": [], "notes": ["--notes"]}
GUARD = "--guard"
NAMES = {"voice": "Voice Button", "notes": "Notes"}
FOREVER, SYNC = 0xFFFFFFFF, 0x100000

k = ctypes.WinDLL("kernel32", use_last_error=True)
for f in (k.CreateMutexW, k.OpenMutexW, k.CreateEventW, k.OpenEventW, k.OpenProcess):
    f.restype = w.HANDLE
k.CreateMutexW.argtypes = [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
k.OpenMutexW.argtypes = k.OpenEventW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
k.CreateEventW.argtypes = [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR]
k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
k.WaitForMultipleObjects.argtypes = [w.DWORD, ctypes.POINTER(w.HANDLE), w.BOOL, w.DWORD]
k.WaitForSingleObject.restype = k.WaitForMultipleObjects.restype = w.DWORD
k.SetEvent.argtypes = k.CloseHandle.argtypes = [w.HANDLE]


def read(app):
    try:
        return {"always": False, "open": True} | json.loads((DIR / f"on-{app}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"always": False, "open": True}


def change(app, **new):
    pastas.write(DIR / f"on-{app}.json", json.dumps(read(app) | new))


def wanted(app):
    s = read(app)
    return s["always"] and s["open"]


# -- quem está aberto
def only_one(who):
    """True se somos os únicos; fica nosso até o processo acabar. Só então se escreve o número do processo."""
    h = k.CreateMutexW(None, False, f"{who}-{ID}")
    if ctypes.get_last_error() == 183:
        k.CloseHandle(h)
        return False
    only_one.keep = h
    (DIR / f"process-{who}.txt").write_text(str(k.GetCurrentProcessId()))
    return True


def running(who):
    h = k.OpenMutexW(SYNC, False, f"{who}-{ID}")
    if h:
        k.CloseHandle(h)
    return bool(h)


def process(who):
    """A ligação ao processo que está aberto, para se saber quando acaba. None se não há."""
    if running(who):
        try:
            return k.OpenProcess(SYNC, False, int((DIR / f"process-{who}.txt").read_text())) or None
        except (OSError, ValueError):
            pass


def start(*args):
    exe, *rest = pastas.command(*args)
    quiet = Path(exe).with_name("pythonw.exe")      # aberta a partir do código: sem janela preta
    return subprocess.Popen([str(quiet if not pastas.FROZEN and quiet.exists() else exe), *rest], cwd=pastas.APP, **sistema.HIDDEN)


def launch(app):
    return start(*APPS[app])


def leaving():
    """O Windows está a desligar-se: não abrir nada."""
    return ctypes.windll.user32.GetSystemMetrics(0x2000)


# -- do lado das apps
def tell():
    """Avisa o guardião de que alguma coisa mudou; se ele não está, abre-o."""
    h = k.OpenEventW(2, False, f"guardiao-{ID}")
    if h:
        k.SetEvent(h)
        k.CloseHandle(h)
    if not running("guardian") and not leaving():
        start(GUARD)


class Watch:
    """Dentro de cada app: enquanto o «Always on» estiver ligado, o guardião também não fica em baixo."""
    def __init__(self, app, log):
        self.app, self.log, self.on = app, log, threading.Event()
        change(app, open=True)
        read(app)["always"] and self.on.set()
        threading.Thread(target=self.run, daemon=True).start()

    def always(self):
        return self.on.is_set()

    def flip(self):
        change(self.app, always=not self.always())
        sistema.autostart(any(read(a)["always"] for a in APPS), pastas.command(GUARD, "--login"))
        self.on.clear() if self.on.is_set() else self.on.set()
        tell()

    def closing(self):
        self.on.clear()
        change(self.app, open=False)
        if running("guardian"):
            tell()

    def run(self):
        while True:
            self.on.wait()
            h, end = process("guardian"), time.time() + 5
            if not h:
                tell()
                while not h and time.time() < end:
                    time.sleep(0.2)
                    h = process("guardian")
            if h:
                k.WaitForSingleObject(h, FOREVER)
                k.CloseHandle(h)
            time.sleep(0.5 if self.app == "voice" else 2)       # as duas não o abrem ao mesmo tempo


# -- o guardião
def main():
    DIR.mkdir(parents=True, exist_ok=True)
    if not only_one("guardian"):
        return
    look = k.CreateEventW(None, False, False, f"guardiao-{ID}")
    if "--login" in sys.argv:                      # o computador acabou de ligar: o que foi fechado ontem volta hoje
        for app in APPS:
            read(app)["always"] and change(app, open=True)
    open_, born, tries, due = {}, {}, dict.fromkeys(APPS, 0), dict.fromkeys(APPS, 0.0)
    while any(wanted(a) for a in APPS):
        now = time.monotonic()
        for app in APPS:
            if app in open_:
                continue
            h = process(app)
            if not h and wanted(app) and due[app] <= now and not leaving() and not running(app):
                p = launch(app)
                h = p._handle.Detach()
            if h:
                open_[app], born[app] = h, now
        late = [due[a] - now for a in APPS if a not in open_ and wanted(a)]
        wait = max(100, min(60_000, int(min(late) * 1000) + 50)) if late else FOREVER
        names = list(open_)
        r = k.WaitForMultipleObjects(len(names) + 1, (w.HANDLE * (len(names) + 1))(look, *(open_[n] for n in names)), False, wait)
        if 1 <= r <= len(names):
            app = names[r - 1]
            k.CloseHandle(open_.pop(app))
            tries[app] = 0 if time.monotonic() - born[app] > 60 else tries[app] + 1
            due[app] = time.monotonic() + min(60, 0.25 * 2 ** tries[app])      # se cai sempre ao abrir, tenta cada vez mais devagar
        elif r == FOREVER:                         # não devia acontecer; nunca ficar às voltas
            time.sleep(5)

