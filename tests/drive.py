"""A app inteira, a sério: rato e teclas verdadeiros, outra app ao lado, imagens de cada passo.
Mexe no rato e escreve: correr só numa máquina onde ninguém esteja a trabalhar (é o que faz .github/workflows/build.yml).
python tests/drive.py <pasta das imagens> <fala.wav>"""
import faulthandler, os, subprocess, sys, tempfile, threading, time, traceback, wave
from pathlib import Path

faulthandler.enable()
if not os.environ.get("CI"):
    sys.exit("This test takes over the mouse and keyboard. Set CI=1 to run it on a spare computer.")
OUT, WAV, HERE = Path(sys.argv[1]), sys.argv[2], Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
HOME = Path(tempfile.mkdtemp()) / "Voice Button"; HOME.mkdir()
os.environ["VOICE_BUTTON_HOME"] = str(HOME)
os.environ["VOICE_BUTTON_TOGETHER"] = "1"                    # voz e notas num só processo, para as podermos ver por dentro; à parte: tests/apart.py
os.environ.pop("GROQ_API_KEY", None)
sys.path.insert(0, str(HERE.parent / "app"))
MAC = sys.platform == "darwin"
import sounddevice as sd
import botao, ditado, modelos, notas, pastas, sistema
from PIL import Image, ImageGrab

with wave.open(WAV) as f:
    assert f.getframerate() == 16000 and f.getnchannels() == 1
    VOICE = f.readframes(f.getnframes())


class Mic:
    """O microfone da máquina de teste: dá a gravação em pedaços, ao ritmo de quem fala."""
    def __init__(self, callback, **_):
        self.fn, self.on = callback, True

    def start(self):
        def feed():
            for i in range(0, len(VOICE), 1600):
                if not self.on:
                    return
                self.fn(VOICE[i:i + 1600]); time.sleep(.05)
        threading.Thread(target=feed, daemon=True).start()

    def stop(self):
        self.on = False

    def close(self):
        pass


sd.RawInputStream = Mic
if MAC:
    import Quartz as Q

    def mouse(x, y, click=False):
        kinds = [(Q.kCGEventMouseMoved, 0)] + ([(Q.kCGEventLeftMouseDown, 0), (Q.kCGEventLeftMouseUp, 0)] if click else [])
        for kind, b in kinds:
            Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(None, kind, (x, y), b)); time.sleep(.03)

    def grab():
        subprocess.run(["screencapture", "-x", str(OUT / "_.png")]); return Image.open(OUT / "_.png").convert("RGB")
else:
    def mouse(x, y, click=False):
        sistema.u.SetCursorPos(int(x), int(y)); sistema.u.mouse_event(1, 0, 0, 0, 0)
        if click:
            sistema.u.mouse_event(2, 0, 0, 0, 0); sistema.u.mouse_event(4, 0, 0, 0, 0)
    grab = ImageGrab.grab


def key(*codes):
    """Teclas como as de uma pessoa: sem a marca que a app põe nas dela."""
    for c, up in [(c, 0) for c in codes] + [(c, 2) for c in reversed(codes)]:
        if MAC:
            e = Q.CGEventCreateKeyboardEvent(None, c, not up)
            Q.CGEventSetFlags(e, sum(sistema.FLAGS[sistema.WHICH[m]] for m in codes if m in sistema.WHICH) if c not in sistema.WHICH or not up else 0)
            Q.CGEventPost(Q.kCGHIDEventTap, e)
        else:
            sistema.u.keybd_event(c, 0, up, 0)
        time.sleep(.02)


CODE = {n: c for c, n in sistema.NAMES.items()}
bad, frames = [], []
shot = lambda name: grab().save(OUT / f"{name}.png")


def check(name, ok, extra=""):
    print(("ok   " if ok else "FAIL ") + name, extra, flush=True)
    ok or bad.append(name)


def until(fn, secs):
    end = time.time() + secs
    while time.time() < end and not fn():
        yield .05


