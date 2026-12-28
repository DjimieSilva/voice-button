"""As notas em disco e o autocolante no canto superior direito.
Passar por cima abre a folha com três cartões (folha.py); clicar no autocolante volta atrás.
As notas são ficheiros .md numa pasta normal. A coluna e a ordem de cada uma ficam à parte, em Settings/columns.json."""
import json, re, shutil, time, tkinter as tk

import pastas, sistema
from camada import font, shape
from sistema import I

PAPER, EDGE, INK, SOFT, OVER, RED = "#f7d774", "#e5bf4f", "#2b2410", "#80692a", "#eec758", "#d93a3c"
TAB, TOP = 36, 48
DATED = re.compile(r"^\d{4}-\d\d-\d\d \d\dh\d\d ")


def clean(s, limit=48):
    """Texto que qualquer sistema (e o Obsidian) aceita como nome de ficheiro."""
    s = re.sub(r'[\\/:*?"<>|#^\[\]\n\r\t]', "", s).strip(" .")
    return s if len(s) <= limit else s[:limit].rsplit(" ", 1)[0].strip(" .")


def free(path):
    """O mesmo caminho, ou com (2), (3)… se já existir."""
    n, out = 2, path
    while out.exists():
        out, n = path.with_name(f"{path.stem} ({n}){path.suffix}"), n + 1
    return out


def write(path, text):
    """Troca o ficheiro de uma vez: uma falha a meio nunca deixa a nota cortada."""
    pastas.write(path, text.strip() + "\n")


def save(folder, text):
    folder.mkdir(parents=True, exist_ok=True)
    name = clean(re.split(r"(?<=[.!?])\s|\n", text.strip())[0]) or "Note"
    path = free(folder / f"{time.strftime('%Y-%m-%d %Hh%M')} {name}.md")
    write(path, text)
    return path


def title(path):
    return DATED.sub("", path.stem)


class Columns:
    """{nome do ficheiro: número da coluna}. A ordem das linhas É a prioridade, de cima para baixo.
    Sem registo = primeira coluna, no topo. Nunca mexe nas notas."""
    def __init__(self, file, names):
        self.file, self.names, self.where, self.seen = file, names, {}, None
        self.sync()

    def sync(self):
        """Relê se outra sessão mexeu no ficheiro."""
        try:
            t = self.file.stat().st_mtime_ns
            if t != self.seen:
                self.where = {k: int(v) for k, v in json.loads(self.file.read_text(encoding="utf-8")).items()}
                self.seen = t
        except FileNotFoundError:
            pass
        except (ValueError, AttributeError, TypeError):      # estragado: guarda-o ao lado e recomeça
            self.file.replace(self.file.with_suffix(".broken.json"))

    def write(self):
        pastas.write(self.file, json.dumps(self.where, indent=1, ensure_ascii=False))
        self.seen = self.file.stat().st_mtime_ns

    def get(self, name):
        n = self.where.get(name, 0)
        return n if 0 <= n < len(self.names) else 0

    def order(self, names):
        """Estes nomes por prioridade. Os que ainda não têm lugar ficam primeiro, pela ordem em que vieram."""
        rank = {n: i for i, n in enumerate(self.where)}
        return sorted(names, key=lambda n: rank.get(n, -1))

    def place(self, names, col, before=None, after=None, known=()):
        """Põe as notas numa coluna: antes de uma, depois de outra, ou no topo. known: todas as que existem."""
        self.sync()
        fresh = [n for n in known if n not in self.where]
        order = [n for n in fresh + list(self.where) if n not in names]
        at = order.index(before) if before in order else order.index(after) + 1 if after in order else 0
        order[at:at] = names
        self.where = {n: col if n in names else self.where.get(n, 0) for n in order}
        self.write()

    def recolumn(self, names, col):
        """Muda de coluna sem mexer na prioridade."""
        self.sync()
        self.where.update(dict.fromkeys(names, col))
        self.write()

    def rename(self, old, new):
        self.sync()
        if old in self.where:
            self.where = {new if n == old else n: c for n, c in self.where.items()}
            self.write()


