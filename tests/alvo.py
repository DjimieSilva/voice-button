"""Outra app qualquer, com um campo de texto: serve para ver se o ditado cai mesmo no sítio. python alvo.py <ficheiro>"""
import sys, tkinter as tk
from pathlib import Path

r = tk.Tk(); r.title("My document"); r.geometry("560x300+60+90"); r.config(bg="white")
if sys.platform == "darwin":
    r.tk.call("tk", "scaling", 96 / 72)
t = tk.Text(r, font=("Segoe UI" if sys.platform == "win32" else "Helvetica Neue", 15), wrap="word", relief="flat", padx=24, pady=20, bg="white", fg="#222", insertbackground="#222", highlightthickness=0)
t.pack(fill="both", expand=True)


def save():
    Path(sys.argv[1]).write_text(t.get("1.0", "end").strip(), encoding="utf-8")
    r.after(150, save)


r.after(200, lambda: (r.lift(), r.focus_force(), t.focus_force()))
save(); r.mainloop()
