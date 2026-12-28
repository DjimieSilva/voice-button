"""Painel do ditado: modelos, gravações anteriores, prompts e definições. Abre a partir da linha de ícones.
Tal como o botão, não fica com o teclado: escrever de novo cai onde clicaste por último. Só o pede para o endereço de um servidor."""
import re, threading, time, webbrowser
import tkinter as tk

import pyperclip
import soundfile as sf

import camada, modelos, pastas, sistema, teclas
from sistema import ICONS, UI, I

BG, CARD, HOVER, FG, DIM, RED = "#17181c", "#212329", "#2c2f37", "#f2f2f3", "#9a9ca5", "#ff4d4f"
FAILED = "(not transcribed)"
DAY_RECS, DAY_MIN = 100, 120        # limites grátis da Groq, por modelo
OPENS = [("auto", "Auto"), ("side", "Sideways"), ("tall", "Up or down")]
MODES = [("click", "Click on, click off"), ("hold", "Hold to talk")]
SIDES = [(1, "Back"), (2, "Front"), (0, "None")]
LANGS = [("auto", "Auto"), ("en", "English"), ("pt", "Português"), ("es", "Español"),
         ("fr", "Français"), ("de", "Deutsch"), ("it", "Italiano"), ("nl", "Nederlands")]
SWITCH = [(False, "Off"), (True, "On")]


def history(recs, limit=40):
    """Mais recentes primeiro. A última nota de cada ficheiro é a que conta."""
    out = []
    for day in sorted((p for p in recs.glob("*") if p.is_dir()), reverse=True):
        try:
            raw = next(day.glob("text.md")).read_text(encoding="utf-8")
        except (StopIteration, FileNotFoundError):
            continue
        got = dict((f, (day, h, f, t.strip())) for h, f, t in
                   re.findall(r"\*\*(\d\d:\d\d:\d\d)\*\* \(([\d-]+\.flac)\)\n(.*?)(?=\n\n\*\*\d\d:|\Z)", raw, re.S))
        out += [got[f] for f in sorted(got, reverse=True)]
        if len(out) >= limit:
            break
    return out[:limit]


def usage(recs):
    files = list((recs / time.strftime("%Y-%m-%d")).glob("*.flac"))
    return len(files), sum(sf.info(str(f)).duration for f in files) / 60