class Book:
    """A pasta das notas: listar, mudar o nome, apagar (vai para a pasta Trash) e desfazer."""
    def __init__(self, folder, store):
        self.folder, self.store, self.texts, self.alarms = folder, store, {}, None
        vault = folder.parent                            # notas dentro de um Obsidian: usa o lixo dele
        self.bin = vault / ".trash" if (vault / ".obsidian").is_dir() else pastas.HOME / "Trash"

    def files(self):
        """[(ficheiro, hora)], mais recentes primeiro."""
        out = []
        for p in self.folder.glob("*.md") if self.folder.is_dir() else ():
            try:
                out.append((p, p.stat().st_mtime))
            except OSError:
                pass
        return sorted(out, key=lambda n: n[1], reverse=True)

    def read(self):
        """[(ficheiro, hora, texto)]. Só relê o que mudou."""
        out = []
        for p, t in self.files():
            try:
                if self.texts.get(p.name, (0,))[0] != t:
                    self.texts[p.name] = (t, p.read_text(encoding="utf-8", errors="replace").strip())
            except OSError:
                continue
            out.append((p, *self.texts[p.name]))
        return out

    def names(self):
        return [p.name for p, _ in self.files()]

    def move(self, names, col, before=None, after=None):
        self.store.place(names, col, before, after, self.names())
        self.hush(names, col)

    def recolumn(self, names, col):
        self.store.recolumn(names, col)
        self.hush(names, col)

    def hush(self, names, col):
        """Feito já não avisa; se voltar atrás, volta a avisar."""
        if self.alarms:
            self.alarms.mute(names, col == len(self.store.names) - 1)

    def rename(self, path, name):
        name = clean(name, 80)
        if not name or name == title(path):
            return path
        m = DATED.match(path.stem)
        new = free(path.with_name((m[0] if m else "") + name + ".md"))
        path.rename(new)
        self.store.rename(path.name, new.name)
        if self.alarms:
            self.alarms.rename(path, new)
        return new

    def trash(self, paths):
        """Devolve o que é preciso para desfazer. A coluna e a ordem ficam registadas."""
        self.bin.mkdir(parents=True, exist_ok=True)
        done = []
        for p in paths:
            to = free(self.bin / p.name)
            try:
                shutil.move(p, to)
                done.append((to, p))
            except OSError:
                pass
        self.log_bin({to.name: time.time() for to, _ in done})
        if self.alarms:
            self.alarms.mute([p.name for _, p in done], True)
        return done

    def log_bin(self, new=()):
        """Quando cada nota foi apagada: {ficheiro no lixo: hora}. O ficheiro em si não o diz."""
        file = self.store.file.with_name("trash.json")
        try:
            old = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        if new:
            old = {n: t for n, t in old.items() if (self.bin / n).exists()} | new
            pastas.write(file, json.dumps(old, indent=1, ensure_ascii=False))
        return old

    def binned(self):
        """[(ficheiro no lixo, hora em que foi apagado ou 0)], o último primeiro. Só notas daqui: o lixo pode ser de um Obsidian inteiro."""
        when = self.log_bin()
        out = [(p, when.get(p.name, 0)) for p in (self.bin.glob("*.md") if self.bin.is_dir() else ())
               if p.name in when or p.name in self.store.where or DATED.match(p.stem)]
        return sorted(out, key=lambda r: (r[1], r[0].name), reverse=True)

    def bring_back(self, path):
        """Uma nota do lixo volta à coluna onde estava."""
        self.restore([(path, self.folder / path.name)])

    def restore(self, done):
        for there, here in done:
            back = free(here)
            shutil.move(there, back)
            if back != here:
                self.store.recolumn([back.name], self.store.get(here.name))
                if self.alarms:
                    self.alarms.rename(here, back)
            if self.alarms:
                self.alarms.mute([back.name], False)


class Sticker:
    """O autocolante. Parado e sem o rato por cima, não corre nada."""
    def __init__(self, button, pad):
        self.b, self.pad = button, pad
        self.px = lambda n: round(n * button.S)
        self.since = self.away = 0
        self.recording = self.running = False
        self.shown = True
        win = tk.Toplevel(button.root)
        self.x, self.y = win.winfo_screenwidth() - self.px(TAB), self.px(TOP)       # abaixo do X das janelas
        self.tab = sistema.Layer(win, self.px(TAB), self.px(TAB), self.x, self.y)
        button.own.add(self.tab.hwnd)
        win.bind("<Enter>", lambda e: self.wake())
        win.bind("<ButtonRelease-1>", lambda e: self.pad.tab_clicked())
        self.draw()

    def show(self, on):
        """O autocolante pode esconder-se: as notas continuam no ícone ao lado do relógio."""
        self.tab.win.deiconify() if on else self.tab.win.withdraw()
        self.shown = on

    def wake(self):
        if not self.running:
            self.running = True
            self.tick()

    def set_recording(self, on):
        if on != self.recording:
            self.recording = on
            self.draw()
            self.pad.show_recording(on)
            self.wake()

    def draw(self):
        n, r = self.px(TAB), self.px(10) * 4
        self.tab.push(shape((n, n), lambda d: (
            d.rounded_rectangle((0, 0, n * 4 + r, n * 4 - 1), r, fill=EDGE),          # encostado à margem direita
            d.rounded_rectangle((4, 4, n * 4 + r, n * 4 - 5), r - 4, fill=PAPER),
            d.text((n * 2, n * 2), I("\uE70B"), font=font(self.px(16) * 4, "icons"), fill=RED if self.recording else INK, anchor="mm"))))

    def tick(self):
        again = 50                                   # um erro não pára o autocolante
        try:
            again = self.step()
        finally:
            if again:
                self.b.root.after(again, self.tick)
            else:
                self.running = False

    def step(self):
        now, (cx, cy) = time.time(), sistema.cursor()
        n = self.px(TAB)
        over = (self.shown and self.x <= cx <= self.x + n and self.y <= cy <= self.y + n) or self.pad.covers(cx, cy)
        self.since = (self.since or now) if over else 0
        if over or self.pad.busy():
            self.away = now
        if not self.pad.win:
            if over and now - self.since >= 0.1:
                self.pad.open()
            elif over:                                   # acorda à hora certa, e não no passo a seguir
                return max(1, min(50, round((self.since + 0.1 - now) * 1000)))
        elif now - self.away > 0.45:
            self.pad.close()
        return 50 if self.pad.win or over else 0