NOTES = [("Ideas", "A small app that reads recipes out loud"), ("Ideas", "Paint the garden chairs yellow"), ("Ideas", "Record the sound of the market"),
         ("To do", "Call the dentist"), ("To do", "Send the first draft to the team"), ("To do", "Buy coffee and light bulbs"),
         ("Quick notes", "The spare key is with Ana"), ("Quick notes", "Wifi at the studio is on the fridge")]


def steps(ui):
    p, pad, text = ui.panel, ui.notes.pad, HOME.parent / "target.txt"
    at = lambda: (round(ui.cx * ui.S), round(ui.cy * ui.S))
    said = lambda: text.read_text("utf-8") if text.exists() else ""
    if MAC:
        old = ui.front
        sistema.listen.see = lambda h: (print("     front", h, "last", ui.last, "own" if h in ui.own else ""), old(h))
        ui.front = sistema.listen.see
    BOX[4] = ui.root.winfo_screenwidth()
    print("scale", ui.S, "screen", ui.sw, ui.sh, "memory", round(sistema.memory_gb()), "cores", os.cpu_count(), "recommended", modelos.recommended(), "missing", len(sistema.missing()))
    yield 1.5
    check("first time opens Welcome", bool(p.win) and p.view == "Welcome"); shot("1-welcome")
    p.download("local/tiny"); yield from until(lambda: ditado.CFG["model"], 60); yield .5
    check("downloads a model and uses it", ditado.CFG["model"] == "local/tiny"); shot("2-ready")
    p.close(); yield .4
    if not MAC:                                       # a consola da máquina de teste não faz parte da imagem
        tidy_desktop()
    corner = ui.cx, ui.cy
    ui.cx, ui.cy = 560, 440; ui.settle(); ui.place(); yield .3
    book = pad.book
    for col, line in reversed(NOTES):
        book.move([notas.save(book.folder, line).name], book.store.names.index(col))
    target = subprocess.Popen([sys.executable, str(HERE / "alvo.py"), str(text)]); yield 3
    front = sistema.foreground()
    check("another app is in front", front not in ui.own, front)

    # falar: clique verdadeiro no botão, fala, clique, e o texto aparece na outra app
    mouse(*at()); yield .5
    mouse(*at(), click=True); t = time.time(); yield from until(lambda: ui.state == "rec", 3)
    check("click starts recording", ui.state == "rec")
    mouse(at()[0] - 300, at()[1] - 200)
    while time.time() - t < len(VOICE) / 32000 + .6:
        frames.append((time.time(), grab())); yield .02
    shot("3-talking")
    mouse(*at(), click=True); t = time.time(); yield .1; mouse(at()[0] - 300, at()[1] - 200)
    while time.time() - t < 40 and "dentist" not in said().lower():
        frames.append((time.time(), grab())); yield .05
    check("speech lands in the other app", "dentist" in said().lower(), f"{time.time() - t:.1f}s {said()!r}")
    yield .6; frames.append((time.time(), grab())); shot("4-typed")
    check("the other app is still in front", sistema.foreground() == front)
    check("audio and text are saved", len(list(HOME.glob("Recordings/Audio/*/*.flac"))) == 1 and len(list(HOME.glob("Recordings/Audio/*/text.txt"))) == 1)

    # tecla de um prompt
    ditado.CFG["prompts"] = [{"text": "PROMPT-ONE", "key": "ctrl+shift+1", "enter": False}]; p.bind_keys(); yield .5
    key(sistema.CODE["ctrl"], sistema.CODE["shift"], CODE["1"]); yield from until(lambda: "PROMPT-ONE" in said(), 4)
    check("a prompt key types the prompt", "PROMPT-ONE" in said()); ditado.CFG["prompts"] = []; p.bind_keys()

    # menu e painéis, com o botão no canto
    ui.cx, ui.cy = corner; ui.settle(); ui.place(); yield .3
    mouse(*at()); yield .6; ui.dock_open = True; yield .8; shot("5-menu")
    for view in ("Model", "Models", "Transcripts", "Settings"):
        p.toggle(view); yield .7; shot("6-" + view.lower()); p.close(); yield .3
    ui.dock_open = False

    # notas: passar por cima do autocolante, escrever, abrir, quadro
    mouse(ui.notes.x + 12, ui.notes.y + 12); yield from until(lambda: pad.win, 3); yield 1
    check("hovering the sticker opens the notes", bool(pad.win)); shot("7-notes")
    if pad.win:
        n = len(book.names())
        mouse(pad.line.winfo_rootx() + 60, pad.line.winfo_rooty() + 12, click=True); yield .6
        for c in "milk":
            key(CODE[c]); yield .05
        yield .2; shot("8-writing"); key(sistema.ENTER); yield .6
        print("     keyboard", sistema.foreground(), "notes", pad.hwnd, "line", repr(pad.line.get()))
        check("typing a note saves it", len(book.names()) == n + 1 and any("milk" in x for x in book.names()))
        c = pad.lanes.cards[0][0]; cv = pad.lanes.cols[0][2]
        mouse(cv.winfo_rootx() + 30, cv.winfo_rooty() + c[0] + 12, click=True); yield .7
        check("clicking a card opens the note", pad.page.shown); shot("9-page"); pad.page.back(); yield .3
        mouse(80, 420); yield 1.2
        check("moving away closes the notes", not pad.win)
        check("and gives the keyboard back", sistema.foreground() == front, sistema.foreground())
        pad.board(); yield 1; shot("10-board")
    book.alarms.set(book.files()[0][0], time.time() - 1); yield 1
    check("an alarm rings", bool(ui.notes.pad.book.alarms) and bool(ditado_bell.cards)); shot("11-alarm")
    for w in list(ditado_bell.cards):
        ditado_bell.close(w)

    was = sistema.autostart(); check("opens with the computer: on and off", sistema.autostart(True, pastas.command()) and not sistema.autostart(False), was)
    target.kill()


