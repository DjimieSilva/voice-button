"""Notes: o autocolante amarelo, a folha e o quadro. No Windows é uma app à parte do botão de voz.
Speak pede à app de voz que grave; se ela não estiver aberta, grava-se aqui mesmo."""
import json, queue, threading, time

import bandeja, bloco, botao, pastas, sempre, sistema

DIR = pastas.SETTINGS
LOG = DIR / "log-notes.txt"
BOX = DIR / "for-notes"                           # notas faladas à espera: nenhuma se perde se esta app estiver fechada


def log(*a):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m %H:%M:%S ") + " ".join(map(str, a)) + "\n")


def config():
    try:
        return json.loads((DIR / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class Desk(botao.Button):
    """O que as notas usam do botão (janelas nossas, teclado, aviso entre fios), sem o botão."""
    def __init__(self):
        super().__init__(None)
        self.root.withdraw()
        self.jobs, self.remote, self.mic = queue.SimpleQueue(), 0, None
        self.root.bind("<<Wake>>", self.wake)

    def wake(self, e=None):
        while not self.jobs.empty():
            job = self.jobs.get()
            try:
                job()
            except Exception as err:
                log("erro:", repr(err))
        self.on_state and self.on_state()

    def do(self, job):
        """Corre no fio das janelas, a pedido de qualquer outro."""
        self.jobs.put(job)
        self.call()

    def set(self, state, secs=0):
        self.state = state
        self.call()

    def ask(self, _view):
        """Falta escolher o modelo, e isso faz-se na app de voz."""
        self.do(lambda: self.notes.pad.hint("Open Voice Button first and choose a model."))

    def recording(self):
        return self.remote == 2 or bool(self.mic and self.mic.stream)

    def talking(self):
        return self.remote > 0 or bool(self.mic and self.mic.stream)

    def talk(self):
        """Botão Speak."""
        if not (self.mic and self.mic.stream) and bandeja.say("voice", bandeja.TALK):
            return
        self.remote = 0
        threading.Thread(target=self.talk_here, daemon=True).start()

    def talk_here(self):
        try:
            if not self.mic:
                import ditado                      # só agora: a gravação pesa e quase nunca é precisa aqui
                self.mic = ditado.Recorder(self)
            self.mic.toggle(to_note=True)
        except Exception as e:
            log("não gravei:", repr(e))


def spoken():
    """As notas que a voz deixou, por ordem."""
    for f in sorted(BOX.glob("*.txt")) if BOX.is_dir() else ():
        try:
            yield f, f.read_text(encoding="utf-8")
        except OSError:
            pass


def main():
    DIR.mkdir(parents=True, exist_ok=True)
    if not sempre.only_one("notes"):
        return
    sistema.prepare()
    if LOG.exists() and LOG.stat().st_size > 200_000:
        LOG.write_bytes(LOG.read_bytes()[-100_000:])
    ui = Desk()
    ui.root.report_callback_exception = lambda *a: log("erro:", repr(a[1]))
    n, board = bloco.connect(config, log, ui)
    watch = sempre.Watch("notes", log)

    def collect():
        for f, text in list(spoken()):
            ui.take_note(text)
            f.unlink()

    def heard(what, value):
        if what == bandeja.STATE:
            ui.remote = value
            ui.call()
        elif what == bandeja.NOTE:
            ui.do(collect)

    def write():
        n.pad.open()
        n.pad.open_note(None, 0)
        n.wake()

    def tab():
        sempre.change("notes", tab=not shown())
        n.show(shown())
    shown = lambda: sempre.read("notes").get("tab", True)

    def leave():
        b = board()
        if b and b.win:
            b.close()
        if n.pad.win:
            n.pad.close()
        if b and b.win or n.pad.win:               # uma nota que não se conseguiu guardar: não fechar por cima dela
            return
        watch.closing()
        tray.close()
        ui.root.destroy()

    def menu():
        other = [] if sempre.running("voice") or "voice" not in sempre.APPS else [("Open Voice Button", False, lambda: sempre.launch("voice"))]
        return [("Write a note", False, write), ("Open the board", False, n.pad.board), *other, None,
                ("Settings", False, [("Show the yellow tab", shown(), tab), ("Open the notes folder", False, lambda: sistema.open_path(n.pad.book.folder))]),
                ("Always on", watch.always(), watch.flip), None, ("Close", False, leave)]

    def chosen(act):
        def go():
            ui.last = sistema.behind(ui.own)                  # o menu ficou com o teclado: volta para a janela onde ele estava
            if ui.last:
                sistema.activate(ui.last)
            act and act()
        ui.do(go)
    tray = bandeja.Tray("notes", sempre.NAMES["notes"], menu, chosen, heard, lambda e: log("erro no ícone:", repr(e)))
    sistema.listen(ui.root, None, lambda h: h == tray.hwnd or ui.front(h), lambda e: log("erro nas janelas:", repr(e)))
    n.show(shown())
    collect()
    ui.call()
    bandeja.say("voice", bandeja.HELLO)
    log("notas prontas")
    ui.root.mainloop()

