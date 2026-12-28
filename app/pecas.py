"""Peças pequenas de todas as janelas de notas: cores, botão, campo e contorno."""
import tkinter as tk

from notas import EDGE, INK, OVER, PAPER
from sistema import ICONS, UI

CARD, PALE, LIT = "#fdeeb5", "#fae69b", "#fff6d2"
_tip = {"owner": None, "timer": None, "label": None}


def explain(w, text, at=None):
    """Uma explicação curta que aparece se o rato ficar em w. at: (x, y, altura) dentro de w, para desenhos numa tela."""
    hush()
    _tip.update(owner=w, timer=w.after(450, lambda: _show(w, text() if callable(text) else text, at)))


def _show(w, text, at):
    _tip["timer"] = None
    if not w.winfo_exists() or not w.winfo_ismapped() or not text:
        return
    win = w.winfo_toplevel()
    b = _tip["label"] = tk.Label(win, text=text, bg=INK, fg=PAPER, font=(UI, 10), padx=8, pady=4)
    b.update_idletasks()
    x, y, high = at or (w.winfo_width() / 2, 0, w.winfo_height())
    x, y = w.winfo_rootx() - win.winfo_rootx() + x - b.winfo_reqwidth() / 2, w.winfo_rooty() - win.winfo_rooty() + y
    under = y + high + 5
    b.place(x=max(6, min(x, win.winfo_width() - b.winfo_reqwidth() - 6)),
            y=under if under + b.winfo_reqheight() < win.winfo_height() - 4 else y - b.winfo_reqheight() - 5)
    b.lift()


def hush(owner=None):
    """Tira a explicação (só a deste botão, se vier um)."""
    if owner and _tip["owner"] is not owner:
        return
    if _tip["timer"]:
        _tip["owner"].after_cancel(_tip["timer"])
    if _tip["label"] and _tip["label"].winfo_exists():
        _tip["label"].destroy()
    _tip.update(owner=None, timer=None, label=None)


def about(b, text):
    """Dá uma explicação a um botão que já existe."""
    b.bind("<Enter>", lambda e: explain(b, text), add="+")
    for ev in ("<Leave>", "<ButtonPress-1>", "<Destroy>"):
        b.bind(ev, lambda e: hush(b), add="+")


def button(parent, text, fn, px, on=False, size=11, icon=False, tip=None):
    b = tk.Label(parent, text=text, fg=INK, cursor="hand2", padx=px(8), pady=px(4), font=(ICONS if icon else UI, size))
    b.base = OVER if on else parent["bg"]
    b.config(bg=b.base)
    b.bind("<Enter>", lambda e: b.config(bg=EDGE if b.base == OVER else OVER))
    b.bind("<Leave>", lambda e: b.config(bg=b.base))
    b.bind("<ButtonRelease-1>", lambda e: fn())
    if tip:
        about(b, tip)
    return b


def margin(color, px):
    """Espaço à volta do texto de um campo."""
    return dict(highlightthickness=px(7), highlightbackground=color, highlightcolor=color)


def mark(b, on):
    b.base = OVER if on else b.master["bg"]
    b.config(bg=b.base)
