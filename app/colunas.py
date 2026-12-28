"""Peças comuns à folha (folha.py) e ao quadro (quadro.py): colunas com cartões que se arrastam, a página de uma nota e a faixa de avisos."""
import time, tkinter as tk

import pyperclip

import avisos, camada, notas, sistema
from notas import EDGE, INK, OVER, PAPER, RED, SOFT, title
from pecas import CARD, LIT, PALE, about, button, explain, hush, margin, mark
from sistema import ICONS, UI, I, bold

BIN = I("\uE74D")


class Strip(tk.Frame):
    """Uma linha de aviso com botões, que desaparece sozinha."""
    def __init__(self, parent, px):
        super().__init__(parent, bg=PAPER)
        self.px, self.timer, self.brief = px, None, False

    def say(self, text, buttons=(), secs=8, brief=False):
        """brief: sai também assim que se carrega noutra nota."""
        self.clear()
        self.brief = brief
        for s, fn, on in reversed(buttons):
            button(self, s, fn, self.px, on, 10).pack(side="right", padx=self.px(2))
        tk.Label(self, text=text, bg=PAPER, fg=INK, font=(UI, 10), anchor="w").pack(side="left", padx=self.px(4))
        self.timer = self.after(secs * 1000, self.clear)

    def clear(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        self.brief = False
        for c in self.winfo_children():
            c.destroy()
        self.config(height=1)

    def job(self, job, inbox, names):
        """«Ideia ou tarefa?»: responde ele ou a IA, o que vier primeiro."""
        col = inbox.book.store.get(job.path.name)
        thinking = job.state == "thinking"
        text = "Idea or to do?  Tidying…" if thinking else "Tidied" if job.state == "tidied" else "Saved"
        marked = not thinking or job.chosen
        does = [(names[i], lambda i=i: inbox.choose(job, i), marked and i == col) for i in (1, 2, 0) if i < len(names)]
        if job.state == "tidied":
            does.append(("Undo", lambda: inbox.undo(job), False))
        self.say(text, does, 12 if thinking else 8)


class Host:
    """O que a folha e o quadro fazem igual com os pedidos dos cartões e da página.
    Quem herda tem win, px, book, inbox, lanes, strip, said (o texto da contagem), select(), changed(), refresh() e focus(campo)."""
    picker = None

    def picked(self):
        n = len(self.lanes.chosen())
        self.said.config(text=f"{n} selected" if n else "Click the notes you want")

    def pick_all(self):
        self.lanes.pick_all()
        self.picked()

    def delete_picked(self):
        paths = self.lanes.chosen()
        self.select(False)
        self.delete(paths)

    def delete(self, paths):
        done = self.book.trash(paths)
        if done:
            one = len(done) == 1
            self.strip.say(f"“{title(done[0][1])[:40]}” is in the trash" if one else f"{len(done)} notes are in the trash",
                           [("Undo", lambda: (self.book.restore(done), self.strip.clear(), self.changed()), True)], 5 if one else 15, True)
        self.changed()

    def clock(self, path):
        """O relógio de uma nota: só pede o teclado se ele quiser escrever a hora."""
        if not self.picker:
            self.picker = avisos.Picker(self.win, self.px, self.book.alarms, path, self.focus, self.clock_done)

    def clock_done(self):
        self.picker = None
        self.changed()

    def sent(self, path, col=None):
        self.inbox.sent(path, col)

    def hint(self, text):
        self.strip.say(text)

    def job(self, job):
        if self.win:
            self.strip.job(job, self.inbox, self.book.store.names)
            self.refresh()


class Lanes:
    """Colunas de cartões. host: open_card(ficheiro), new(coluna), changed(), hint(texto), clock(ficheiro), delete(ficheiros), strip e, se houver, clear(coluna)."""
    def __init__(self, parent, px, book, shown, host, big=False):
        self.px, self.book, self.shown, self.host, self.big = px, book, shown, host, big
        self.hot, self.gone = None, (0, 0, 0)                             # hot: ícone debaixo do rato; gone: hora e sítio do último clique que apagou
        self.manual, self.picked, self.drag, self.lit = True, None, None, None      # picked: conjunto de nomes, ao escolher
        self.rows, self.cols, self.cards, self.tools, self.wait, self.drawn = [], [], [], [], None, 0      # drawn: largura já desenhada
        self.frame = tk.Frame(parent, bg=PAPER)
        self.frame.rowconfigure(0, weight=1)
        for k, i in enumerate(shown):
            self.frame.columnconfigure(k, weight=1, uniform="col")
            f = tk.Frame(self.frame, bg=PALE)
            f.grid(row=0, column=k, sticky="nsew", padx=px(5))
            h = tk.Frame(f, bg=PALE)
            h.pack(fill="x", padx=px(6), pady=px(6))
            tk.Label(h, text=book.store.names[i], bg=PALE, fg=INK, font=bold(12)).pack(side="left", padx=px(4))
            count = tk.Label(h, bg=PALE, fg=SOFT, font=(UI, 10))
            count.pack(side="left")
            tools = [button(h, "+", lambda i=i: host.new(i), px, tip="New note here")]
            if hasattr(host, "clear"):
                tools.append(self.clearer(h, i, k))
            for b in tools:                                               # só aparecem com o rato na coluna
                b.config(fg=PALE)
                b.pack(side="right")
            f.bind("<Enter>", lambda e, t=tools: [b.config(fg=INK) for b in t])
            f.bind("<Leave>", lambda e, f=f, t=tools: camada.inside(f) or self.hide(t))
            cv = tk.Canvas(f, bg=PALE, highlightthickness=0, yscrollincrement=px(24), width=10)
            cv.pack(fill="both", expand=True, padx=px(6), pady=(0, px(6)))
            cv.bind("<Configure>", lambda e: e.width != self.drawn and self.later())
            cv.bind("<Button-1>", lambda e, k=k: self.press(e, k))
            cv.bind("<B1-Motion>", self.move)
            cv.bind("<ButtonRelease-1>", self.drop)
            cv.bind("<Motion>", lambda e, k=k: self.light(k, e.y, e.x))
            cv.bind("<Leave>", lambda e: self.light(None, 0))
            self.cols.append((f, count, cv))
            self.tools += tools
            self.cards.append([])

    def clearer(self, h, i, k):
        """Limpar a coluna: o segundo clique confirma."""
        def go():
            n = len(self.cards[k])
            if b.sure:
                self.hide([b]); self.host.clear(i)
            elif n:
                b.sure = True
                b.config(text=f"Clear all {n}?", fg=RED)
        b = button(h, "Clear", go, self.px, size=10, tip="Move all of these to the trash")
        b.sure = False
        return b

    def hide(self, tools):
        for b in tools:
            b.config(fg=PALE)
            if getattr(b, "sure", False):
                b.sure = False
                b.config(text="Clear")

    def rest(self):
        """Como acabada de abrir: no topo, sem nada escolhido nem aceso."""
        if self.picked is not None:
            self.pick(False)
        self.light(None, 0)
        self.hide(self.tools)
        for _, _, cv in self.cols:
            cv.yview_moveto(0)

    def later(self):
        if self.wait:
            self.frame.after_cancel(self.wait)
        self.wait = self.frame.after(30, self.draw)

    def tall(self, cv):
        return int(float((cv.cget("scrollregion") or "0 0 0 1").split()[3]))

    def wheel(self, e):
        for f, _, cv in self.cols:
            if f.winfo_rootx() <= e.x_root < f.winfo_rootx() + f.winfo_width() and self.tall(cv) > cv.winfo_height():
                cv.yview_scroll(-2 if e.delta > 0 else 2, "units")

    # -- desenho
    def fill(self, rows):
        """rows: [(ficheiro, hora)], já filtradas e pela ordem em que se mostram."""
        self.rows = rows
        self.draw()

    def draw(self):
        if self.wait:
            self.frame.after_cancel(self.wait)
            self.wait = None
        if self.drag or self.cols[0][2].winfo_width() < 50:            # ainda sem tamanho: o <Configure> volta a chamar
            return
        self.lit, self.hot, self.drawn = None, None, self.cols[0][2].winfo_width()
        for c in self.cols:
            hush(c[2])
        for k, (_, count, cv) in enumerate(self.cols):
            at, y, self.cards[k] = cv.canvasy(0), 0, []
            cv.delete("all")
            mine = [r for r in self.rows if self.book.store.get(r[0].name) == self.shown[k]]
            count.config(text=len(mine) or "")
            for n, (p, when) in enumerate(mine, 1):
                y = self.card(cv, k, y, n, p, when)
            cv.config(scrollregion=(0, 0, 0, max(1, y)))
            cv.yview_moveto(at / max(1, y))

    def card(self, cv, k, y, n, p, when):
        """Um cartão a partir de y; devolve onde começa o seguinte. Tudo na mesma tela: uma janela por cartão era lento."""
        px, wide, left = self.px, cv.winfo_width() - 1, self.px(8)
        back = cv.create_rectangle(0, y, wide, y, fill=CARD, outline=EDGE)
        if self.picked is not None:
            on = p.name in self.picked
            cv.create_text(left, y + px(10), text=I("\uE73A") if on else I("\uE739"), anchor="nw", fill=INK if on else SOFT, font=(ICONS, 12))
            left += px(24)
        t = cv.create_text(left, y + px(7), text=title(p), anchor="nw", fill=INK, font=(UI, 12 if self.big else 11),
                           width=max(40, wide - left - px(30)))
        end = cv.bbox(t)[3]
        at = self.book.alarms.at(p.name)                                  # o relógio: sempre à vista se estiver marcado
        bin_ = cv.create_text(wide - px(8), y + px(27), text=BIN, anchor="ne", fill=SOFT, font=(ICONS, 11), state="hidden")
        bell = cv.create_text(wide - px(8), y + px(7), text=avisos.CLOCK, anchor="ne", fill=INK if at else SOFT, font=(ICONS, 11),
                              state="normal" if at else "hidden")
        if at:
            s = cv.create_text(left, end + px(1), text=avisos.when(at), anchor="nw", fill=SOFT, font=bold(9))
            end = cv.bbox(s)[3]
        if self.big:
            lt = time.localtime(when)
            day = time.strftime("Today %H:%M" if lt[:3] == time.localtime()[:3] else "%d/%m/%Y", lt)
            s = cv.create_text(left, end + px(2), text=f"{n}  ·  {day}" if self.manual else day, anchor="nw", fill=SOFT, font=(UI, 9))
            end = cv.bbox(s)[3]
        end = max(end + px(7), y + px(46))                                # cabem sempre o relógio e, por baixo, o lixo
        cv.coords(back, 0, y, wide, end)
        self.cards[k].append((y, end, p, back, None if at or self.picked is not None else bell, None if self.picked is not None else bin_))
        return end + px(6)

    def icon(self, k, card, x, y):
        """O ícone do cartão neste ponto: "clock", "bin" ou None. y já conta com o deslocamento."""
        if self.picked is None and x > self.cols[k][2].winfo_width() - self.px(30) and y < card[0] + self.px(46):
            return "clock" if y < card[0] + self.px(24) else "bin"

    def light(self, k, y, x=0):
        """Cartão debaixo do rato mais claro, com o relógio e o lixo à vista e explicados."""
        self.light_card(k, y)
        at = next((c for c in self.cards[k] if self.lit and c[3] == self.lit[1]), None) if k is not None and self.lit else None
        cv = at and self.cols[k][2]
        name = at and self.icon(k, at, x, cv.canvasy(y))
        hot = name and (cv, at[5], name)
        if hot == self.hot:
            return
        if self.hot:
            hush(self.hot[0])
            self.hot[0].itemconfig(self.hot[1], fill=SOFT)
        self.hot = hot
        if hot:
            if name == "bin":
                cv.itemconfig(at[5], fill=RED)
            top = at[0] - cv.canvasy(0) + self.px(7 if name == "clock" else 27)
            explain(cv, "Move to trash" if name == "bin" else "Timer or alarm", (cv.winfo_width() - self.px(15), top, self.px(16)))

    def light_card(self, k, y):
        hit = None
        if k is not None and not self.drag:
            cv = self.cols[k][2]
            hit = next(((cv, c[3], [i for i in c[4:6] if i]) for c in self.cards[k] if c[0] <= cv.canvasy(y) <= c[1]), None)
        if hit != self.lit:
            if self.lit:
                self.lit[0].itemconfig(self.lit[1], fill=CARD)
                for i in self.lit[2]:
                    self.lit[0].itemconfig(i, state="hidden")
            if hit:
                hit[0].itemconfig(hit[1], fill=LIT)
                for i in hit[2]:
                    hit[0].itemconfig(i, state="normal")
            self.lit = hit

    # -- escolher várias
    def pick(self, on):
        self.picked = set() if on else None
        self.draw()

    def chosen(self):
        return [c[2] for lane in self.cards for c in lane if c[2].name in (self.picked or ())]

    def pick_all(self):
        every = {c[2].name for lane in self.cards for c in lane}
        self.picked = set() if self.picked == every else every
        self.draw()

    # -- arrastar
    def press(self, e, k):
        cv = self.cols[k][2]
        y = cv.canvasy(e.y)
        if time.time() - self.gone[0] < 0.5 and abs(e.x_root - self.gone[1]) + abs(e.y_root - self.gone[2]) < 8:  # um duplo clique não leva também a nota de baixo, nem tira o Undo
            self.drag = None
            return
        hit = next((c for c in self.cards[k] if c[0] <= y <= c[1]), None)
        hush()
        if hit and self.host.strip.brief:
            self.host.strip.clear()
        self.drag = hit and {"p": hit[2], "x": e.x_root, "y": e.y_root, "ghost": None, "to": None, "icon": self.icon(k, hit, e.x, y)}

    def names(self, p):
        """O que vai no arrasto: o cartão, ou todos os escolhidos se ele for um deles."""
        many = [q.name for q in self.chosen()]
        return many if p.name in many else [p.name]

    def move(self, e):
        d = self.drag
        if not d or (not d["ghost"] and abs(e.x_root - d["x"]) + abs(e.y_root - d["y"]) < 8):
            return
        win = self.frame.winfo_toplevel()
        if not d["ghost"]:
            n = len(self.names(d["p"]))
            d["ghost"] = tk.Label(win, text=title(d["p"]) if n == 1 else f"{n} notes", bg=OVER, fg=INK, font=(UI, 11),
                                  padx=self.px(10), pady=self.px(6))
        d["ghost"].place(x=e.x_root - win.winfo_rootx() + 8, y=e.y_root - win.winfo_rooty() + 8)
        d["ghost"].lift()
        self.aim(e.x_root, e.y_root)

    def aim(self, x, y):
        """Onde cai: a coluna debaixo do rato e a linha entre dois cartões."""
        d, moving = self.drag, self.names(self.drag["p"])
        d["to"] = None
        for k, (f, _, cv) in enumerate(self.cols):
            cv.delete("line")
            here = f.winfo_rootx() <= x < f.winfo_rootx() + f.winfo_width()
            f.config(bg=EDGE if here else PALE)
            if not here:
                continue
            at = y - cv.winfo_rooty()
            if self.tall(cv) > cv.winfo_height() and not self.px(24) < at < cv.winfo_height() - self.px(24):
                cv.yview_scroll(-1 if at <= self.px(24) else 1, "units")
            at = cv.canvasy(at)
            rest = [c for c in self.cards[k] if c[2].name not in moving]
            n = next((n for n, c in enumerate(rest) if at < (c[0] + c[1]) / 2), len(rest))
            d["to"] = (k, rest[n][2].name if n < len(rest) else None, rest[n - 1][2].name if n else None)
            if self.manual:
                line = rest[n][0] - self.px(3) if n < len(rest) else rest[-1][1] + self.px(3) if rest else self.px(2)
                cv.create_line(0, max(1, line), cv.winfo_width(), max(1, line), fill=INK, width=self.px(2), tags="line")

    def drop(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        if not d["ghost"]:
            if d["icon"] == "clock":
                self.host.clock(d["p"])
            elif d["icon"] == "bin":
                self.gone = time.time(), d["x"], d["y"]
                self.host.delete([d["p"]])
            elif self.picked is None:
                self.host.open_card(d["p"])
            else:
                self.picked ^= {d["p"].name}
                self.draw()
                self.host.picked()
            return
        d["ghost"].destroy()
        for f, _, _ in self.cols:
            f.config(bg=PALE)
        if d["to"]:
            (k, before, after), names = d["to"], self.names(d["p"])
            if self.manual:
                self.book.move(names, self.shown[k], before, after)
            elif any(self.book.store.get(n) != self.shown[k] for n in names):
                self.book.recolumn(names, self.shown[k])
            else:
                self.host.hint("Click Priority to change the order")
        self.host.changed()


class Page:
    """Uma nota em página inteira, sempre pronta a escrever. Guarda sozinha.
    Voltar: faixa de cima, tecla Tab, Esc, Ctrl+Enter ou o autocolante. host: closed(), sent(ficheiro, coluna), delete(ficheiros), clock(ficheiro)."""
    def __init__(self, parent, px, book, host):
        self.px, self.book, self.host = px, book, host
        self.path, self.text0, self.title0, self.col, self.timer, self.shown = None, "", "", None, None, False
        f = self.frame = tk.Frame(parent, bg=PAPER)
        top = tk.Frame(f, bg=PAPER, cursor="hand2")
        top.pack(fill="x", padx=px(8), pady=px(6))
        for s, fn, tip in ((BIN, self.delete, "Move to trash"), (I("\uE8A7"), self.outside, "Open the file"),
                           (I("\uE8C8"), self.copy, "Copy the text"), (avisos.CLOCK, self.clock, "Timer or alarm")):
            button(top, s, fn, px, icon=True, tip=tip).pack(side="right")
        back = [top, tk.Label(top, text=I("\uE72B"), bg=PAPER, fg=INK, font=(ICONS, 11), padx=px(8), pady=px(6)),
                tk.Label(top, text="Back", bg=PAPER, fg=INK, font=(UI, 11), anchor="w")]
        back[1].pack(side="left"); back[2].pack(side="left", fill="x", expand=True)
        self.head = back[2]
        about(back[1], "Save and go back")
        for w in back:
            w.bind("<ButtonRelease-1>", lambda e: self.back())
        foot = tk.Frame(f, bg=PAPER)
        foot.pack(side="bottom", fill="x", padx=px(8), pady=px(8))
        look = dict(bg=PALE, fg=INK, insertbackground=INK, relief="flat", bd=0, selectbackground=EDGE, selectforeground=INK)
        self.name = tk.Entry(f, font=bold(14), **look, **margin(PALE, px))
        self.text = tk.Text(f, wrap="word", undo=True, padx=px(12), pady=px(8), font=(UI, 12), spacing2=px(3), **look)
        self.chips = [button(foot, n, lambda i=i: self.put(i), px, size=10,
                             tip=lambda i=i, n=n: f"This note is in {n}" if i == self.col else f"Move this note to {n}") for i, n in enumerate(book.store.names)]
        for b in self.chips:
            b.pack(side="left", padx=px(2))
        tk.Label(foot, text="Saves by itself", bg=PAPER, fg=SOFT, font=(UI, 9)).pack(side="right", padx=px(4))
        self.text.pack(side="bottom", fill="both", expand=True, padx=px(12))
        for w in (self.name, self.text):
            for k in ("<Tab>", "<Escape>", "<Control-Return>"):
                w.bind(k, lambda e: (self.back(), "break")[1])
            w.bind("<KeyRelease>", lambda e: self.later())
        self.name.bind("<Return>", lambda e: self.text.focus_set())

    def open(self, path=None, col=None):
        """Sem ficheiro: nota nova. col: a coluna onde nasce."""
        text = ""
        if path:
            try:
                text = path.read_text(encoding="utf-8").strip()
            except UnicodeDecodeError:                   # não é texto nosso: abre onde não se estraga
                sistema.open_path(path)
                return False
            except OSError:
                return False
        self.path, self.text0, self.col = path, text, col
        self.title0 = title(path) if path else ""
        self.name.delete(0, "end"); self.name.insert(0, self.title0)
        self.text.delete("1.0", "end"); self.text.insert("1.0", text); self.text.edit_reset()
        if path:
            self.name.pack(fill="x", padx=self.px(12), pady=(0, self.px(6)), before=self.text)
        else:
            self.name.pack_forget()
        self.head.config(text="Back")
        self.col = self.book.store.get(path.name) if path else col
        self.show_col(self.col)
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        self.shown = True
        return True

    def show_col(self, on):
        for i, b in enumerate(self.chips):
            mark(b, i == on)

    def put(self, col):
        if self.path:
            self.book.move([self.path.name], col)
        self.col = col
        self.show_col(col)

    def later(self):
        if self.timer:
            self.frame.after_cancel(self.timer)
        self.timer = self.frame.after(900, self.save)

    def save(self):
        """Grava uma nota que já existe. Se o ficheiro mudou por fora, o que a pessoa escreveu fica numa cópia: nada se perde."""
        if self.timer:
            self.frame.after_cancel(self.timer)
            self.timer = None
        text = self.text.get("1.0", "end").strip()
        if not self.path or text == self.text0 or not text:
            return True
        try:
            try:
                there = self.path.read_text(encoding="utf-8").strip()
            except FileNotFoundError:
                there = None
            if there != self.text0:
                col = self.book.store.get(self.path.name)
                self.path = notas.free(self.path.with_name(self.path.stem + " (edited).md"))
                notas.write(self.path, text)
                self.book.move([self.path.name], col)
            else:
                notas.write(self.path, text)
        except OSError:
            self.head.config(text="Couldn't save. Copy your text before closing.")
            return False
        self.text0 = text
        return True

    def back(self):
        """Guarda e fecha a página. Devolve False se não conseguiu guardar."""
        if not self.shown:
            return True
        if not self.save():
            return False
        text, sent = self.text.get("1.0", "end").strip(), None
        try:
            if self.path and self.name.get().strip() != self.title0:
                self.path = self.book.rename(self.path, self.name.get())
            elif not self.path and text:
                sent = notas.save(self.book.folder, text)
        except OSError:
            self.head.config(text="Couldn't save. Copy your text before closing.")
            return False
        self.hide()
        if sent:
            self.host.sent(sent, self.col)
        self.host.closed()
        return True

    def hide(self):
        if self.timer:
            self.frame.after_cancel(self.timer)
            self.timer = None
        hush()
        self.shown, self.path = False, None
        self.frame.place_forget()

    def clock(self):
        if self.path and self.save():
            self.host.clock(self.path)

    def copy(self):
        pyperclip.copy(self.text.get("1.0", "end").strip())
        self.head.config(text="Copied")

    def outside(self):
        if self.path and self.save():
            sistema.open_path(self.path)

    def delete(self):
        path = self.path
        if path and not self.save():
            return
        self.hide()
        if path:
            self.host.delete([path])
        self.host.closed()
