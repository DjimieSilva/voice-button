"""A faixa de baixo da folha: o próximo alarme e a semana, com os alarmes e timers das notas."""
import time, tkinter as tk

from avisos import days_from_today, when
from notas import INK, OVER, PAPER, SOFT
from pecas import PALE
from sistema import UI, bold

WIDE, GROW_S = 3, 0.16               # o dia debaixo do rato ocupa o lugar de três


def noon(n):
    d = time.localtime()
    return time.localtime(time.mktime((d[0], d[1], d[2] + n, 12, 0, 0, 0, 0, -1)))


class Agenda:
    def __init__(self, alarms):
        self.alarms = alarms

    def days(self):
        """Sete listas de (hora, título), por ordem. Para juntar outro calendário, é aqui."""
        out = [[] for _ in range(7)]
        for at, title in self.alarms.coming():
            if 0 <= (n := days_from_today(at)) < 7:
                out[n].append((when(at)[-5:], title))
        return [sorted(d) for d in out]

    def next(self, days):
        """O próximo alarme."""
        for i, d in enumerate(days):
            for h, t in d:
                return " ".join(filter(None, ("Next: ", "" if i == 0 else "tomorrow" if i == 1 else time.strftime("%A", noon(i)), h, "", t)))
        return "No alarms this week. Point at a note and click its clock to set one"


class Band(tk.Frame):
    """O próximo alarme e sete dias. Com o rato num dia, ele cresce para três lugares e lê-se inteiro (roda do rato);
    ao sair, volta tudo ao sítio. Cada dia é uma tela: a animação só lhes muda a largura."""
    def __init__(self, parent, px, agenda):
        super().__init__(parent, bg=PAPER, height=px(150))
        self.px, self.agenda = px, agenda
        self.hot, self.now, self.timer, self.lists, self.sig = None, [1.0] * 7, None, [[]] * 7, None
        self.title = tk.Label(self, bg=PAPER, fg=INK, font=(UI, 11), anchor="w")
        self.title.place(x=px(2), y=0, relwidth=1)
        self.days = []
        for i in range(7):
            cv = tk.Canvas(self, bg=OVER if i == 0 else PALE, highlightthickness=0, yscrollincrement=px(18))
            cv.bind("<Motion>", self.track)
            cv.bind("<MouseWheel>", lambda e, i=i: self.wheel(e, i))
            self.days.append(cv)
        self.bind("<Leave>", self.track)
        self.bind("<Configure>", lambda e: self.draw())

    def goal(self):
        """Larguras em lugares: a soma é sempre sete."""
        return [1.0] * 7 if self.hot is None else [float(WIDE) if i == self.hot else (7 - WIDE) / 6 for i in range(7)]

    def track(self, e):
        """Decide pelo sítio onde os dias vão ficar, e não onde estão a meio da animação: não treme."""
        x, y = e.x_root - self.winfo_rootx(), e.y_root - self.winfo_rooty()
        hot, w = None, self.winfo_width()
        if 0 <= x < w and self.px(26) <= y < self.winfo_height():
            end = 0
            for i, u in enumerate(self.goal()):
                end += u * w / 7
                if x < end:
                    hot = i
                    break
        if hot is not None and not self.lists[hot]:          # um dia vazio não precisa de crescer
            hot = None
        if hot != self.hot:
            old, self.hot = self.hot, hot
            for i in (old, hot):
                if i is not None:
                    self.write(i)
            self.t0, self.start = time.perf_counter(), list(self.now)
            if not self.timer:
                self.step()

    def step(self):
        k = min(1, (time.perf_counter() - self.t0) / GROW_S)
        e = 1 - (1 - k) ** 3
        self.now = [a + (b - a) * e for a, b in zip(self.start, self.goal())]
        self.lay()
        self.timer = self.after(12, self.step) if k < 1 else None

    def lay(self):
        x, w, top, gap = 0.0, self.winfo_width() / 7, self.px(26), self.px(4)
        for cv, u in zip(self.days, self.now):
            a, b = round(x), round(x + u * w)
            cv.place(x=a, y=top, width=max(1, b - a - gap), height=self.winfo_height() - top)
            x += u * w

    def draw(self):
        if self.winfo_width() < self.px(200):
            return
        lists = self.agenda.days()
        self.title.config(text=self.agenda.next(lists))
        sig = lists, time.localtime()[:3], self.winfo_width(), self.winfo_height()
        if sig == self.sig:                                  # nada mudou: fica como está
            return
        self.lists, self.sig = lists, sig
        self.lay()
        for i in range(7):
            self.write(i)

    def write(self, i):
        """O texto de um dia, já na largura em que vai ficar."""
        cv, px, big = self.days[i], self.px, i == self.hot
        room = round((WIDE if big else 1) * self.winfo_width() / 7) - px(18)
        high = self.winfo_height() - px(26)
        cv.delete("all"); cv.yview_moveto(0)
        end = lambda n: cv.bbox(n)[3]
        put = lambda y, s, f, c=INK: end(cv.create_text(px(7), y, text=s, anchor="nw", width=room, fill=c, font=f))
        day = "Today" if i == 0 else time.strftime("%A %d" if big else "%a %d", noon(i))
        y = put(px(4), day, bold(10))
        starts = []
        for hour, title in self.lists[i]:
            starts.append(y)
            if big:
                y = put(y + px(4), f"{hour}  {title}".strip(), (UI, 11))
            else:
                y = put(y + px(1), f"{hour} {title}".strip(), (UI, 9))
        cv.config(scrollregion=(0, 0, 0, max(high, y + px(6))))
        cv.tall = y + px(6) > high
        if not big and y > high:                             # o que não cabe: quantos faltam
            left = sum(s > high - px(30) for s in starts)
            if left:
                cv.create_rectangle(0, high - px(17), room + px(18), high, fill=cv["bg"], outline="")
                cv.create_text(px(7), high - px(2), text=f"+{left} more", anchor="sw", fill=SOFT, font=(UI, 9))

    def wheel(self, e, i):
        if i == self.hot and self.days[i].tall:
            self.days[i].yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"                                        # não mexe nas colunas de cima

    def rest(self):
        """Pára e volta aos sete dias iguais."""
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        old, self.hot, self.now = self.hot, None, [1.0] * 7
        self.lay()
        if old is not None:
            self.write(old)
