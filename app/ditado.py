"""Ditado: botão do rato -> fala -> transcreve -> cola onde está o cursor.

Botões laterais do rato (escolhem-se em Settings):
  - talk_button: um clique = grava, outro = para e escreve (talk_mode "hold": grava só enquanto carregas)
  - send_button: carrega em Enter; a gravar, para, escreve e depois carrega em Enter
Os prompts podem ter uma tecla cada um (teclas.py).

Botão vermelho no ecrã: clique = grava; outro clique = para e escreve onde clicaste por último.
Arrastar muda-o de sítio; botão direito abre a pasta das gravações.
Passar por cima mostra a seta: parado, abre a linha de ícones (botao.py) e o painel (painel.py);
a gravar, muda o lado para onde a barra da voz abre.
Os modelos, na internet ou neste computador, estão em modelos.py. As notas são outra app no Windows (notepad.py); no Mac vivem dentro desta (bloco.py).
No Windows, o ícone ao lado do relógio é bandeja.py e voltar a abrir sozinha é sempre.py.
Tudo o que é gravado fica em Recordings, por dia: a voz em Audio (.flac, com o texto em .md e .txt) e o ecrã em Screen (.mp4, ecra.py).
O que muda de sistema para sistema está em sistema/.
"""
import multiprocessing, sys

if __name__ == "__main__":
    multiprocessing.freeze_support()          # sem isto, no Mac, a app montada abria uma segunda cópia de si própria
if __name__ == "__main__" and sys.argv[1:2] == ["--local"]:      # somos o processo do modelo local: nada do resto é preciso
    import local
    local.run(sys.argv[2])
    sys.exit()
if __name__ == "__main__" and sys.platform == "win32":           # as outras duas partes, no Windows
    if "--guard" in sys.argv:
        import sempre
        sempre.main()
        sys.exit()
    if "--notes" in sys.argv or sys.executable.lower().endswith("notes.exe"):
        import notepad
        notepad.main()
        sys.exit()

import array, io, json, os, queue, re, threading, time, zlib

import pyperclip
import soundfile as sf

import botao, modelos, painel, pastas, sistema, teclas
from sistema import I

SPLIT = sistema.NAME == "windows" and not os.environ.get("VOICE_BUTTON_TOGETHER")        # a voz e as notas são duas apps, cada uma com o seu ícone ao lado do relógio
if SPLIT:
    import bandeja, sempre
ALWAYS = "Always on: opens with the computer, comes back if it stops" if SPLIT else "Open when the computer starts"

RATE = 16000
FILE, LOG, POS = pastas.SETTINGS / "settings.json", pastas.SETTINGS / "log.txt", pastas.SETTINGS / "position.json"
ROOT = pastas.HOME / "Recordings"
RECS, SCREEN = ROOT / "Audio", ROOT / "Screen"
PART_S = 600            # áudios longos seguem em partes de 10 min

DEFAULTS = {
    "talk_button": 0,      # botão do rato para falar: 1 = de trás, 2 = da frente, 0 = nenhum
    "send_button": 0,      # botão do rato para o Enter: igual
    "talk_mode": "click",  # "click" = um clique começa, outro para; "hold" = grava enquanto se carrega
    "model": "",           # por escolher: a primeira vez abre Welcome
    "recent": [],          # os três últimos modelos usados
    "servers": [],         # servidores próprios: {"url", "model"}
    "opens": "auto",       # a barra da voz: "auto", "side" (para o lado) ou "tall" (na vertical)
    "language": "auto",    # "auto" ou o código da língua: "en", "pt", "es"...
    "notes": "",           # outra pasta para as notas, por exemplo dentro de um Obsidian
    "tidy": False,         # a IA dá título e coluna às notas novas (vão para a Groq)
    "snippets": {},        # frase dita -> texto colado
    "prompts": [],         # textos prontos: {"text", "key": "ctrl+z z" ou "", "enter": carregar em Enter no fim}
}


def config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        cfg |= json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        cfg["prompts"] = [{"text": "Rewrite your last message to be shorter and clearer.", "key": "", "enter": True}]
    except ValueError:                                # estragado: guarda-o ao lado e recomeça
        FILE.replace(FILE.with_suffix(".broken.json"))
    cfg["prompts"] = [{"key": "", "enter": True, **(p if isinstance(p, dict) else {"text": p})} for p in cfg["prompts"]]
    return cfg


CFG = config()


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + " ".join(map(str, a)) + "\n")


