"""A folha que abre ao passar por cima do autocolante: três cartões (ideias, tarefas, notas rápidas) e, em baixo, o dia e a semana.
Só fica com o teclado enquanto se escreve; no resto do tempo, a janela onde se estava continua ativa.
É construída uma vez: ao fechar fica tapada, já pintada, e ao abrir só se refaz o que mudou."""
import time, tkinter as tk

from PIL import Image, ImageDraw

import agenda, notas, sistema
from colunas import Host, Lanes, Page, Strip
from notas import EDGE, INK, PAPER, RED, SOFT
from pecas import CARD, button, hush, margin
from sistema import UI, bold

HINT = "Write a note and press Enter"


class Pad(Host):
    W, H = 780, 460 + 150                            # 150 = a faixa da semana

    def __init__(self, b, book, inbox, record, board, cards, days):
        self.b, self.book, self.inbox, self.record, self.board, self.cards, self.days = b, book, inbox, record, board, cards, days
        self.px = lambda n: round(n * b.S)
        self.win, self.hwnd, self.typing, self.prev, self.recording, self.sig = None, 0, False, 0, False, None
        self.kept = self.paper = None                    # kept: a janela, aberta ou tapada; win: só enquanto está aberta
        self.turn, self.closing = 0, False               # turn: a animação em curso; closing: a fechar, ainda por arrumar

    # -- abrir e fechar
    def open(self):
        screen = self.b.root.winfo_screenwidth(), self.b.root.winfo_screenheight()
        if self.kept and screen != self.screen:              # mudou de ecrã: já não serve
            self.drop()
        self.screen = screen
        new = not self.kept
        if new:
            self.build(*screen)
        elif self.closing:                                   # reaberta a meio de fechar
            self.rest()
        self.win = self.kept
        self.refresh()
        self.show_recording(self.recording)
        if self.inbox.job and self.inbox.job.state == "thinking":
            self.job(self.inbox.job)
        if new:
            self.win.deiconify()
            self.win.update_idletasks(); self.lanes.draw()                    # pintar primeiro: senão come a animação
            self.win.after(30, lambda w=self.win: self.win is w and self.start(w, True))
        else:
            self.band.draw()
            self.win.update_idletasks()
            sistema.cloak(self.hwnd, False)
            self.start(self.win, True)

    def build(self, wide, high):
        px, b = self.px, self.b
        w = self.kept = tk.Toplevel(b.root, bg=PAPER)
        w.withdraw(); w.overrideredirect(True); w.attributes("-topmost", True); w.attributes("-alpha", 0.01)
        self.size = px(self.W), min(px(self.H), high - px(notas.TOP + 56))
        self.x, self.y = wide - px(notas.TAB) - self.size[0], px(notas.TOP)
        w.geometry(f"{self.size[0]}x{self.size[1]}+{self.x}+{self.y}")
        self.top = tk.Frame(w, bg=PAPER)
        self.top.pack(fill="x", padx=px(12), pady=px(8))
        self.band = agenda.Band(w, px, self.days)
        self.band.pack(side="bottom", fill="x", padx=px(13), pady=(0, px(10)))
        foot = tk.Frame(w, bg=PAPER)
        foot.pack(side="bottom", fill="x", padx=px(13), pady=px(8))
        self.strip = Strip(foot, px)
        self.strip.pack(fill="x")
        self.line = tk.Entry(foot, bg=CARD, fg=SOFT, insertbackground=INK, relief="flat", font=(UI, 12),
                             selectbackground=EDGE, selectforeground=INK, **margin(CARD, px))
        self.line.insert(0, HINT)
        self.line.pack(fill="x", pady=(px(4), 0))
        self.line.bind("<Button-1>", lambda e: self.type_line())
        self.line.bind("<Return>", lambda e: self.send_line())
        self.line.bind("<Escape>", lambda e: self.leave_line())
        self.lanes = Lanes(w, px, self.book, self.cards, self)
        self.lanes.frame.pack(fill="both", expand=True, padx=px(8))
        self.page = Page(w, px, self.book, self)
        w.bind("<MouseWheel>", lambda e: self.page.shown or self.lanes.wheel(e))
        self.header()
        w.update_idletasks()
        self.hwnd = sistema.frame(w, EDGE)                   # cantos redondos e contorno
        sistema.style(self.hwnd)
        b.own.add(self.hwnd)
        self.sig = None

    def rest(self):
        """Arruma a folha fechada como se fosse nova: é assim que volta a aparecer."""
        self.closing = False
        if self.picker:
            self.picker.destroy()
            self.picker = None
        self.lanes.rest()
        self.header()
        self.band.rest()

    def hide(self):
        """Fechada: tapa-a, já arrumada. Se ainda tem o teclado, ou se não a consegue tapar, destrói-a."""
        if sistema.foreground() == self.hwnd or not sistema.cloak(self.hwnd, True):
            self.drop()
        else:
            self.rest()
            self.kept.update_idletasks()

    def drop(self):
        self.b.own.discard(self.hwnd)
        self.kept.destroy()
        if self.paper:
            self.b.own.discard(self.paper.hwnd)
            self.paper.free()
        self.kept, self.paper, self.picker, self.closing, self.turn = None, None, None, False, 0

    def sheet(self, o):
        """Papel liso que cresce do autocolante (o = 0) até ao tamanho da folha (1). Sem nada dentro: não há o que repintar."""
        px, (W, H) = self.px, self.size
        if not self.paper:
            im = Image.new("RGBA", self.size)
            ImageDraw.Draw(im).rounded_rectangle((0, 0, W - 1, H - 1), px(8), fill=PAPER, outline=EDGE)
            self.paper = sistema.Layer(tk.Toplevel(self.b.root), W, H, self.x, self.y)
            self.paper.win.withdraw()
            self.paper.push(im)
            self.b.own.add(self.paper.hwnd)
        wide, high = round(px(10) + (W - px(10)) * o), round(px(notas.TAB) + (H - px(notas.TAB)) * o)
        self.paper.part(self.x + W - wide, self.y, wide, high, 0, H - high)

    def unfold(self, w, t0, opening):
        """O papel desdobra-se do autocolante e o conteúdo, já pintado, aparece por cima; a fechar, ao contrário."""
        if t0 != self.turn:                                  # fechou ou reabriu a meio
            return
        t = time.perf_counter() - t0
        grow, fade = (min(1, t / 0.2), max(0, min(1, (t - 0.12) / 0.12))) if opening else (max(0, 1 - max(0, t - 0.04) / 0.14), max(0, 1 - t / 0.07))
        self.sheet(1 - (1 - grow) ** 3 if opening else grow ** 2)
        w.attributes("-alpha", max(0.01, fade))
        if opening and t >= 0.24 or not opening and t >= 0.18:
            self.paper.win.withdraw()
            opening or self.hide()
        else:
            w.after(10, self.unfold, w, t0, opening)

    def start(self, w, opening):
        self.sheet(0 if opening else 1)
        w.update_idletasks()                              # cartões pintados antes de se verem
        self.paper.win.deiconify()
        w.lift()
        self.turn = time.perf_counter()
        self.unfold(w, self.turn, opening)

    def close(self):
        if not self.win or not self.page.back():         # por guardar: fica aberta
            return
        self.keep_line()
        self.keys(False)
        self.strip.clear()
        hush()
        w, self.win, self.closing = self.win, None, True
        self.start(w, False)

    def covers(self, x, y):
        return bool(self.win) and self.x <= x <= self.x + self.size[0] and self.y <= y <= self.y + self.size[1]

    def busy(self):
        """Não fechar: a arrastar, a gravar ou a escrever."""
        return bool(self.win) and bool(self.lanes.drag or self.recording or
                                       self.typing and sistema.foreground() in (self.hwnd, 0))

    def keys(self, on, widget=None):
        """Recebe o teclado enquanto se escreve e devolve-o à janela onde ele estava."""
        if on:
            if not self.typing:
                self.typing, self.prev = True, self.b.last
                self.b.own.discard(self.hwnd)
                sistema.style(self.hwnd, True)
            self.win.focus_force()
            widget.focus_force()
        elif self.typing:
            self.typing = False
            mine = sistema.foreground() == self.hwnd
            sistema.style(self.hwnd)
            if mine and sistema.exists(self.prev):
                sistema.activate(self.prev)
            self.b.own.add(self.hwnd)

    # -- faixa de cima
    def header(self):
        for c in self.top.winfo_children():
            c.destroy()
        px = self.px
        if self.lanes.picked is not None:
            self.said = tk.Label(self.top, bg=PAPER, fg=INK, font=bold(13))
            self.said.pack(side="left", padx=px(4))
            for s, fn, tip in (("Cancel", lambda: self.select(False), None), ("Delete", self.delete_picked, "Move them to the trash"),
                               ("Done", self.finish_picked, "Move them to Done"), ("All", self.pick_all, "Pick every note, or none")):
                button(self.top, s, fn, px, s == "Delete", tip=tip).pack(side="right", padx=px(2))
            self.picked()
            return
        tk.Label(self.top, text="Notes", bg=PAPER, fg=INK, font=bold(13)).pack(side="left", padx=px(4))
        button(self.top, "Board", self.to_board, px, True, tip="All your notes, the order and the trash").pack(side="right", padx=px(2))
        button(self.top, "Select", lambda: self.select(True), px, tip="Pick several notes at once").pack(side="right", padx=px(2))
        self.mic = button(self.top, "", self.record, px, tip=lambda: "Stop and save the note" if self.recording else "Talk, and it becomes a note")
        self.mic.pack(side="right", padx=px(2))
        self.show_recording(self.recording)

    def show_recording(self, on):
        self.recording = on
        if self.win and self.lanes.picked is None:
            self.mic.config(text="● Stop & save" if on else "Speak", fg=RED if on else INK)

    def to_board(self):
        self.close()
        if not self.win:
            self.board()

    def tab_clicked(self):
        """Clicar no autocolante: dentro de uma nota volta aos cartões."""
        if self.picker:
            self.picker.close()
        elif self.win and self.page.shown:
            self.page.back()

    # -- escolher
    def select(self, on):
        self.lanes.pick(on)
        self.header()

    def finish_picked(self):
        names = [p.name for p in self.lanes.chosen()]
        self.select(False)
        if names:
            self.book.move(names, len(self.book.store.names) - 1)
            self.changed()

    # -- pedidos dos cartões e da página
    def open_note(self, path=None, col=None):
        self.keep_line()
        if self.page.open(path, col):
            self.keys(True, self.page.text)

    def open_card(self, path):
        self.open_note(path)

    def show_note(self, path):
        """Do aviso para a nota. Fica aberta enquanto tiver o teclado."""
        if not self.win:
            self.open()
        if path.exists():
            self.open_note(path)
        self.b.notes.wake()

    def new(self, col):
        self.open_note(None, col)

    def closed(self):
        self.keys(False)
        self.changed()

    def clear(self, col):
        self.delete([c[2] for k, i in enumerate(self.cards) if i == col for c in self.lanes.cards[k]])

    def focus(self, widget):
        self.keys(True, widget)

    def clock_done(self):
        if self.page.shown:
            self.page.text.focus_set()
        else:
            self.keys(False)
        super().clock_done()

    def show_days(self):
        """Mudou um alarme."""
        if self.win:
            self.band.draw()

    def changed(self):
        self.sig = None
        self.refresh()

    def refresh(self):
        """Refaz os cartões só se algo mudou."""
        if not self.win or self.lanes.drag:
            return
        self.book.store.sync()
        files = self.book.files()
        sig = [(p.name, t) for p, t in files], list(self.book.store.where.items()), self.book.alarms.coming(), time.localtime()[:3]
        if sig != self.sig:
            self.sig = sig
            when = {p.name: (p, t) for p, t in files}
            self.lanes.fill([when[n] for n in self.book.store.order([p.name for p, _ in files])])

    # -- linha de escrever
    draft = ""

    def type_line(self):
        if self.line.get() == HINT and self.line.cget("fg") == SOFT:
            self.line.delete(0, "end")
            self.line.insert(0, self.draft)
            self.line.config(fg=INK)
        self.keys(True, self.line)

    def keep_line(self):
        """O que estava a meio fica guardado para a próxima vez."""
        if self.line.cget("fg") == INK:
            self.draft = self.line.get()
            self.line.delete(0, "end")
            self.line.insert(0, HINT)
            self.line.config(fg=SOFT)

    def leave_line(self):
        self.keep_line()
        self.win.focus_set()
        self.keys(False)

    def send_line(self):
        text = self.line.get().strip()
        if not text:
            return
        try:
            path = notas.save(self.book.folder, text)
        except OSError:
            self.strip.say("Couldn't save. Your text is still here.")
            return
        self.line.delete(0, "end")
        self.draft = ""
        self.sent(path)
        self.changed()
