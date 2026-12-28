"""macOS, com o PyObjC. Mesmos nomes que windows.py.
Escrever noutras apps e ouvir teclas pede a autorização «Acessibilidade»; o microfone pede a dele na primeira gravação.
O que já foi testado, e onde, está no README."""
import fcntl, io, os, plistlib, subprocess, threading, time
from pathlib import Path

import objc
import Quartz as Q
from AppKit import (NSApp, NSColor, NSEvent, NSImage, NSImageView, NSRunningApplication, NSScreen, NSSound, NSWorkspace,
                    NSWorkspaceApplicationKey, NSWorkspaceDidActivateApplicationNotification)
from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
from Foundation import NSData, NSMakeRect
from PIL import Image

NAME = "mac"
SELF = -os.getpid()                               # as outras apps são o número do processo, em negativo; as nossas janelas, o endereço

# -- letra e ícones
UI = ICONS = "Helvetica Neue"
FILES = {"text": "/System/Library/Fonts/HelveticaNeue.ttc", "icons": "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"}
SIGNS = {"\uE711": "✕", "\uE8A7": "↗", "\uE8C8": "❐", "\uE823": "◷", "\uE74D": "✖", "\uE72B": "←", "\uE73A": "☑", "\uE739": "☐",
         "\uE721": "⌕", "\uE950": "◎", "\uE81C": "≡", "\uE945": "✦", "\uE713": "✲", "\uE7F4": "▣", "\uE71A": "■", "\uE70B": "✎",
         "\uEA8F": "♪"}


def bold(size):
    return UI, size, "bold"


def I(char):
    return SIGNS.get(char, char)


# -- arranque
def prepare():
    pass                                          # nada antes do Tk: é ele que tem de criar a aplicação


def scale(root):
    """As letras medem-se em pontos: com esta escala ficam do tamanho das do Windows."""
    root.tk.call("tk", "scaling", 96 / 72)
    NSApp().setActivationPolicy_(1)               # sem ícone na Dock nem barra de menus
    return 1.0


def only_one(_name, folder):
    only_one.file = open(folder / "open.lock", "w")
    try:
        fcntl.flock(only_one.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


AGENT = Path.home() / "Library" / "LaunchAgents" / "pt.jaimesilva.voice-button.plist"


def autostart(on=None, command=()):
    if on:
        AGENT.parent.mkdir(parents=True, exist_ok=True)
        AGENT.write_bytes(plistlib.dumps({"Label": AGENT.stem, "ProgramArguments": list(command), "RunAtLoad": True}))
    elif on is not None:
        AGENT.unlink(missing_ok=True)
    return AGENT.exists()


def trusted(ask=False):
    return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: ask}))


def missing():
    if trusted():
        return []
    page = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
    return [("Let it type for you: turn on Voice Button in System Settings, Privacy & Security, Accessibility. Then open it again.",
             lambda: (trusted(True), subprocess.Popen(["open", page])))]


def ask_permissions():
    trusted(True)


def memory_gb():
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30


def open_path(path):
    subprocess.Popen(["open", str(path)])


HIDDEN = {}


def can_film():
    return False                                  # o Mac já traz: Cmd+Shift+5


# -- sons
def beep(freq, _ms):
    if s := NSSound.soundNamed_("Basso" if freq < 400 else "Pop" if freq < 800 else "Tink"):
        s.stop(); s.play()


def ring(on):
    s = NSSound.soundNamed_("Glass")
    if s:
        s.setLoops_(True)
        s.play() if on else s.stop()


# -- chaves: Porta-chaves
VAULT = "Voice Button"


def saved_key(name):
    import keyring
    try:
        return keyring.get_password(VAULT, name) or ""
    except keyring.errors.KeyringError:
        return ""


def save_key(name, value):
    import keyring
    keyring.set_password(VAULT, name, value)


def drop_key(name):
    import keyring
    try:
        keyring.delete_password(VAULT, name)
    except keyring.errors.KeyringError:
        pass


def env_key(name):
    return os.environ.get(name, "").strip()


# -- janelas
def _window(win):
    """A janela do Mac por trás da janela do Tk: encontra-se por um título só dela, que logo a seguir volta ao que era."""
    if not hasattr(win, "mac"):
        old, mark = win.title(), f"voice-button-{id(win)}"
        win.title(mark)
        win.update_idletasks()
        win.mac = next(n for n in NSApp().windows() if n.title() == mark)
        win.title(old)
    return win.mac


def handle(win):
    return objc.pyobjc_id(_window(win))


def _float(win):
    """À vista em todos os ecrãs, mesmo quando outra app está à frente."""
    n = _window(win)
    n.setHidesOnDeactivate_(False)
    n.setCollectionBehavior_(1 | 16 | 256)        # todas as secretárias, quieta, por cima de apps em ecrã inteiro
    n.setLevel_(3)                                # 3: por cima das janelas normais
    if not hasattr(win, "floats"):                # o Tk volta a pô-la ao nível das outras quando a mostra
        win.floats = win.bind("<Map>", lambda e: e.widget is win and win.after_idle(n.setLevel_, 3), add="+")


