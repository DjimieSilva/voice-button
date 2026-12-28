"""O relógio das notas: um timer («daqui a 30 min») ou um alarme («amanhã às 9»). Um por nota.
Ficam em Settings/alarms.json e sobrevivem a fechar a app; se o PC estava desligado à hora, avisa ao voltar.
Sem nada marcado, não corre nada; com alguma coisa marcada, acorda no máximo de 20 em 20 segundos."""
import json, re, time, tkinter as tk

import notas, pastas, sistema
from notas import EDGE, INK, PAPER, RED, SOFT
from pecas import PALE, button, margin, mark
from sistema import ICONS, UI, I, bold

RING_S = 60
CLOCK = I("\uE823")
PRESETS = [("5 min", 5), ("15 min", 15), ("30 min", 30), ("1 h", 60), ("2 h", 120), ("4 h", 240)]


def minutes(s):
    """«45», «90 min», «1h30», «1,5h» -> minutos."""
    s = s.strip().lower().replace(",", ".").replace(" ", "")
    if m := re.fullmatch(r"(\d+)(?:m|min|mins|minutos|minutes)?", s):
        n = int(m[1])
    elif m := re.fullmatch(r"(\d+)h(\d{1,2})(?:m|min)?", s):
        n = int(m[1]) * 60 + int(m[2])
    elif m := re.fullmatch(r"(\d+(?:\.\d+)?)h", s):
        n = round(float(m[1]) * 60)
    else:
        return None
    return n if 0 < n <= 7 * 24 * 60 else None


def clock(s, days, now=None):
    """«18:30», «18h30», «9», «6pm» no dia de hoje + days. Uma hora de hoje que já passou é para amanhã."""
    m = re.fullmatch(r"(\d{1,2})(?:[:h.]?(\d\d)|h)?(am|pm)?", s.strip().lower().replace(" ", ""))
    if not m:
        return None
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if m[3] == "pm" else 0)
    if h > 23 or mi > 59:
        return None
    now = now or time.time()
    d = time.localtime(now)
    at = lambda n: time.mktime((d[0], d[1], d[2] + n, h, mi, 0, 0, 0, -1))
    return at(days) if days or at(0) > now else at(1)


def when(at):
    """«18:30», «Tomorrow 09:00», «Tue 29, 09:00»."""
    a = time.localtime(at)
    hour, gap = time.strftime("%H:%M", a), days_from_today(at)
    return hour if gap == 0 else f"Tomorrow {hour}" if gap == 1 else time.strftime("%a %d, ", a) + hour


def days_from_today(at):
    noon = lambda t: time.mktime((*time.localtime(t)[:3], 12, 0, 0, 0, 0, -1))
    return round((noon(at) - noon(time.time())) / 86400)


class Alarms:
    """{nome do ficheiro: {at, title, off}}. off: a nota foi apagada (Undo volta a ligar)."""
    def __init__(self, file, root, ring):
        self.file, self.root, self.ring, self.all, self.timer = file, root, ring, {}, None
        self.changed = lambda: None
        try:
            self.all = {k: {"at": float(v["at"]), "title": str(v["title"]), "off": bool(v.get("off"))}
                        for k, v in json.loads(file.read_text(encoding="utf-8")).items()}
        except FileNotFoundError:
            pass
        except (ValueError, AttributeError, TypeError, KeyError):
            file.replace(file.with_suffix(".broken.json"))
        self.next()

    def write(self):
        pastas.write(self.file, json.dumps(self.all, indent=1, ensure_ascii=False))
        self.next()
        self.changed()

    def at(self, name):
        a = self.all.get(name)
        return a["at"] if a and not a["off"] else None

    def set(self, path, at):
        self.all[path.name] = {"at": at, "title": notas.title(path), "off": False}
        self.write()

    def again(self, name, title, mins):
        self.all[name] = {"at": time.time() + mins * 60, "title": title, "off": False}
        self.write()

    def drop(self, name):
        if self.all.pop(name, None):
            self.write()

    def rename(self, old, new):
        if old.name in self.all:
            self.all[new.name] = {**self.all.pop(old.name), "title": notas.title(new)}
            self.write()

    def mute(self, names, off):
        mine = [n for n in names if n in self.all]
        mine = [n for n in mine if self.all[n]["off"] != off]
        for n in mine:
            self.all[n]["off"] = off
        if mine:
            self.write()

    def coming(self):
        return sorted((a["at"], a["title"]) for a in self.all.values() if not a["off"])

    def next(self):
        """Marca o próximo olhar. Em passos curtos: o PC pode dormir a meio."""
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        soon = self.coming()
        if soon:
            self.timer = self.root.after(int(max(0.05, min(20, soon[0][0] - time.time())) * 1000), self.look)

    def look(self):
        self.timer = None
        due = [n for n, a in self.all.items() if not a["off"] and a["at"] <= time.time()]
        for n in due:
            a = self.all.pop(n)
            self.ring(n, a["title"], a["at"])
        self.write() if due else self.next()


