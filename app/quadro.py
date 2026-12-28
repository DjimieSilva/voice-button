"""O quadro: todas as colunas, para organizar. «Priority» é a ordem que se arrasta e fica sempre guardada;
as outras ordens e os filtros são só uma vista: clicar em Priority volta ao que estava."""
import re, time, tkinter as tk

import arrumar, sistema
from arrumar import fold
from colunas import Host, Lanes, Page, Strip
from notas import EDGE, INK, OVER, PAPER, SOFT, title
from pecas import CARD, PALE, button, hush, margin, mark
from sistema import ICONS, UI, I, bold

SORTS = {"Priority": "Your own order. Drag to change it", "Newest": "Last changed first", "Oldest": "First changed first", "A–Z": "By name"}
TIMES = [("Any time", 0), ("Today", 1), ("Last 7 days", 7), ("Last 30 days", 30)]


def about(name, text):
    """A nota fala desta pessoa ou cliente? Vale o nome todo, a primeira palavra ou o que está entre brackets."""
    full, _, extra = name.partition("(")
    keys = [full.strip(), full.split()[0] if len(full.split()[0]) > 3 else "", extra.strip(" )")]
    return any(k and re.search(r"(?<!\w)" + re.escape(fold(k)) + r"(?!\w)", text) for k in keys)


class Bin:
    """O lixo: as notas apagadas, a última primeiro, cada uma com Restore. Aqui nada se apaga de vez."""
    def __init__(self, parent, px, book, host):
        self.px, self.book, self.host, self.shown, self.spots = px, book, host, False, []
        f = self.frame = tk.Frame(parent, bg=PAPER)
        top = tk.Frame(f, bg=PAPER)
        top.pack(fill="x", padx=px(14), pady=px(8))
        button(top, I("\uE72B"), self.close, px, icon=True, tip="Back to the board").pack(side="left")
        tk.Label(top, text="Trash", bg=PAPER, fg=INK, font=bold(13)).pack(side="left", padx=px(4))
        self.said = tk.Label(top, bg=PAPER, fg=SOFT, font=(UI, 10))
        self.said.pack(side="left", padx=px(8))
        cv = self.cv = tk.Canvas(f, bg=PAPER, highlightthickness=0, yscrollincrement=px(24), takefocus=1)
        cv.pack(fill="both", expand=True, padx=px(18), pady=(0, px(10)))
        cv.bind("<Configure>", lambda e: self.shown and self.draw())
        cv.bind("<ButtonRelease-1>", self.click)
        cv.bind("<Motion>", lambda e: cv.config(cursor="hand2" if self.at(e) else ""))
        cv.bind("<Escape>", lambda e: self.close())

    def open(self):
        self.host.strip.clear()
        self.shown = True
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        self.frame.update_idletasks()
        self.draw()
        self.cv.yview_moveto(0)
        self.cv.focus_set()

    def close(self):
        hush()
        self.shown = False
        self.frame.place_forget()
        self.host.changed()

    def draw(self):
        cv, px, wide, y = self.cv, self.px, self.cv.winfo_width() - 1, 0
        rows, self.spots = self.book.binned(), []
        cv.delete("all")
        self.said.config(text="Nothing is deleted for good here" if rows else "Empty")
        for p, when in rows:
            back = cv.create_rectangle(0, y, wide, y, fill=CARD, outline=EDGE)
            t = cv.create_text(px(12), y + px(8), text=title(p), anchor="nw", fill=INK, font=(UI, 12), width=max(40, wide - px(130)))
            day = time.strftime("  ·  deleted %d/%m %H:%M", time.localtime(when)) if when else ""
            s = cv.create_text(px(12), cv.bbox(t)[3] + px(2), text=self.book.store.names[self.book.store.get(p.name)] + day, anchor="nw", fill=SOFT, font=(UI, 9))
            end = cv.bbox(s)[3] + px(8)
            cv.coords(back, 0, y, wide, end)
            cv.create_rectangle(wide - px(98), (y + end) / 2 - px(14), wide - px(12), (y + end) / 2 + px(14), fill=OVER, outline="")
            cv.create_text(wide - px(55), (y + end) / 2, text="Restore", fill=INK, font=(UI, 10))
            self.spots.append((y, end, p))
            y = end + px(6)
        cv.config(scrollregion=(0, 0, 0, max(1, y)))

    def at(self, e):
        y = self.cv.canvasy(e.y)
        return next((p for a, b, p in self.spots if a <= y <= b), None) if e.x > self.cv.winfo_width() - self.px(100) else None

    def click(self, e):
        if p := self.at(e):
            try:
                self.book.bring_back(p)
            except OSError:                                               # já lá não está
                pass
            self.draw()

    def wheel(self, e):
        if self.spots and self.spots[-1][1] > self.cv.winfo_height():
            self.cv.yview_scroll(-2 if e.delta > 0 else 2, "units")