class Panel:
    W, H = 360, 460

    def __init__(self, app, pill, rec, run):
        self.app, self.pill, self.rec, self.run = app, pill, rec, run
        self.win, self.hwnd, self.view = None, 0, "Transcripts"
        self.typing, self.prev, self.drawn, self.cv = False, 0, "", None
        self.busy, self.seen = {}, {}              # o que se está a verificar ou a descarregar: {id: mensagem}
        self.form = {"url": "", "model": "", "key": ""}
        self.editing = self.keying = None          # prompt que se está a escrever; prompt à espera de uma tecla
        self.said, self.got, self.hotkeys, self.fetched = "", None, None, None

    def px(self, n):
        return round(n * self.pill.S)

    def toggle(self, view):
        if self.win and self.view == view:
            self.close()
        elif self.win:
            self.show(view)
        else:
            self.view = view
            self.open()
        self.pill.dirty = True

    def reveal(self, view):
        """Abre nesta vista, esteja o painel aberto ou não."""
        if not (self.win and self.view == view):
            self.toggle(view)

    def close(self):
        """Desaparece a deslizar para o lado dos ícones."""
        self.settle()
        self.keys(False)
        w, self.win, self.drawn, self.cv = self.win, None, "", None
        self.pill.dirty = True
        if w:
            self.pill.own.discard(self.hwnd)
            self.slide(w, time.perf_counter(), False)

    def slide(self, w, t0, opening):
        k = min(1, (time.perf_counter() - t0) / (0.18 if opening else 0.12))
        e = 1 - (1 - k) ** 3
        try:
            w.attributes("-alpha", max(0.01, e if opening else 1 - e))
            w.geometry(f"+{self.x + round((1 - e if opening else e) * self.px(14) * self.side)}+{self.y}")
            if k < 1:
                w.after(12, self.slide, w, t0, opening)
            elif not opening:
                w.destroy()
        except tk.TclError:
            pass

    def open(self):
        b = self.pill
        w = self.win = tk.Toplevel(b.root, bg=BG)
        w.withdraw(); w.overrideredirect(True); w.attributes("-topmost", True); w.attributes("-alpha", 0.01)
        self.side = 1 if b.cx > b.sw / 2 else -1            # de que lado estão os ícones
        self.body = tk.Frame(w, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.fill()
        w.update_idletasks()
        self.hwnd = sistema.frame(w, "#3a3c44")
        b.own.add(self.hwnd)
        sistema.style(self.hwnd)
        w.deiconify()
        self.slide(w, time.perf_counter(), True)

    def place(self):
        """Encostado aos ícones. A escolha rápida tem só a altura de que precisa."""
        b, px = self.pill, self.px
        self.win.update_idletasks()
        W, H = px(self.W), self.body.winfo_reqheight() if self.view in ("Model", "Welcome") else px(self.H)
        self.x = round((b.cx - 30) * b.S) - W if self.side == 1 else round((b.cx + 30) * b.S)
        y = round((b.cy + 20) * b.S) - H if b.up else round((b.cy - 20) * b.S)
        self.y = max(8, min(y, b.root.winfo_screenheight() - H - 8))
        self.win.geometry(f"{W}x{H}+{self.x}+{self.y}")

    def keys(self, on, widget=None):
        """Recebe o teclado enquanto se escreve e devolve-o à janela onde ele estava."""
        b = self.pill
        if on:
            if not self.typing:
                self.typing, self.prev = True, b.last
                b.own.discard(self.hwnd)
                sistema.style(self.hwnd, True)
            self.win.focus_force()
            widget.focus_force()
        elif self.typing:
            self.typing = False
            mine = sistema.foreground() == self.hwnd
            sistema.style(self.hwnd)
            if mine and sistema.exists(self.prev):
                sistema.activate(self.prev)
            b.own.add(self.hwnd)

    def settle(self):
        """Deixa de editar e de esperar por uma tecla."""
        if self.keying is not None:
            self.hotkeys.capture(None)
        self.editing = self.keying = self.got = None
        self.said = ""

    def refresh(self):
        if self.got:
            got, self.got = self.got, None
            return self.set_key(*got)
        if self.fetched:                              # acabou de ficar pronto: se não havia outro, passa a ser este
            new, self.fetched = self.fetched, None
            if not modelos.ready(self.app.CFG["model"], self.app.CFG):
                return self.use(new)
        if self.win and (self.view == "Transcripts" or self.view in ("Models", "Welcome") and self.seen != self.busy):
            self.fill()

    def show(self, view):
        self.settle()
        self.view = view
        self.fill()

    def fill(self):
        if not self.win:
            return
        self.keys(False)
        self.was = self.cv.yview()[0] if self.drawn == self.view and self.cv else 0
        self.drawn, self.cv = self.view, None
        for c in self.body.winfo_children():
            c.destroy()
        self.win.unbind("<MouseWheel>")
        {"Model": self.recent, "Models": self.models, "Transcripts": self.recordings, "Prompts": self.prompts,
         "Settings": self.settings, "Welcome": self.welcome}[self.view]()
        self.place()

    # -- peças
    def label(self, parent, text, size=10, fg=FG, **k):
        return tk.Label(parent, text=text, fg=fg, bg=parent["bg"], font=(UI, size), anchor="w", justify="left", **k)

    def button(self, parent, text, fn, icon=False):
        b = tk.Label(parent, text=text, fg=FG, bg=parent["bg"], cursor="hand2", padx=self.px(8), pady=self.px(4),
                     font=(ICONS, 12) if icon else (UI, 9))
        base = parent["bg"]
        b.bind("<Enter>", lambda e: b.config(bg=HOVER)); b.bind("<Leave>", lambda e: b.config(bg=base))
        b.bind("<ButtonRelease-1>", lambda e: fn())
        return b

    def header(self, title):
        h = tk.Frame(self.body, bg=BG)
        h.pack(fill="x", padx=self.px(10), pady=self.px(8))
        self.button(h, I("\uE711"), self.close, icon=True).pack(side="right")
        self.label(h, title, 12).pack(side="left", padx=self.px(4))

    def scroller(self):
        """Zona com deslocamento pela roda do rato."""
        px = self.px
        cv = tk.Canvas(self.body, bg=BG, highlightthickness=0, yscrollincrement=px(48))
        cv.pack(fill="both", expand=True, padx=px(10))
        inner = tk.Frame(cv, bg=BG)
        cv.create_window(0, 0, anchor="nw", window=inner, width=px(self.W - 20))
        inner.bind("<Configure>", lambda e: cv.config(scrollregion=(0, 0, 0, inner.winfo_reqheight())))
        self.win.bind("<MouseWheel>", lambda e: inner.winfo_reqheight() > cv.winfo_height()
                      and cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.cv = cv
        return inner

    # -- gravações
    def recordings(self):
        px, recs = self.px, self.app.RECS
        self.header("Transcripts")
        inner = self.scroller()
        rows, last = history(recs), None
        if not rows:
            self.label(inner, "Nothing here yet. Click the red button and talk.", 11, DIM).pack(pady=px(20))
        for day, hour, name, text in rows:
            if day != last:
                last = day
                t = "Today" if day.name == time.strftime("%Y-%m-%d") else day.name
                self.label(inner, t, 9, DIM).pack(fill="x", pady=(px(4), px(4)), padx=px(4))
            self.row(inner, day, hour, name, text)

    def row(self, parent, day, hour, name, text):
        px, failed = self.px, text == FAILED
        f = tk.Frame(parent, bg=CARD, cursor="hand2")
        f.pack(fill="x", pady=(0, px(6)))
        top = tk.Frame(f, bg=CARD)
        top.pack(fill="x", padx=px(12), pady=(px(6), 0))
        tk.Frame(top, bg=CARD, height=px(24)).pack(side="left")
        self.label(top, hour[:5], 9, DIM).pack(side="left")
        if not failed:
            copy = self.button(top, "Copy", None)
            copy.config(fg=DIM, pady=0)
            copy.bind("<ButtonRelease-1>", lambda e: (pyperclip.copy(text), copy.config(text="Copied", fg=FG)))
            show = lambda e: copy.pack(side="right")               # só aparece com o rato por cima
            f.bind("<Enter>", show)
            f.bind("<Leave>", lambda e: camada.inside(f) or copy.pack_forget())
        short = " ".join(text.split())
        body = self.label(f, "Not transcribed. Click to try again." if failed else short[:90] + ("…" if len(short) > 90 else ""),
                          11, "#ffb020" if failed else FG, wraplength=px(self.W - 50))
        body.pack(fill="x", padx=px(12), pady=(0, px(10)))
        act = (lambda e: self.run(lambda: self.rec.retry(day, name))) if failed else \
              (lambda e: self.run(lambda: self.app.paste(text + " ")))
        for x in (f, body):
            x.bind("<ButtonRelease-1>", act)

    # -- prompts
    def prompts(self):
        px, every = self.px, self.app.CFG["prompts"]
        self.header("Prompts")
        foot = tk.Frame(self.body, bg=BG)
        foot.pack(side="bottom", fill="x", padx=px(10), pady=px(8))
        self.button(foot, "+ Add copied text", self.add_prompt).pack(side="left")
        inner = self.scroller()
        if not every:
            self.label(inner, "Copy any text, then click “Add copied text”.", 11, DIM).pack(pady=px(20))
        for n, p in enumerate(every):
            f = tk.Frame(inner, bg=CARD)
            f.pack(fill="x", pady=(0, px(6)))
            (self.edit_row if n == self.editing else self.key_row if n == self.keying else self.prompt_row)(f, n, p)
        self.win.update_idletasks()
        self.cv.yview_moveto(self.was)

    def prompt_row(self, f, n, p):
        """Em cima: a tecla, Edit e Key (só com o rato por cima) e o Enter deste prompt. Clicar no resto escreve o texto."""
        px = self.px
        top = tk.Frame(f, bg=CARD)
        top.pack(fill="x", padx=(px(12), px(4)), pady=(px(4), 0))
        tk.Frame(top, bg=CARD, height=px(24)).pack(side="left")
        key = self.label(top, teclas.label(p["key"]), 9, DIM)
        key.pack(side="left")
        enter = self.button(top, ("●" if p["enter"] else "○") + " Enter", lambda: self.change(n, enter=not p["enter"]))
        enter.config(fg=FG if p["enter"] else DIM, pady=0)
        enter.pack(side="right")
        more = tk.Frame(top, bg=CARD)
        for text, name in (("Edit", "editing"), ("Key", "keying")):
            b = self.button(more, text, lambda name=name: self.begin(name, n))
            b.config(fg=DIM, pady=0)
            b.pack(side="left")
        f.bind("<Enter>", lambda e: more.pack(side="right"))
        f.bind("<Leave>", lambda e: camada.inside(f) or more.pack_forget())
        short = " ".join(p["text"].split())
        body = self.label(f, short[:120] + ("…" if len(short) > 120 else ""), 11, wraplength=px(self.W - 50))
        body.pack(fill="x", padx=px(12), pady=(0, px(10)))
        for x in (f, top, key, body):
            x.config(cursor="hand2")
            x.bind("<ButtonRelease-1>", lambda e: self.run(lambda: self.app.prompt(p)))

    def edit_row(self, f, n, p):
        px = self.px
        t = tk.Text(f, bg=BG, fg=FG, insertbackground=FG, relief="flat", font=(UI, 11), wrap="word", undo=True,
                    height=min(10, 3 + len(p["text"]) // 45 + p["text"].count("\n")), width=1, padx=px(8), pady=px(6))
        t.insert("1.0", p["text"])
        t.edit_reset()
        t.pack(fill="x", padx=px(8), pady=(px(8), 0))
        done = lambda: self.change(n, text=t.get("1.0", "end").strip() or p["text"])
        t.bind("<Button-1>", lambda e: self.keys(True, t))
        t.bind("<Control-Return>", lambda e: (done(), "break")[1])
        t.bind("<Escape>", lambda e: self.begin(None, n))
        row = tk.Frame(f, bg=CARD)
        row.pack(fill="x", padx=px(4), pady=px(4))
        self.button(row, "Delete", lambda: self.remove(n)).pack(side="left")
        self.button(row, "Save", done).pack(side="right")
        self.button(row, "Cancel", lambda: self.begin(None, n)).pack(side="right")
        t.after(30, lambda: t.winfo_exists() and self.keys(True, t))

    def key_row(self, f, n, p):
        px = self.px
        self.label(f, "Press the new key now", 11).pack(fill="x", padx=px(12), pady=(px(8), 0))
        self.label(f, self.said or sistema.EXAMPLE, 9, "#ffb020" if self.said else DIM,
                   wraplength=px(self.W - 50)).pack(fill="x", padx=px(12))
        row = tk.Frame(f, bg=CARD)
        row.pack(fill="x", padx=px(4), pady=px(4))
        if p["key"]:
            self.button(row, "Remove " + teclas.label(p["key"]), lambda: self.change(n, key="")).pack(side="left")
        self.button(row, "Cancel", lambda: self.begin(None, n)).pack(side="right")

    def begin(self, name, n):
        """name: "editing", "keying" ou None para voltar à lista."""
        self.settle()
        if name:
            setattr(self, name, n)
        if name == "keying":
            self.hotkeys.capture(self.caught)
            self.win.after(15000, lambda k=self.keying: self.win and self.keying == k and self.begin(None, n))   # não fica com o teclado para sempre
        self.fill()

    def caught(self, *key):
        """Vem do fio das teclas: passa a tecla ao fio das janelas."""
        self.got = key
        self.pill.changed = True
        self.pill.call()

    def set_key(self, mods, code=0, twice=False):
        n = self.keying
        if n is None:
            return
        if mods is None:
            return self.begin(None, n)
        self.said = teclas.problem(mods, code, twice) or ""
        if self.said:
            return self.fill()
        key = teclas.write(mods, code, twice)
        for p in self.app.CFG["prompts"]:              # uma tecla, um prompt
            if p["key"] == key:
                p["key"] = ""
        self.change(n, key=key)

    def change(self, n, **new):
        self.settle()
        self.app.CFG["prompts"][n].update(new)
        self.save("prompts", self.app.CFG["prompts"])

    def remove(self, n):
        self.settle()
        self.save("prompts", self.app.CFG["prompts"][:n] + self.app.CFG["prompts"][n + 1:])

    def add_prompt(self):
        text, every = (pyperclip.paste() or "").strip(), self.app.CFG["prompts"]
        if text and text not in [p["text"] for p in every]:
            self.settle()
            self.save("prompts", every + [{"text": text, "key": "", "enter": True}])

    def bind_keys(self):
        self.hotkeys.set([(p["key"], lambda p=p: self.app.prompt(p)) for p in self.app.CFG["prompts"] if p["key"]])

    # -- modelos
    def option(self, parent, on, text, hint, fn, tag="", warn=False):
        """Uma linha que se escolhe: bola, nome, explicação e, à direita, o que falta."""
        px = self.px
        f = tk.Frame(parent, bg=HOVER if on else CARD, cursor="hand2")
        f.pack(fill="x", pady=(0, px(4)))
        dot = self.label(f, "●" if on else "○", 10, RED if on else DIM)
        dot.pack(side="left", padx=(px(10), px(6)), pady=px(6))
        parts = [f, dot]
        if tag:
            parts.append(self.label(f, tag, 9, "#ffb020" if warn else DIM))
            parts[-1].pack(side="right", padx=px(10))
        col = tk.Frame(f, bg=f["bg"]); col.pack(side="left", fill="x", pady=px(4))
        parts.append(col)
        for t, size, color in ((text, 11, FG), (hint, 9, DIM)):
            if t:
                parts.append(self.label(col, t, size, color))
                parts[-1].pack(fill="x")
        for p in parts:
            p.bind("<ButtonRelease-1>", lambda e: fn())
        return f

    def recent(self):
        """Os três últimos modelos usados, para trocar com um clique, e a porta para todos."""
        px, cfg = self.px, self.app.CFG
        self.header("Model")
        box = tk.Frame(self.body, bg=BG)
        box.pack(fill="x", padx=px(10))
        for m in list(filter(None, [cfg["model"]] + [m for m in cfg["recent"] if m != cfg["model"]]))[:3]:
            ok = modelos.ready(m, cfg)
            self.option(box, m == cfg["model"], modelos.name(m), "", (lambda m=m: self.use(m)) if ok else (lambda: self.show("Models")),
                        "" if ok else "Set up", not ok)
        if less := modelos.lighter(cfg["model"]):
            b = self.button(self.body, f"Slow here? {modelos.LOCAL[less][0]} is quicker",
                            lambda: self.use(less) if modelos.ready(less, cfg) else (self.show("Models"), self.download(less)))
            b.config(fg="#ffb020")
            b.pack(anchor="w", padx=px(10))
        self.button(self.body, "All models  ›", lambda: self.show("Models")).pack(anchor="e", padx=px(10), pady=px(8))

    def use(self, model):
        cfg = self.app.CFG
        used = dict.fromkeys([model, cfg["model"], *cfg["recent"]])          # sem repetidos, pela ordem
        cfg["recent"] = [m for m in used if m and (m == model or modelos.ready(m, cfg))][:3]
        self.save("model", model)

    def models(self):
        px, cfg = self.px, self.app.CFG
        self.seen = dict(self.busy)
        self.header("Models")
        inner = self.scroller()

        def title(text, note):
            self.label(inner, text, 12).pack(fill="x", padx=px(4), pady=(px(6), 0))
            self.label(inner, note, 9, DIM, wraplength=px(self.W - 30)).pack(fill="x", padx=px(4), pady=(0, px(6)))
        title("API", "Runs on the internet. Your voice goes to the service you pick.")
        for who, (label, *_, page) in modelos.PROVIDERS.items():
            self.provider(inner, who, label, page)
            for m, (_, hint) in modelos.API.items():
                if m.startswith(who + "/"):
                    ok = bool(modelos.key(who))
                    self.option(inner, m == cfg["model"], modelos.name(m), hint,
                                lambda m=m, ok=ok, who=who: self.use(m) if ok else self.say(who, "Paste a key first"))
        title("Local", "Runs on this computer. Free, private, works offline.")
        for m, (_, hint, *_) in modelos.LOCAL.items():
            ok, now = modelos.ready(m, cfg), self.busy.get(m)
            self.option(inner, m == cfg["model"], modelos.name(m), hint, lambda m=m, ok=ok: self.use(m) if ok else self.download(m),
                        now or ("" if ok else "For this computer" if m == modelos.recommended() else "Download"), bool(now) or not ok)
        title("Your own server", "Any address that speaks the OpenAI format, on this computer or online.")
        for m, server in modelos.servers(cfg).items():
            f = self.option(inner, m == cfg["model"], modelos.name(m), server["url"], lambda m=m: self.use(m))
            self.button(f, "Remove", lambda m=m, s=server: self.forget(m, s)).pack(side="right", padx=px(6))
        self.add_server(inner)
        self.win.update_idletasks()
        self.cv.yview_moveto(self.was)

    def provider(self, parent, who, label, page):
        """O nome do serviço e a chave: colar, obter ou tirar. A chave nunca aparece escrita."""
        f = tk.Frame(parent, bg=BG)
        f.pack(fill="x", padx=self.px(4), pady=(self.px(2), 0))
        self.label(f, label, 10).pack(side="left")
        now = self.busy.get(who)
        if modelos.key(who):
            if modelos.saved_key(who):
                self.button(f, "Remove key", lambda: (modelos.drop_key(who), self.say(who, None))).pack(side="right")
            self.label(f, now or "Connected", 9, DIM).pack(side="right", padx=self.px(4))
        else:
            self.button(f, "Paste key", lambda: self.paste_key(who)).pack(side="right")
            self.button(f, "Get a key", lambda: webbrowser.open(page)).pack(side="right")
            if now:
                self.label(f, now, 9, "#ffb020").pack(side="right")

    def say(self, who, text):
        """Mostra uma mensagem na linha de um serviço ou modelo. Serve de qualquer fio."""
        self.busy = {k: v for k, v in self.busy.items() if k != who} | ({who: text} if text else {})
        self.seen = None
        self.pill.changed = True
        self.pill.call()

    def paste_key(self, who):
        value = (pyperclip.paste() or "").strip()
        if not 15 <= len(value) <= 400 or not value.isascii() or any(c.isspace() for c in value):
            return self.say(who, "Copy the key first")
        self.say(who, "Checking…")

        def check():
            ok = modelos.works(who, value)
            if ok:
                modelos.save_key(who, value)
                self.fetched = next(m for m in modelos.API if m.startswith(who + "/"))
            self.say(who, None if ok else "Key not accepted")
        self.run(check)

    def download(self, model):
        if "%" in self.busy.get(model, ""):
            return
        self.say(model, "0%")

        def go():
            ok = modelos.install(model, lambda n: self.say(model, f"{n}%"), self.app.log)
            if ok:
                self.fetched = model
            self.say(model, None if ok else "Stopped. Click to go on")
        threading.Thread(target=go, daemon=True).start()

    # -- primeira vez
    def welcome(self):
        """Uma escolha só: neste computador ou na internet. Num computador fraco, a internet vem primeiro."""
        px, cfg, best = self.px, self.app.CFG, modelos.recommended()
        self.seen = dict(self.busy)
        self.header("Voice Button")
        box = tk.Frame(self.body, bg=BG)
        box.pack(fill="x", padx=px(10), pady=(0, px(8)))
        text = lambda f, s, size=10, fg=DIM, y=0: self.label(f, s, size, fg, wraplength=px(self.W - 50)).pack(fill="x", padx=px(12), pady=(y, px(4)))
        for said, fn in sistema.missing():
            f = tk.Frame(box, bg=CARD); f.pack(fill="x", pady=(0, px(6)))
            text(f, said, y=px(8))
            self.button(f, "Open System Settings", fn).pack(anchor="w", padx=px(4), pady=(0, px(6)))
        if modelos.ready(cfg["model"], cfg):
            text(box, "Ready. Click where you want the text, then the red button, and talk. Click it again to stop.", 12, FG)
            text(box, f"Using {modelos.name(cfg['model'])}. Point at the red button for the menu, and at the yellow sticker for your notes.")
            return
        text(box, "Pick how your voice becomes text. You can change it later.", 11, FG)

        def here():
            f = tk.Frame(box, bg=CARD); f.pack(fill="x", pady=(0, px(6)))
            text(f, "On this computer", 12, FG, px(8))
            name, hint, *_ = modelos.LOCAL[best]
            text(f, f"Free and private: your voice never leaves it. Works offline. Best fit for this computer: {name}, {hint.split('.')[0] if best != 'local/large-v3-turbo' else '1.6 GB'} to download once.")
            now = self.busy.get(best)
            b = self.button(f, f"Downloading… {now}" if now and "%" in now else now or "Download", lambda: self.download(best))
            b.config(bg=HOVER, fg=FG)
            b.pack(anchor="w", padx=px(12), pady=(0, px(10)))

        def online():
            f = tk.Frame(box, bg=CARD); f.pack(fill="x", pady=(0, px(6)))
            text(f, "On the internet, with Groq", 12, FG, px(8))
            text(f, "Fast and accurate on any computer. Your voice is sent to Groq. Needs a free account there: get a key, copy it, then paste it here.")
            row = tk.Frame(f, bg=CARD); row.pack(fill="x", padx=px(12), pady=(0, px(10)))
            for s, fn in (("Get a key", lambda: webbrowser.open(modelos.PROVIDERS["groq"][3])), ("Paste key", lambda: self.paste_key("groq"))):
                b = self.button(row, s, fn); b.config(bg=HOVER); b.pack(side="left", padx=(0, px(6)))
            if modelos.key("groq"):
                b = self.button(row, "Use the key I have", lambda: self.use("groq/whisper-large-v3")); b.config(bg=HOVER); b.pack(side="left")
            if self.busy.get("groq"):
                self.label(row, self.busy["groq"], 9, "#ffb020").pack(side="left")
        for card in ((online, here) if best in ("local/tiny", "local/base") else (here, online)):
            card()
        self.button(box, "All models  ›", lambda: self.show("Models")).pack(anchor="e")

    def add_server(self, parent):
        px = self.px
        f = tk.Frame(parent, bg=CARD)
        f.pack(fill="x", pady=(0, px(10)))
        for name, text in (("url", "Address, like http://localhost:8000/v1"), ("model", "Model name")):
            self.label(f, text, 9, DIM).pack(fill="x", padx=px(10), pady=(px(6), 0))
            e = tk.Entry(f, bg=BG, fg=FG, insertbackground=FG, relief="flat", font=(UI, 11))
            e.insert(0, self.form[name])
            e.pack(fill="x", padx=px(10), ipady=px(3))
            e.bind("<Button-1>", lambda ev, e=e: self.keys(True, e))
            e.bind("<KeyRelease>", lambda ev, e=e, name=name: self.form.__setitem__(name, e.get().strip()))
            e.bind("<Return>", lambda ev: self.add())
            e.bind("<Escape>", lambda ev: self.keys(False))
        row = tk.Frame(f, bg=CARD)
        row.pack(fill="x", padx=px(4), pady=px(6))
        self.button(row, "Key added" if self.form["key"] else "Paste key (optional)", self.server_key).pack(side="left")
        self.button(row, "Add", self.add).pack(side="right")
        if self.busy.get("server"):
            self.label(row, self.busy["server"], 9, "#ffb020").pack(side="right")

    def server_key(self):
        value = (pyperclip.paste() or "").strip()
        self.form["key"] = value if value.isascii() and value.isprintable() and " " not in value and len(value) <= 400 else ""
        self.fill()

    def add(self):
        url, model, secret = self.form["url"].rstrip("/"), self.form["model"], self.form["key"]
        if not url.startswith(("http://", "https://")) or not model or "|" in url + model:
            return self.say("server", "Needs both")
        cfg, new = self.app.CFG, {"url": url, "model": model}
        if secret:
            modelos.save_key("server:" + url, secret)
        self.form = {"url": "", "model": "", "key": ""}
        self.say("server", None)
        self.app.save("servers", [s for s in cfg["servers"] if s != new] + [new])
        self.use(f"server/{url}|{model}")

    def forget(self, model, server):
        cfg = self.app.CFG
        left = [s for s in cfg["servers"] if s != server]
        if not any(s["url"] == server["url"] for s in left):
            modelos.drop_key("server:" + server["url"])
        self.app.save("servers", left)
        cfg["recent"] = [m for m in cfg["recent"] if m != model]
        if cfg["model"] == model:
            cfg["model"] = next(iter(cfg["recent"]), self.app.DEFAULTS["model"])
        self.save("model", cfg["model"])

    # -- definições
    def settings(self):
        px, cfg = self.px, self.app.CFG
        self.header("Settings")
        box = self.scroller()
        on_start = sistema.autostart()
        for title, name, options in (("Language you speak", "language", LANGS), ("Mouse side button to talk", "talk_button", SIDES),
                                     ("How it talks", "talk_mode", MODES), ("Mouse side button for Enter", "send_button", SIDES),
                                     ("When I talk, the bar opens", "opens", OPENS), ("Open when the computer starts", "autostart", SWITCH),
                                     ("Tidy new notes with AI (sends them to Groq)", "tidy", SWITCH)):
            self.label(box, title, 9, DIM).pack(fill="x", padx=px(4), pady=(px(6), px(3)))
            row = tk.Frame(box, bg=BG)
            row.pack(fill="x")
            for i, (value, text) in enumerate(options):
                on = (on_start if name == "autostart" else cfg[name]) == value
                b = tk.Label(row, text=text, bg=HOVER if on else CARD, fg=FG if on else DIM, font=(UI, 10), pady=px(6), cursor="hand2")
                b.grid(row=i // 4, column=i % 4, sticky="ew", padx=(0, px(4)), pady=(0, px(4)))
                row.columnconfigure(i % 4, weight=1, uniform="x")
                b.bind("<ButtonRelease-1>", lambda e, n=name, v=value: self.choose(n, v))
        if cfg["tidy"] and not modelos.key("groq"):
            self.label(box, "Tidy needs a Groq key. Add one in All models.", 9, "#ffb020").pack(fill="x", padx=px(4))
        for said, fn in sistema.missing():
            self.label(box, said, 9, "#ffb020", wraplength=px(self.W - 40)).pack(fill="x", padx=px(4), pady=(px(6), 0))
            self.button(box, "Open System Settings", fn).pack(anchor="w")
        if cfg["model"].startswith("groq/"):
            n, m = usage(self.app.RECS)
            self.label(box, f"Today: {n} of {DAY_RECS} free Groq recordings, {m:.0f} of {DAY_MIN} min.",
                       9, DIM, wraplength=px(self.W - 30)).pack(fill="x", padx=px(4), pady=px(8))
        self.label(box, f"Voice Button {pastas.VERSION}. Your files are in {pastas.HOME}", 9, DIM, wraplength=px(self.W - 30)).pack(fill="x", padx=px(4), pady=px(8))
        self.win.update_idletasks()
        self.cv.yview_moveto(self.was)

    def choose(self, name, value):
        """Os dois botões do rato nunca ficam no mesmo: trocam."""
        if name == "autostart":
            sistema.autostart(value, pastas.command())
            return self.fill()
        cfg, other = self.app.CFG, {"talk_button": "send_button", "send_button": "talk_button"}.get(name)
        if other and value and cfg[other] == value:
            cfg[other] = cfg[name]
        self.save(name, value)

    def save(self, name, value):
        self.app.save(name, value)
        if name == "prompts":
            self.bind_keys()
        self.pill.opens = self.app.CFG["opens"]
        self.fill()