class Bell:
    """O aviso: um cartão que fica até ser fechado, com som. Nunca tira o teclado a quem está a escrever."""
    def __init__(self, b, book, open_note):
        self.b, self.book, self.open_note = b, book, open_note
        self.px = lambda n: round(n * b.S)
        self.cards, self.until, self.playing, self.timer = [], 0, False, None

    def ring(self, name, title, at):
        px = self.px
        w = tk.Toplevel(self.b.root, bg=PAPER)
        w.withdraw(); w.overrideredirect(True); w.attributes("-topmost", True)
        top = tk.Frame(w, bg=PAPER)
        top.pack(fill="x", padx=px(14), pady=(px(12), px(2)))
        tk.Label(top, text=I("\uEA8F"), bg=PAPER, fg=RED, font=(ICONS, 14)).pack(side="left", padx=(0, px(10)))
        tk.Label(top, text=title, bg=PAPER, fg=INK, font=bold(13), wraplength=px(290), justify="left").pack(side="left")
        late = time.time() - at > 90
        tk.Label(w, text=f"Was for {when(at)}" if late else time.strftime("%H:%M", time.localtime(at)), bg=PAPER, fg=SOFT,
                 font=(UI, 10)).pack(anchor="w", padx=px(42))
        row = tk.Frame(w, bg=PAPER)
        row.pack(fill="x", padx=px(10), pady=px(10))
        path = self.book.folder / name
        button(row, "OK", lambda: self.close(w), px, True).pack(side="right", padx=px(2))
        button(row, "Open", lambda: (self.close(w), self.open_note(path)), px).pack(side="right", padx=px(2))
        for s, m in (("+1 h", 60), ("+10 min", 10)):
            button(row, s, lambda m=m: (self.close(w), self.book.alarms.again(name, title, m)), px).pack(side="right", padx=px(2))
        w.update_idletasks()
        w.geometry(f"{px(380)}x{w.winfo_reqheight()}+0+0")
        w.hwnd = sistema.frame(w, EDGE)
        sistema.style(w.hwnd)
        self.b.own.add(w.hwnd)
        self.cards.append(w)
        self.stack()
        w.deiconify()
        self.until = time.time() + RING_S
        self.sound()

    def stack(self):
        """Em baixo ao centro, uns por cima dos outros."""
        r = self.b.root
        y = r.winfo_screenheight() - self.px(70)
        for w in self.cards:
            y -= w.winfo_reqheight() + self.px(8)
            w.geometry(f"+{(r.winfo_screenwidth() - self.px(380)) // 2}+{max(0, y)}")

    def sound(self):
        """Toca até um minuto; cala-se enquanto se grava voz."""
        if self.timer:
            self.b.root.after_cancel(self.timer)
            self.timer = None
        on = bool(self.cards) and time.time() < self.until and getattr(self.b, "state", "") != "rec"
        if on != self.playing:
            self.playing = on
            sistema.ring(on)
        if self.cards and time.time() < self.until:
            self.timer = self.b.root.after(300, self.sound)

    def close(self, w):
        if w in self.cards:
            self.cards.remove(w)
            self.b.own.discard(w.hwnd)
            w.destroy()
            self.sound(); self.stack()