def tidy_desktop():
    from ctypes import create_unicode_buffer as text
    s, h = sistema.u, sistema.u.GetTopWindow(None)
    while h:
        name = text(200); s.GetWindowTextW(h, name, 200)
        if s.IsWindowVisible(h) and "GitHub" in name.value:
            s.ShowWindow(h, 6)
        h = s.GetWindow(h, 2)


BOX = [30, 60, 730, 500, 0]


def gif():
    """O fotograma só com a outra app e o botão, para o README."""
    if not frames:
        return
    out, last = [], None
    for t, im in frames:
        k = im.width / BOX[4]
        im = im.crop([round(v * k) for v in BOX[:4]]).resize((BOX[2] - BOX[0], BOX[3] - BOX[1]), Image.LANCZOS); small = im.tobytes()
        if small != last:
            out.append((t, im)); last = small
    times = [int(min(1500, (b[0] - a[0]) * 1000)) for a, b in zip(out, out[1:])] + [2500]
    pal = out[-1][1].quantize(128)
    pics = [im.quantize(palette=pal, dither=0) for _, im in out]
    pics[0].save(OUT / "talk.gif", save_all=True, append_images=pics[1:], duration=[max(40, t) for t in times], loop=0, optimize=True)


import avisos
ditado_bell, real = None, avisos.Bell.__init__


def bell(self, *a):
    global ditado_bell
    ditado_bell = self; real(self, *a)


avisos.Bell.__init__ = bell
start = botao.Button.start


def begin(ui):
    start(ui)
    ui.root.report_callback_exception = lambda *a: (bad.append("error"), traceback.print_exception(*a))
    todo = []

    def step():
        try:
            todo or todo.append(steps(ui))
            wait = next(todo[0])
        except StopIteration:
            return ui.root.destroy()
        except Exception:
            traceback.print_exc(); bad.append("crash"); shot("crash")
            return ui.root.destroy()
        ui.root.after(int(wait * 1000), step)
    ui.root.after(800, step)


botao.Button.start = begin
threading.Timer(240, lambda: (print("FAIL took too long"), os._exit(2))).start()
sys.argv = ["ditado.py"]
ditado.main()
gif()
(OUT / "_.png").unlink(missing_ok=True)
print("---- log\n" + (pastas.SETTINGS / "log.txt").read_text("utf-8"))
print("RESULT", "all ok" if not bad else "failed: " + ", ".join(bad), flush=True)
os._exit(bool(bad))