def foreground():
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if not app:
        return 0
    if app.processIdentifier() != os.getpid():
        return -app.processIdentifier()
    key = NSApp() and NSApp().keyWindow()
    return objc.pyobjc_id(key) if key else style.writing or SELF


def _app(h):
    return NSRunningApplication.runningApplicationWithProcessIdentifier_(-h) if h and h < 0 else None


def activate(h):
    if app := _app(h):
        me = NSRunningApplication.currentApplication()
        if me.isActive() and app.respondsToSelector_("activateFromApplication:options:"):
            app.activateFromApplication_options_(me, 0)      # desde o macOS 14, quem está à frente é que cede o lugar
        else:
            app.activateWithOptions_(2)


def exists(h):
    app = _app(h)
    return bool(app) and not app.isTerminated()


def behind(_own):
    for app in NSWorkspace.sharedWorkspace().runningApplications():
        if app.activationPolicy() == 0 and not app.isHidden() and app.processIdentifier() != os.getpid():
            return -app.processIdentifier()
    return 0


def work_area(_root):
    s = NSScreen.screens()[0]
    v, high = s.visibleFrame(), s.frame().size.height          # no Mac o zero é em baixo
    return v.origin.x, high - v.origin.y - v.size.height, v.origin.x + v.size.width, high - v.origin.y


def style(hwnd, keyboard=False):
    """keyboard: escreve-se nesta janela, e a app fica à frente enquanto durar."""
    if keyboard:
        style.writing = hwnd
        NSApp().activateIgnoringOtherApps_(True)
    elif style.writing == hwnd:
        style.writing = 0


style.writing = 0


def cloak(_hwnd, _on):
    return False                                  # não há: quem chama fecha a janela e volta a construí-la


def bare(win):
    """Sem moldura, mas onde se pode escrever: com overrideredirect o macOS nunca lhe dá o teclado."""
    win.tk.call("::tk::unsupported::MacWindowStyle", "style", win._w, "plain", "none")
    win.bare = True


def frame(win, line, bar=None, ink=None):
    h = handle(win)
    if hasattr(win, "bare") or win.overrideredirect():
        _float(win)
    return h


def cursor():
    p = NSEvent.mouseLocation()
    return round(p.x), round(NSScreen.screens()[0].frame().size.height - p.y)


class Layer:
    """Janela transparente com um desenho lá dentro, posto pelo sistema: o Tk não pinta por cima de transparente.
    Os cliques passam onde não há desenho."""
    def __init__(self, win, width, height, x, y):
        self.win, self.size = win, (width, height)
        win.withdraw(); win.overrideredirect(True); win.attributes("-topmost", True)
        win.attributes("-transparent", True)
        win.config(bg="systemTransparent")
        win.geometry(f"{width}x{height}+{x}+{y}")
        win.deiconify()
        win.update_idletasks()
        n, self.hwnd = _window(win), handle(win)
        _float(win)
        n.setHasShadow_(False); n.setOpaque_(False); n.setBackgroundColor_(NSColor.clearColor())
        self.view = NSImageView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))
        self.view.setImageScaling_(2)                        # 2: tamanho natural, sem esticar
        n.contentView().addSubview_(self.view)
        self.push(Image.new("RGBA", self.size))
        self.inside = False
        self.look()

    def look(self):
        """O macOS não diz a uma app parada que o rato lhe passou por cima: vê-se aqui, dez vezes por segundo."""
        w, (x, y) = self.win, cursor()
        if not w.winfo_exists():
            return
        inside = 0 <= x - w.winfo_x() < w.winfo_width() and 0 <= y - w.winfo_y() < w.winfo_height()
        if inside and not self.inside:
            w.event_generate("<Enter>")
        self.inside = inside
        w.after(100, self.look)

    def push(self, im):
        raw = io.BytesIO()
        im.save(raw, "TIFF")
        data = raw.getvalue()
        self.view.setImage_(NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(data, len(data))))

    def part(self, x, y, width, height, sx, sy):
        self.win.geometry(f"{width}x{height}+{x}+{y}")
        self.view.setFrameOrigin_((-sx, height + sy - self.size[1]))          # no Mac o zero é em baixo

    def free(self):
        self.win.destroy()


# -- rato e teclas: uma escuta do sistema, noutro fio
MAGIC = 0x766F6963
USER = Q.kCGEventSourceUserData