class Board(Host):
    W, H = 1120, 660

    def __init__(self, b, book, inbox):
        self.b, self.book, self.inbox = b, book, inbox
        self.px = lambda n: round(n * b.S)
        self.win, self.sig, self.wait = None, None, None

    def open(self):
        if self.win:
            self.front()
            return
        px = self.px
        w = self.win = tk.Toplevel(self.b.root, bg=PAPER)
        w.withdraw(); w.title("Notes"); w.minsize(px(860), px(380))
        W, H = min(px(self.W), w.winfo_screenwidth() - px(40)), min(px(self.H), w.winfo_screenheight() - px(100))
        w.geometry(f"{W}x{H}+{(w.winfo_screenwidth() - W) // 2}+{max(0, (w.winfo_screenheight() - H) // 2 - px(20))}")
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.sort, self.who, self.days = "Priority", None, 0
        top = tk.Frame(w, bg=PAPER)
        top.pack(fill="x", padx=px(14), pady=(px(10), px(4)))
        self.sorts = {s: button(top, s, lambda s=s: self.set_sort(s), px, tip=tip) for s, tip in SORTS.items()}
        for b in self.sorts.values():
            b.pack(side="left", padx=px(1))
        self.who_b = button(top, "", self.who_menu, px, tip="Only notes about one person")
        self.who_b.pack(side="left", padx=(px(18), px(1)))
        self.time_b = button(top, "", self.time_menu, px, tip="Only recent notes")
        self.time_b.pack(side="left", padx=px(1))
        self.query = tk.StringVar(w)
        self.search = tk.Entry(top, textvariable=self.query, bg=PALE, fg=INK, insertbackground=INK, relief="flat",
                               font=(UI, 12), width=20, selectbackground=EDGE, selectforeground=INK, **margin(PALE, px))
        self.search.pack(side="right")
        self.search.bind("<Escape>", lambda e: self.query.set(""))
        tk.Label(top, text=I("\uE721"), bg=PAPER, fg=SOFT, font=(ICONS, 11)).pack(side="right", padx=px(8))
        self.query.trace_add("write", lambda *a: self.later())
        self.tools = tk.Frame(w, bg=PAPER)
        self.tools.pack(fill="x", padx=px(14), pady=(0, px(6)))
        self.strip = Strip(w, px)
        self.strip.pack(side="bottom", fill="x", padx=px(14), pady=px(6))
        self.lanes = Lanes(w, px, self.book, range(len(self.book.store.names)), self, big=True)
        self.lanes.frame.pack(fill="both", expand=True, padx=px(8))
        self.page = Page(w, px, self.book, self)
        self.bin = Bin(w, px, self.book, self)
        w.bind("<MouseWheel>", lambda e: self.page.shown or (self.bin if self.bin.shown else self.lanes).wheel(e))
        self.toolbar()
        w.update_idletasks()
        hwnd = sistema.frame(w, EDGE, PAPER, INK)        # barra do título amarela
        self.fill()
        sistema.cloak(hwnd, True)                                      # pinta-se tapado: sem clarão branco nem colunas vazias
        w.deiconify()
        w.update_idletasks(); self.lanes.draw()
        w.after(30, lambda: self.win is w and self.show(hwnd))

    def show(self, hwnd):
        self.win.update_idletasks()
        sistema.cloak(hwnd, False)
        self.front()
        self.win.bind("<FocusIn>", lambda e: e.widget is self.win and self.refresh())

    def front(self):
        """Para a frente das outras janelas, sem lá ficar presa."""
        w = self.win
        w.deiconify()
        w.attributes("-topmost", True); w.update_idletasks(); w.attributes("-topmost", False)
        (self.page.text if self.page.shown else self.search).focus_force()

    def close(self):
        if not self.page.back():
            return
        for t in (self.wait, self.lanes.wait):
            if t:
                self.win.after_cancel(t)
        self.strip.clear()
        hush()
        w, self.win, self.wait, self.sig, self.picker = self.win, None, None, None, None
        self.book.texts = {}                                          # fechado não ocupa memória
        w.destroy()

    # -- ordem e filtros
    def set_sort(self, s):
        self.sort = s
        if s == "Priority":                                           # volta ao que estava, sem filtros
            self.who, self.days = None, 0
            self.query.set("")
        self.fill()

    def menu(self, at, items):
        m = tk.Menu(self.win, tearoff=0, bg=PALE, fg=INK, activebackground=OVER, activeforeground=INK, bd=0, font=(UI, 11))
        for text, fn in items:
            m.add_command(label=text, command=fn)
        m.tk_popup(at.winfo_rootx(), at.winfo_rooty() + at.winfo_height())

    def who_menu(self):
        """Só pessoas e clientes que aparecem em alguma nota."""
        texts = [fold(title(p) + "\n" + t) for p, _, t in self.book.read()]
        people = [n.partition("=")[2].strip() or n for n in arrumar.names(self.inbox.people)]
        count = {n: sum(about(n, t) for t in texts) for n in people}
        self.menu(self.who_b, [("Everyone", lambda: self.set(who=None))] + [
            (f"{n.partition('(')[0].strip()}   {c}", lambda n=n: self.set(who=n)) for n, c in sorted(count.items()) if c])

    def time_menu(self):
        self.menu(self.time_b, [(s, lambda d=d: self.set(days=d)) for s, d in TIMES])

    def set(self, **k):
        self.__dict__.update(k)
        self.fill()

    def later(self):
        """Espera por uma pausa na escrita, em vez de refazer o quadro a cada letra."""
        if self.wait:
            self.win.after_cancel(self.wait)
        self.wait = self.win.after(120, self.fill)

    def fill(self):
        if self.wait:
            self.win.after_cancel(self.wait)
            self.wait = None
        self.book.store.sync()
        rows = self.book.read()
        self.sig = self.state(rows)
        words, now = fold(self.query.get()).split(), time.localtime()
        since = 0
        if self.days:                                                 # «Today» é desde a meia-noite
            since = time.mktime((now[0], now[1], now[2] - self.days + 1, 0, 0, 0, 0, 0, -1))
        hits = []
        for p, t, text in rows:
            s = fold(title(p) + "\n" + text)
            if t >= since and all(q in s for q in words) and (not self.who or about(self.who, s)):
                hits.append((p, t))
        if self.sort == "Priority":
            by = {p.name: (p, t) for p, t in hits}
            hits = [by[n] for n in self.book.store.order([p.name for p, _ in hits])]
        elif self.sort == "Oldest":
            hits.reverse()
        elif self.sort == "A–Z":
            hits.sort(key=lambda r: fold(title(r[0])))
        for s, b in self.sorts.items():
            mark(b, s == self.sort)
        self.who_b.config(text=(self.who.partition("(")[0].strip() if self.who else "Everyone") + "  ▾")
        self.time_b.config(text=next(s for s, d in TIMES if d == self.days) + "  ▾")
        mark(self.who_b, bool(self.who)); mark(self.time_b, bool(self.days))
        self.filtered = bool(words or self.who or self.days)
        self.lanes.manual = self.sort == "Priority"
        self.lanes.fill(hits)
        self.info(len(hits))

    def state(self, rows):
        return [(p.name, t) for p, t, _ in rows], list(self.book.store.where.items()), self.book.alarms.coming()

    def refresh(self):
        """Ao voltar ao quadro, ou com uma nota nova: refaz só se algo mudou."""
        if self.win and not self.lanes.drag:
            self.book.store.sync()
            if self.state(self.book.read()) != self.sig:
                self.fill()

    # -- linha de ferramentas
    def toolbar(self):
        for c in self.tools.winfo_children():
            c.destroy()
        px = self.px
        self.said = tk.Label(self.tools, bg=PAPER, fg=SOFT, font=(UI, 10))
        self.said.pack(side="left", padx=px(8))
        if self.lanes.picked is None:
            button(self.tools, "Trash", self.bin.open, px, size=10, tip="Notes you deleted, to bring back").pack(side="right")
            button(self.tools, "Select", lambda: self.select(True), px, size=10, tip="Pick several notes at once").pack(side="right")
            return
        for s, fn in (("Cancel", lambda: self.select(False)), ("Delete", self.delete_picked),
                      ("All", self.pick_all)):
            button(self.tools, s, fn, px, s == "Delete", 10).pack(side="right", padx=px(1))
        for i, n in reversed(list(enumerate(self.book.store.names))):
            button(self.tools, n, lambda i=i: self.move_picked(i), px, size=10).pack(side="right", padx=px(1))
        tk.Label(self.tools, text="Move to", bg=PAPER, fg=SOFT, font=(UI, 10)).pack(side="right", padx=px(4))
        self.picked()

    def info(self, n):
        if self.lanes.picked is None:
            self.said.config(text=("Nothing found" if not n else f"{n} found") if self.filtered else
                             "Drag to set the order" if self.sort == "Priority" else "Just a view. Priority brings your order back")

    def select(self, on):
        self.lanes.pick(on)
        self.toolbar()
        if not on:
            self.fill()

    def move_picked(self, col):
        names = [p.name for p in self.lanes.chosen()]
        if names:
            self.book.move(names, col)
        self.select(False)

    # -- pedidos dos cartões e da página
    def open_card(self, path):
        if self.page.open(path):
            self.page.text.focus_force()

    def new(self, col):
        if self.page.open(None, col):
            self.page.text.focus_force()

    def closed(self):
        self.changed()

    def focus(self, widget):
        pass                                                          # o quadro já tem o teclado

    def changed(self):
        self.fill()