class Picker(tk.Frame):
    """O quadradinho que o relógio abre: Timer ou Alarm. focus(campo): dá o teclado; done(): fechou."""
    def __init__(self, win, px, alarms, path, focus, done):
        super().__init__(win, bg=EDGE)
        self.alarms, self.path, self.done, self.day = alarms, path, done, 0
        box = tk.Frame(self, bg=PAPER)
        box.pack(padx=1, pady=1)
        row = lambda y=4: (f := tk.Frame(box, bg=PAPER), f.pack(fill="x", padx=px(12), pady=px(y)))[0]
        word = lambda f, s, **k: tk.Label(f, text=s, bg=PAPER, fg=k.pop("fg", INK), font=k.pop("font", (UI, 10)), **k)

        def entry(f, go):
            e = tk.Entry(f, width=9, bg=PALE, fg=INK, insertbackground=INK, relief="flat", font=(UI, 11),
                         selectbackground=EDGE, selectforeground=INK, **margin(PALE, px))
            e.bind("<Button-1>", lambda _: focus(e))
            e.bind("<Return>", lambda _: go())
            e.bind("<Escape>", lambda _: self.close())
            e.bind("<KeyRelease>", lambda _: self.preview())
            return e
        top = row(8)
        word(top, notas.title(path)[:44], font=bold(11)).pack(side="left")
        button(top, I("\uE711"), self.close, px, icon=True, size=9).pack(side="right")
        if at := alarms.at(path.name):
            now = row()
            word(now, f"Rings {when(at)}").pack(side="left")
            button(now, "Remove", lambda: (alarms.drop(path.name), self.close()), px, size=10).pack(side="right")
        t = row()
        word(t, "Timer", width=6, anchor="w", font=bold(11)).pack(side="left")
        for s, m in PRESETS:
            button(t, s, lambda m=m: self.set(time.time() + m * 60), px, size=10).pack(side="left")
        t2 = row(0)
        word(t2, "", width=6).pack(side="left")
        self.mins = entry(t2, self.timer)
        self.mins.pack(side="left")
        button(t2, "Start", self.timer, px, True, 10).pack(side="left", padx=px(6))
        word(t2, "like 45 or 1h30", fg=SOFT).pack(side="left")
        a = row(8)
        word(a, "Alarm", width=6, anchor="w", font=bold(11)).pack(side="left")
        noon = time.localtime()
        self.days = []
        for n in range(7):
            d = time.localtime(time.mktime((*noon[:2], noon[2] + n, 12, 0, 0, 0, 0, -1)))
            b = button(a, "Today" if n == 0 else "Tomorrow" if n == 1 else time.strftime("%a %d", d), lambda n=n: self.pick(n), px, n == 0, 10)
            b.pack(side="left")
            self.days.append(b)
        a2 = row(0)
        word(a2, "", width=6).pack(side="left")
        self.hour = entry(a2, self.alarm)
        self.hour.pack(side="left")
        button(a2, "Set", self.alarm, px, True, 10).pack(side="left", padx=px(6))
        self.said = word(a2, "like 18:30", fg=SOFT)
        self.said.pack(side="left")
        tk.Frame(box, bg=PAPER, height=px(10)).pack()
        self.place(relx=.5, rely=.42, anchor="center")
        self.lift()

    def pick(self, n):
        self.day = n
        for i, b in enumerate(self.days):
            mark(b, i == n)
        self.preview()

    def preview(self):
        s = self.hour.get()
        at = clock(s, self.day)
        self.said.config(text=f"Rings {when(at)}" if at else "like 18:30")

    def timer(self):
        m = minutes(self.mins.get())
        if m:
            self.set(time.time() + m * 60)

    def alarm(self):
        at = clock(self.hour.get(), self.day)
        if at:
            self.set(at)

    def set(self, at):
        self.alarms.set(self.path, at)
        self.close()

    def close(self):
        self.destroy()
        self.done()