class _Tap:
    """each(tipo, evento) devolve True para a app por baixo não receber o evento."""
    def __init__(self, kinds, each, failed):
        self.kinds, self.each, self.failed, self.loop = kinds, each, failed, None
        ready = threading.Event()
        threading.Thread(target=self.run, args=(ready,), daemon=True).start()
        ready.wait(2)

    def stop(self):
        if self.loop:
            Q.CFRunLoopStop(self.loop)

    def run(self, ready):
        def every(_proxy, kind, event, _info):
            try:
                if kind in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):
                    Q.CGEventTapEnable(tap, True)
                elif Q.CGEventGetIntegerValueField(event, USER) != MAGIC and self.each(kind, event):
                    return None
            except Exception as e:
                self.failed(e)
            return event
        mask = sum(1 << kind for kind in self.kinds)
        tap = Q.CGEventTapCreate(Q.kCGSessionEventTap, Q.kCGHeadInsertEventTap, Q.kCGEventTapOptionDefault, mask, every, None)
        if not tap:
            self.failed("falta a autorização Acessibilidade")
            return ready.set()
        self.loop = Q.CFRunLoopGetCurrent()
        source = Q.CFMachPortCreateRunLoopSource(None, tap, 0)
        Q.CFRunLoopAddSource(self.loop, source, Q.kCFRunLoopCommonModes)
        ready.set()
        Q.CFRunLoopRun()
        Q.CGEventTapEnable(tap, False)
        Q.CFMachPortInvalidate(tap)


def listen(root, on_button, on_front, failed):
    def mouse(kind, event):
        n = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventButtonNumber)      # 3 = de trás, 4 = da frente
        return n in (3, 4) and on_button(n - 2, kind == Q.kCGEventOtherMouseDown)

    def front(note):
        pid = note.userInfo()[NSWorkspaceApplicationKey].processIdentifier()
        if pid != os.getpid():
            on_front(-pid)
        listen.ours = time.time() if pid == os.getpid() else 0      # aqui dentro não se pode chamar o Tk

    def later():
        """O aviso chega antes do clique que nos trouxe à frente: só depois se sabe se é para escrever aqui."""
        if listen.ours and time.time() - listen.ours > 0.1:
            listen.ours = 0
            on_front(foreground())
        root.after(50, later)
    listen.ours = 0
    later()
    listen.tap = _Tap((Q.kCGEventOtherMouseDown, Q.kCGEventOtherMouseUp), mouse, failed)
    listen.keep = NSWorkspace.sharedWorkspace().notificationCenter().addObserverForName_object_queue_usingBlock_(
        NSWorkspaceDidActivateApplicationNotification, None, None, front)


UP = 2
ENTER, V, ESC = 36, 9, 53
MODS = {"ctrl": (59, 62), "alt": (58, 61), "shift": (56, 60), "cmd": (55, 54)}
CODE = {name: codes[0] for name, codes in MODS.items()}
FLAGS = {"ctrl": Q.kCGEventFlagMaskControl, "alt": Q.kCGEventFlagMaskAlternate, "shift": Q.kCGEventFlagMaskShift,
         "cmd": Q.kCGEventFlagMaskCommand}
WHICH = {code: name for name, codes in MODS.items() for code in codes}
NAMES = {**dict(zip((0, 11, 8, 2, 14, 3, 5, 4, 34, 38, 40, 37, 46, 45, 31, 35, 12, 15, 1, 17, 32, 9, 13, 7, 16, 6), "abcdefghijklmnopqrstuvwxyz")),
         **dict(zip((29, 18, 19, 20, 21, 23, 22, 26, 28, 25), "0123456789")),
         **{c: f"f{n}" for n, c in enumerate((122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111), 1)}}
EXAMPLE = "Like Ctrl+Z Z (hold Ctrl, tap Z twice), Cmd+Shift+1 or F8"


def send(keys):
    now = 0
    for code, up in keys:
        if mod := WHICH.get(code):
            now = now & ~FLAGS[mod] if up else now | FLAGS[mod]
        e = Q.CGEventCreateKeyboardEvent(None, code, not up)
        Q.CGEventSetFlags(e, now)
        Q.CGEventSetIntegerValueField(e, USER, MAGIC)
        Q.CGEventPost(Q.kCGHIDEventTap, e)
        time.sleep(0.004)


def tap(*keys):
    send([(c, 0) for c in keys] + [(c, UP) for c in reversed(keys)])


def quiet_mods(_mods):
    pass


def _others_front(limit=0.8):
    """Um clique no botão põe-nos à frente por um instante: espera que a app onde se escreve volte."""
    end = time.time() + limit
    while time.time() < end:
        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app and app.processIdentifier() != os.getpid():
            return
        time.sleep(0.02)


def enter():
    _others_front()
    tap(ENTER)


def paste_keys(then_enter=False):
    _others_front()
    tap(CODE["cmd"], V)
    if then_enter:
        time.sleep(0.15)
        tap(ENTER)


def _mods(flags):
    return tuple(m for m in MODS if flags & FLAGS[m])


def held():
    return _mods(Q.CGEventSourceFlagsState(Q.kCGEventSourceStateCombinedSessionState))


class KeyHook:
    def __init__(self, each, failed):
        def every(kind, event):
            code, flags = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventKeycode), Q.CGEventGetFlags(event)
            down = bool(flags & FLAGS.get(WHICH.get(code), 0)) if kind == Q.kCGEventFlagsChanged else kind == Q.kCGEventKeyDown
            return each(code, down, _mods(flags))
        self.tap = _Tap((Q.kCGEventKeyDown, Q.kCGEventKeyUp, Q.kCGEventFlagsChanged), every, failed)

    def stop(self):
        self.tap.stop()
