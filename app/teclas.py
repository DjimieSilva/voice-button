"""Teclas dos prompts: «ctrl+alt+1», «f8» ou, com dois toques, «ctrl+z z».
O sistema só avisa este ficheiro se algum prompt tiver tecla (ou enquanto se escolhe uma). Nada do que se escreve é guardado."""
import threading, time

import sistema
from sistema import CODE, ESC, MODS, NAMES, UP, WHICH

TWICE_S = 0.35                                    # tempo para o segundo toque
send = sistema.send


def parse(text):
    """«ctrl+z z» -> (("ctrl",), código do Z, True). None se não se percebe."""
    first, _, again = text.lower().partition(" ")
    *mods, key = first.split("+")
    code = next((c for c, n in NAMES.items() if n == key), None)
    if code is None or set(mods) - set(MODS) or again not in ("", key):
        return None
    return tuple(m for m in MODS if m in mods), code, bool(again)


def write(mods, code, twice):
    return "+".join([*mods, NAMES[code]]) + (" " + NAMES[code] if twice else "")


def label(text):
    return " ".join("+".join(p.capitalize() for p in part.split("+")) for part in text.split())


def problem(mods, code, twice):
    """Porque é que esta tecla não serve, ou None. Um toque só em Ctrl+C ou numa letra estragava o uso normal."""
    if code not in NAMES:
        return "Use a letter, a number or an F key"
    if NAMES[code][1:].isdigit():
        return "Alt+F4 closes windows. Pick another" if mods == ("alt",) and NAMES[code] == "f4" else None
    if not set(mods) - {"shift"}:
        return "Hold Ctrl or Alt as well"
    if len(mods) < 2 and not twice:
        return f"Tap {NAMES[code].upper()} twice, or add another key like Shift"


class Keys:
    def __init__(self, run, log=print):
        self.run, self.log = run, log
        self.binds, self.catch = {}, None         # catch: quem está à espera de uma tecla nova
        self.wait, self.timer = None, None        # primeiro toque, à espera do segundo
        self.eaten, self.down = set(), set()      # teclas que tapámos; Ctrl, Alt… mesmo carregados
        self.lock, self.ear = threading.RLock(), None

    def set(self, pairs):
        """pairs: [(tecla escrita, o que fazer)]"""
        with self.lock:
            self.binds = {got: fn for text, fn in pairs if (got := parse(text))}
        self.hook()

    def capture(self, fn):
        """A próxima combinação vai para fn(mods, código, dois toques), ou fn(None) com Esc. capture(None) desiste."""
        with self.lock:
            self.drop()
            self.catch = fn
        self.hook()

    # -- cada tecla. True: a app por baixo não a recebe
    def key(self, code, down, mods):
        with self.lock:
            if code in WHICH:
                (self.down.add if down else self.down.discard)(WHICH[code])
                if not down and self.wait:
                    self.once(released=True)
                return False
            if not down:
                got = code in self.eaten
                self.eaten.discard(code)
                return got
            if code in self.eaten:                # a mesma tecla, ainda carregada
                return True
            if self.catch and code == ESC:
                fn, self.catch = self.catch, None
                self.drop()
                self.run(lambda: fn(None))
                return self.eat(code, ())
            if mods is None:
                return False
            if self.wait == (mods, code):
                self.drop()
                self.hit(mods, code, True)
                return self.eat(code, mods)
            if self.wait:                         # veio outra tecla: devolve a primeira e depois esta, pela ordem
                self.once(then=code)
                return self.eat(code, mods)
            if self.catch or (mods, code, True) in self.binds:
                self.wait = mods, code
                self.timer = threading.Timer(TWICE_S, self.late, [self.wait])
                self.timer.daemon = True
                self.timer.start()
                return self.eat(code, mods)
            if (mods, code, False) in self.binds:
                self.hit(mods, code, False)
                return self.eat(code, mods)
            return False

    def eat(self, code, mods):
        self.eaten.add(code)
        sistema.quiet_mods(mods)
        return True

    def hit(self, mods, code, twice):
        if self.catch:
            fn = self.catch
            self.run(lambda: fn(mods, code, twice))
        elif fn := self.binds.get((mods, code, twice)):
            self.run(fn)

    def drop(self):
        if self.timer:
            self.timer.cancel()
        self.wait = self.timer = None

    def late(self, wait):
        with self.lock:
            if self.wait == wait:
                self.once()

    def once(self, released=False, then=None):
        """Só houve um toque: faz o que ele faria sem nós (o Ctrl+Z continua a desfazer)."""
        (mods, code), _ = self.wait, self.drop()
        if self.catch or (mods, code, False) in self.binds:
            return self.hit(mods, code, False)
        self.eaten.discard(code)                  # se continuar carregada, repete como sempre
        keys = [(CODE[m], 0) for m in mods] + [(code, 0), (code, UP)] + ([(then, 0), (then, UP)] if then else [])
        send(keys + ([(CODE[m], UP) for m in mods] if released else []))
        if not released and (gone := [m for m in mods if m not in self.down]):
            send([(CODE[m], UP) for m in gone])

    # -- ligação ao sistema, só quando é precisa
    def hook(self):
        need = bool(self.binds or self.catch)
        if need and not self.ear:
            self.down = set(sistema.held() or ())
            self.ear = sistema.KeyHook(self.key, lambda e: self.log("erro nas teclas:", e))
        elif not need and self.ear:
            self.ear.stop()
            self.ear = None


def released(limit=1.0):
    """Espera que se largue o Ctrl, o Alt e o resto: senão o texto colado saía como um atalho."""
    end = time.time() + limit
    while sistema.held() != () and time.time() < end:
        time.sleep(0.01)
    if left := sistema.held():
        send([(CODE[m], UP) for m in left])