def trim_log(limit=200_000):
    """O registo não cresce para sempre: ao arrancar fica só a parte mais recente."""
    if LOG.exists() and LOG.stat().st_size > limit:
        LOG.write_bytes(LOG.read_bytes()[-limit // 2:].split(b"\n", 1)[-1])


def beep(freq, ms=70):
    threading.Thread(target=sistema.beep, args=(freq, ms), daemon=True).start()


def normalize(x):
    """Sobe o volume da voz (até +30 dB, sem rebentar). x: amostras de 16 bits."""
    some = x[::max(1, len(x) // 100_000)]                 # uma amostra chega para medir
    mean = sum(some) / len(some)
    loud = sorted(abs(v - mean) for v in some)[int(len(some) * 0.999)] + 1e-6
    gain = min(0.8 * 32767 / loud, 30.0)
    return array.array("h", [32767 if (n := int((v - mean) * gain)) > 32767 else -32767 if n < -32767 else n for v in x]), gain


def to_flac(x):
    buf = io.BytesIO()
    with sf.SoundFile(buf, "w", RATE, 1, "PCM_16", format="FLAC") as f:
        f.buffer_write(x.tobytes(), "int16")
    return buf.getvalue()


def snippet(text):
    norm = lambda t: re.sub(r"[^\w ]", "", t).strip().lower()
    table = {norm(k): v for k, v in CFG["snippets"].items()}
    return table.get(norm(text))


PASTING = threading.Lock()


def paste(text, enter=False):
    with PASTING:
        old = None
        try:
            old = pyperclip.paste()
        except Exception:
            pass
        pyperclip.copy(text)
        time.sleep(0.05)
        sistema.paste_keys(enter)
        if old:
            time.sleep(0.4)
            pyperclip.copy(old)


def prompt(p):
    teclas.released()
    paste(p["text"], p["enter"])


def read_audio(path):
    with sf.SoundFile(str(path)) as f:
        return array.array("h", bytes(f.buffer_read(dtype="int16")))


class Recorder:
    def __init__(self, ui):
        self.ui = ui
        self.chunks, self.stream = [], None
        self.writing, self.then_enter = 0, False       # textos a caminho; Enter pedido entretanto
        self.lock = threading.Lock()
        self.to_note = False           # esta gravação vai para as notas, não para o ecrã

    def heard(self, data, *_):
        raw = bytes(data)
        self.chunks.append(raw)
        some = array.array("h", raw)[::16] or [0]
        self.ui.level = (sum(v * v for v in some) / len(some)) ** 0.5 / 32768

    def start(self, to_note=False):
        if not modelos.ready(CFG["model"], CFG):      # sem chave ou sem modelo: mostra onde se escolhe, em vez de gravar para nada
            self.ui.ask("Models" if CFG["model"] else "Welcome")
            return
        modelos.warm(CFG)
        self.chunks, self.to_note = [], to_note
        try:
            sound()
            self.stream = sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", callback=self.heard)
            self.stream.start()
        except Exception as e:
            self.stream = None
            log("microfone falhou:", e)
            self.ui.set("error", 2)
            return
        self.ui.set("rec")
        beep(880)

    def stop(self, enter=False):
        s, self.stream = self.stream, None
        s.stop(); s.close()
        beep(600)
        audio, self.chunks = array.array("h", b"".join(self.chunks)), []
        self.ui.set("busy")
        self.writing += 1
        threading.Thread(target=self.finish, args=(audio, enter, self.to_note), daemon=True).start()

    def arrived(self):
        """O texto está pronto (ou falhou). Diz se entretanto pediram Enter."""
        with self.lock:
            self.writing -= 1
            asked, self.then_enter = self.then_enter, False
            return asked

    def finish(self, audio, enter=False, to_note=False):
        text = None
        try:
            text = self.transcribed(audio)
        finally:
            enter = self.arrived() or enter
        if text and to_note:
            self.ui.take_note(text)
            self.ui.set("saved", 1.8)
            self.ui.call()
        elif text:
            paste(snippet(text) or text + ("" if enter else " "), enter)

    def transcribed(self, audio):
        """Guarda o áudio e o texto. Devolve o texto, ou None se não há nada para escrever."""
        if len(audio) < RATE * 0.3:
            self.ui.set("idle")
            return
        x, gain = normalize(audio)
        day = RECS / time.strftime("%Y-%m-%d")
        day.mkdir(parents=True, exist_ok=True)
        name = time.strftime("%H-%M-%S") + ".flac"
        (day / name).write_bytes(to_flac(x))      # guardado antes de transcrever: nunca se perde
        log(f"{len(audio)/RATE:.1f}s áudio, ganho x{gain:.1f}")
        try:
            text = self.write_out(x)
        except Exception:
            self.note(day, name, painel.FAILED)
            self.ui.set("error", 3)
            beep(300, 250)
            return
        if not self.stream:          # pode já haver outra gravação a decorrer
            self.ui.set("idle")
        if text:
            self.note(day, name, text)
        return text

    def note(self, day, name, text):
        """Guarda o texto em .md (com o nome do áudio) e em .txt, para abrir no Bloco de Notas."""
        hour = name[:-5].replace("-", ":")
        with open(day / "text.md", "a", encoding="utf-8") as f:
            f.write(f"**{hour}** ({name})\n{text}\n\n")
        if text != painel.FAILED:
            with open(day / "text.txt", "a", encoding="utf-8") as f:
                f.write(f"{hour[:5]}\n{text}\n\n")
        self.ui.changed = True
        self.ui.call()

    def write_out(self, x):
        n, t = PART_S * RATE, time.time()
        text = " ".join(filter(None, (modelos.transcribe(to_flac(x[i:i + n]), CFG, log) for i in range(0, len(x), n)
                                      if len(x) - i > RATE * 0.3)))
        if len(x) > 3 * RATE:                             # frases curtas não medem nada
            modelos.SPEED[CFG["model"]] = (time.time() - t) * RATE / len(x)
        return text

    def retry(self, day, name):
        """Volta a tentar uma gravação que ficou por transcrever. Só a guarda no painel, não escreve em lado nenhum."""
        self.ui.set("busy")
        try:
            text = self.write_out(read_audio(day / name))
        except Exception:
            self.ui.set("error", 3)
            return
        self.ui.set("idle")
        self.note(day, name, text or "(silence)")

    def toggle(self, to_note=False):
        with self.lock:
            self.stop() if self.stream else self.start(to_note)

    def down(self):
        self.toggle()

    def up(self):
        with self.lock:
            if self.stream and CFG["talk_mode"] == "hold":
                self.stop()

    def enter(self):
        """Botão do Enter: a gravar, para e envia; com texto a caminho, envia quando ele chegar; senão é só um Enter."""
        with self.lock:
            if self.stream:
                return self.stop(enter=True)
            if self.writing:
                self.then_enter = True
                return
        with PASTING:
            sistema.enter()


def sound():
    """Meio segundo a carregar: faz-se logo a seguir a aparecer o botão, e não antes."""
    global sd
    import sounddevice as sd


def always(on=None):
    """Sem argumentos: diz se está ligado."""
    if not SPLIT:
        return sistema.autostart(on, pastas.command())
    if on is not None and on != WATCH.always():
        WATCH.flip()
    return WATCH.always()


def open_recordings():
    for p in (RECS, SCREEN):
        p.mkdir(parents=True, exist_ok=True)
    sistema.open_path(ROOT)


def save(name, value):
    CFG[name] = value
    pastas.write(FILE, json.dumps(CFG, indent=2, ensure_ascii=False))


def for_notes(text):
    """Uma nota falada fica em disco até a app das notas a recolher, esteja ela aberta ou não."""
    box = pastas.SETTINGS / "for-notes"
    box.mkdir(exist_ok=True)
    tmp = box / f"{time.time_ns()}.tmp"
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(tmp.with_suffix(".txt"))
    bandeja.say("notes", bandeja.NOTE)


def connect(ui, rec, run):
    """Liga o botão, a linha de ícones, o painel e, se for tudo uma só app, o bloco de notas."""
    p = ui.panel = painel.Panel(sys.modules[__name__], ui, rec, run)
    p.hotkeys = teclas.Keys(run, log)
    p.bind_keys()
    ui.on_click = lambda: run(rec.toggle)
    ui.on_right = open_recordings
    ui.opens, ui.on_opens = CFG["opens"], lambda v: save("opens", v)

    ui.icons = [(I("\uE950"), "Model", lambda: p.toggle("Model")),
                (I("\uE81C"), "Transcripts", lambda: p.toggle("Transcripts")),
                (I("\uE945"), "Prompts", lambda: p.toggle("Prompts")),
                ("folder", "Folder", open_recordings),
                (I("\uE713"), "Settings", lambda: p.toggle("Settings"))]
    if sistema.can_film():
        import ecra

        def filming(on, failed):
            ui.filming, ui.dock_open = on, False
            ui.icons[-1] = (I("\uE71A"), "Stop recording", film) if on else (I("\uE7F4"), "Record screen", film)
            ui.dirty = True
            ui.set("error", 3) if failed and ui.state == "idle" else ui.call()
        screen = ui.screen = ecra.Screen(SCREEN, filming, log)
        film = lambda: threading.Thread(target=screen.toggle, daemon=True).start()     # à parte: nunca faz a voz esperar
        ui.icons.append((I("\uE7F4"), "Record screen", film))
    ui.take_note = for_notes if SPLIT else None
    import notas
    ui.avoid = (ui.root.winfo_screenwidth() / ui.S - notas.TAB, notas.TOP, notas.TAB)     # o botão não fica por cima do autocolante
    ui.start()
    if not SPLIT:
        import bloco
        ui.talk = lambda: run(lambda: rec.toggle(to_note=True))
        ui.recording, ui.talking = (lambda: bool(rec.stream and rec.to_note)), (lambda: bool(rec.stream))
        bloco.connect(lambda: CFG, log, ui)


def tray(ui, rec, run, watch):
    """O ícone ao lado do relógio, e o que a app das notas precisa de saber."""
    jobs, told = queue.SimpleQueue(), [None]

    def state():
        now = (2 if rec.to_note else 1) if rec.stream else 0
        if now != told[0]:
            told[0] = now
            bandeja.say("notes", bandeja.STATE, now)
        while not jobs.empty():
            jobs.get()()
    ui.on_state = state

    def do(job):
        jobs.put(job)
        ui.call()

    def heard(what, _value):
        if what == bandeja.TALK:
            run(lambda: rec.toggle(to_note=True))
        elif what == bandeja.HELLO:
            told[0] = None
            ui.call()

    def leave():
        """O que se estava a dizer ainda é escrito, e só depois fecha."""
        watch.closing()
        rec.stream and rec.stop()
        end = time.time() + 20
        while rec.writing and time.time() < end:
            time.sleep(0.1)
        screen = getattr(ui, "screen", None)
        screen and screen.proc and screen.toggle()
        icon.close()
        do(ui.root.destroy)

    def menu():
        other = [] if sempre.running("notes") or "notes" not in sempre.APPS else [("Open Notes", False, lambda: sempre.launch("notes"))]
        return [("Transcripts", False, lambda: ui.panel.reveal("Transcripts")), ("Prompts", False, lambda: ui.panel.reveal("Prompts")), *other, None,
                ("Settings", False, lambda: ui.panel.reveal("Settings")), ("Always on", watch.always(), watch.flip), None,
                ("Close", False, lambda: threading.Thread(target=leave, daemon=True).start())]

    def chosen(act):
        def go():
            ui.last = sistema.behind(ui.own)                    # o menu ficou com o teclado: volta para a janela onde ele estava
            if ui.last:
                sistema.activate(ui.last)
            act and act()
        do(go)
    icon = bandeja.Tray("voice", sempre.NAMES["voice"], menu, chosen, heard, lambda e: log("erro no ícone:", repr(e)))
    ui.call()
    return icon


def main():
    pastas.SETTINGS.mkdir(parents=True, exist_ok=True)
    if not (sempre.only_one("voice") if SPLIT else sistema.only_one(f"voice-button-{zlib.crc32(str(pastas.HOME).encode())}", pastas.SETTINGS)):
        return
    sistema.prepare()
    trim_log()
    ui = botao.Button(POS)
    rec = Recorder(ui)
    events = queue.Queue()

    def worker():
        while True:
            try:
                events.get()()
            except Exception as e:
                log("erro:", e)
    threading.Thread(target=worker, daemon=True).start()
    connect(ui, rec, events.put)
    ours = set()
    if SPLIT:
        global WATCH
        WATCH = sempre.Watch("voice", log)
        ours.add(tray(ui, rec, events.put, WATCH).hwnd)
        if not (pastas.SETTINGS / "on-notes.json").exists():      # a primeira vez abre as duas
            sempre.launch("notes")
    events.put(sound)

    def button(b, down):
        """True: o clique é nosso e não chega à app por baixo."""
        if b == CFG["talk_button"]:
            events.put(rec.down if down else rec.up)
            return True
        if b == CFG["send_button"]:
            if down:
                events.put(rec.enter)
            return True
    sistema.listen(ui.root, button, lambda h: h in ours or ui.front(h), lambda e: log("erro no rato:", e))
    log("arrancou", pastas.VERSION)
    if not modelos.ready(CFG["model"], CFG):
        sistema.ask_permissions()
        ui.ask("Welcome")
    ui.root.mainloop()


if __name__ == "__main__":
    main()
