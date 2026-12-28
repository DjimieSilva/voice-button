"""Botão vermelho, a barra da voz, a seta que aparece ao passar por cima e a linha vertical de ícones."""
import json, time
import tkinter as tk

from PIL import Image

import camada, sistema
from camada import ease, font, put, shape

BG, LINE, RED = "#17181c", "#3a3c44", "#ff4d4f"
STEP, ROW, W = 42, 44, 330
LONG, EDGE, CORNER = 144, 24, 130        # da bola à ponta da barra; margem ao limite do ecrã; até onde conta como canto


class Button:
    def __init__(self, pos_file):
        self.pos_file = pos_file
        self.state, self.level, self.until = "idle", 0.0, 0
        self.bars = [0.0] * 15
        self.on_click = self.on_right = None
        self.icons, self.panel = [], None          # icons: [(símbolo, nome, ação)]
        self.own, self.last = {sistema.SELF}, sistema.foreground()     # antes de abrir janelas
        self.press, self.changed = None, False
        self.hover = self.dock = self.rec = self.glow = 0.0
        self.dock_open, self.away, self.hot = False, 0, None
        self.t, self.dirty = time.perf_counter(), True
        self.filming = False                       # a gravar o ecrã: contorno vermelho à volta da bola
        self.root = tk.Tk()
        self.S = sistema.scale(self.root)
        self.sprites = {}
        self.on_state, self.running, self.over = None, False, False
        self.opens, self.on_opens, self.avoid, self.wants = "auto", None, None, None
        self.lay = False                           # a barra está na vertical?

    def start(self):
        S = self.S
        self.sw, self.sh = self.root.winfo_screenwidth() / S, self.root.winfo_screenheight() / S
        self.area = [v / S for v in sistema.work_area(self.root)]
        self.H = ROW + max(len(self.icons) * STEP, LONG) + 12
        try:
            x, y = json.loads(self.pos_file.read_text())
            self.cx, self.cy = x + 84, y + 20
        except Exception:
            self.cx, self.cy = self.sw - 94, self.sh - 90
        self.px = lambda n: round(n * S)
        self.settle()
        self.layer = sistema.Layer(self.root, self.px(W), self.px(self.H), *self.origin())
        self.own.add(self.layer.hwnd)
        self.root.bind("<Button-1>", self.pressed)
        self.root.bind("<B1-Motion>", self.dragged)
        self.root.bind("<ButtonRelease-1>", self.released)
        for b in ("<Button-2>", "<Button-3>"):       # no Mac, o botão direito é o 2
            self.root.bind(b, lambda e: self.on_right and self.on_right())
        self.root.bind("<Enter>", self.enter)
        self.root.bind("<<Wake>>", self.wake)
        self.wake()

    def enter(self, e):
        self.over = True
        self.wake()

    def wake(self, e=None):
        """Põe a animação a andar. Parado e sem o rato por cima, não corre nada."""
        if not self.running:
            self.running, self.t = True, time.perf_counter()
            self.tick()

    def call(self):
        """O mesmo, a partir de qualquer fio de execução."""
        try:
            self.root.event_generate("<<Wake>>", when="tail")
        except (tk.TclError, RuntimeError):          # a fechar
            pass

    def settle(self):
        """Mantém a bola dentro do ecrã, até mesmo aos cantos; a linha abre para baixo se não couber para cima."""
        left, top, right, bottom = self.area
        self.cx = max(left + EDGE, min(self.cx, right - EDGE))
        self.cy = max(top + EDGE, min(self.cy, bottom - EDGE))
        if self.avoid:
            x, y, n = self.avoid
            if self.cx > x - EDGE and y - EDGE < self.cy < y + n + EDGE:
                self.cy = y + n + EDGE
        self.up = self.cy > self.H
        self.by = self.H - ROW / 2 if self.up else ROW / 2       # altura do botão dentro da janela

    def side(self):
        """Para o lado que tem espaço."""
        return -1 if self.cx > self.sw / 2 else 1

    def tall(self):
        """A barra da voz abre na vertical? Em automático, só nos cantos."""
        if self.opens != "auto":
            return self.opens == "tall"
        left, top, right, bottom = self.area
        return min(self.cx - left, right - self.cx) < CORNER and min(self.cy - top, bottom - self.cy) < CORNER

    def arrow(self):
        """Direção da seta. Parado: ao lado da bola. A gravar: para onde a barra passa a abrir se lhe clicarem."""
        if self.state != "rec":
            return (1 if self.sw - self.cx > 56 else -1), 0
        return (self.side(), 0) if self.lay else (0, -1 if self.up else 1)

    def on_arrow(self, x, y):
        dx, dy = self.arrow()
        return self.state in ("idle", "rec") and 20 < x * dx + y * dy < 52 and abs(x * dy) + abs(y * dx) < 20

    def on_bar(self, x, y):
        """Por cima da bola ou, a gravar, da barra toda."""
        a, b = (y * (-1 if self.up else 1), x) if self.lay else (x * self.side(), y)
        return abs(b) < 22 and -22 < a < (LONG + 4 if self.state != "idle" else 22)

    def ask(self, view):
        """Pede, de qualquer fio, que o painel abra numa vista."""
        self.wants = view
        self.call()

    def origin(self):
        return self.px(self.cx - W / 2), self.px(self.cy - self.by)

    def set(self, state, secs=0):
        if state != self.state:
            self.hover = 0.0                       # a seta muda de sítio: sai e volta a entrar
        self.state, self.until, self.dirty = state, (time.time() + secs if secs else 0), True
        self.call()

    # -- rato
    def local(self, x, y):
        ox, oy = self.origin()
        return (x - ox) / self.S - W / 2, (y - oy) / self.S - self.by       # relativo ao centro do botão

    def icon_at(self, x, y):
        if self.dock < 0.6 or abs(x) > 21:
            return None
        i = int((-y if self.up else y) - 24) // STEP
        return i if (-y if self.up else y) >= 24 and i < len(self.icons) else None

    def pressed(self, e):
        self.press = [e.x_root, e.y_root, self.cx, self.cy, False]
        self.wake()

    def dragged(self, e):
        p = self.press
        if p and (p[4] or abs(e.x_root - p[0]) + abs(e.y_root - p[1]) > 8):
            if not p[4]:
                p[4] = True
                self.dock_open, self.dock = False, 0.0
                if self.panel:
                    self.panel.close()
            self.cx, self.cy = p[2] + (e.x_root - p[0]) / self.S, p[3] + (e.y_root - p[1]) / self.S
            self.place()

    def place(self):
        x, y = self.origin()
        self.root.geometry(f"+{x}+{y}")
        self.dirty = True

    def released(self, e):
        p, self.press = self.press, None
        if not p:
            return
        if p[4]:
            self.settle(); self.place()
            self.pos_file.write_text(json.dumps([round(self.cx - 84), round(self.cy - 20)]))
            return
        x, y = self.local(e.x_root, e.y_root)
        i = self.icon_at(x, y)
        if i is not None:
            self.icons[i][2]()
        elif self.hover > 0.3 and self.on_arrow(x, y) and self.state == "rec":
            self.opens, self.hover = "side" if self.lay else "tall", 0.0
            self.on_opens and self.on_opens(self.opens)
        elif self.hover > 0.3 and self.on_arrow(x, y):
            self.dock_open = not self.dock_open
            if not self.dock_open and self.panel:
                self.panel.close()
        elif self.on_bar(x, y) and self.on_click:
            self.on_click()

    def watch(self):
        """O rato está por cima? Decide a seta e quando a linha se recolhe."""
        x, y = self.local(*sistema.cursor())
        near = self.on_bar(x, y) or (self.hover > 0.05 or self.dock_open) and self.on_arrow(x, y)
        if self.dock_open:
            v = -y if self.up else y
            near = near or (abs(x) < 26 and 0 < v < 30 + len(self.icons) * STEP)
        hot = self.icon_at(x, y)
        if hot != self.hot:
            self.hot, self.dirty = hot, True
        now = time.time()
        if near or (self.panel and self.panel.win):
            self.away = now
        if self.dock_open and now - self.away > 1.2:
            self.dock_open = False
        self.over = near
        shown = self.state == "rec" and near or self.state == "idle" and (near or self.dock_open)
        return float(shown), (1.0 if near and abs(x) < 20 and abs(y) < 22 else 0.0)

    def front(self, h):
        """O sistema avisa que mudou a janela em uso. Se nos deu o teclado, devolve-o: é lá que o texto deve cair."""
        if h not in self.own:
            self.last = h or self.last
        else:
            if not sistema.exists(self.last):
                self.last = sistema.behind(self.own)
            if self.last:
                sistema.activate(self.last)

    # -- animação
    def tick(self):
        again = 50                                   # um erro num fotograma não pára o botão
        try:
            again = self.step()
        finally:
            if again:
                self.root.after(again, self.tick)
            else:
                self.running = False

    def step(self):
        """Um fotograma. Devolve quando é o próximo (ms), ou 0 se já não há nada a mexer."""
        now = time.perf_counter()
        dt, self.t = min(0.05, now - self.t), now
        if self.changed and self.panel:
            self.changed = False
            self.panel.refresh()
        if self.until and time.time() > self.until:
            self.state, self.until, self.dirty = "idle", 0, True
        if self.wants and self.panel:
            view, self.wants = self.wants, None
            self.panel.reveal(view)
        if self.on_state:
            self.on_state()
        if self.state != "idle":
            lay = self.state == "rec" and self.tall()        # as mensagens escrevem-se sempre na horizontal
            if lay != self.lay:
                self.lay, self.dirty = lay, True
                self.rec = min(self.rec, 0.15)               # encolhe e volta a crescer para o outro lado
        hover, glow = self.watch()
        goal = (hover, float(self.dock_open), 0.0 if self.state == "idle" else 1.0, glow)
        old = (self.hover, self.dock, self.rec, self.glow)
        new = tuple(ease(a, b, dt, s) for a, b, s in zip(old, goal, (13, 11, 14, 16)))
        self.hover, self.dock, self.rec, self.glow = new
        moving = new != old
        if moving or self.dirty or self.state == "rec":
            self.dirty = False
            self.draw(dt)
        if moving or self.state == "rec" or self.over or self.dock_open or self.until or self.press:
            return 12 if moving else 66 if self.state == "rec" else 50
        return 0

    def sprite(self, key, size, draw):
        if key not in self.sprites:
            self.sprites[key] = shape((size[0], size[1]), draw)
        return self.sprites[key]

    def glyph(self, char, size, color):
        n, f = self.px(size * 2), font(self.px(size) * camada.AA, "icons")
        if char == "folder":
            k = n * camada.AA / 32
            pts = [(7, 23), (7, 9), (13.5, 9), (16, 12), (25, 12), (25, 23), (7, 23), (7, 20)]
            return self.sprite((char, size, color), (n, n), lambda d: d.line(
                [(a * k, b * k) for a, b in pts], fill=color, width=round(1.9 * k), joint="curve"))
        return self.sprite((char, size, color), (n, n), lambda d: d.text(
            (n * 2, n * 2), char, font=f, fill=color, anchor="mm"))

    def draw(self, dt=0.0):
        S, px = self.S, self.px
        im = Image.new("RGBA", self.layer.size)
        mx, my = W / 2 * S, self.by * S
        if self.dock > 0.01:
            self.draw_dock(im, mx, my)
        if self.hover > 0.01:
            r = px(26)
            disc = self.sprite("arrow", (r, r), lambda d: (
                d.ellipse((0, 0, r * 4 - 1, r * 4 - 1), fill=LINE), d.ellipse((5, 5, r * 4 - 6, r * 4 - 6), fill=BG),
                d.line([(r * 4 * a, r * 4 * b) for a, b in ((.32, .57), (.5, .40), (.68, .57))], fill="#ffffff",
                       width=round(7 * S), joint="curve")))
            dx, dy = self.arrow()
            if self.state == "rec":
                turn = {(-1, 0): 90, (1, 0): -90, (0, -1): 0, (0, 1): 180}[dx, dy]
            else:
                turn = 180 * self.dock if self.up else 180 * (1 - self.dock)
            far = (18 + 17 * self.hover) * S
            put(im, disc.rotate(turn, Image.BICUBIC), mx + dx * far, my + dy * far, self.hover)
        self.draw_pill(im, mx, my, dt)
        self.layer.push(im)

    def draw_pill(self, im, mx, my, dt):
        """A bola fica quieta e a barra cresce a partir dela: para o lado, para cima ou para baixo."""
        S, k, lay = self.S, self.rec, self.lay
        way = (-1 if self.up else 1) if lay else self.side()
        a, q = camada.AA * S, self.px(ROW) * camada.AA / 2            # q: meio da largura
        size = (self.px(LONG + 46), self.px(ROW))
        long = size[0] * camada.AA
        zero = 23 * a if way == 1 else long - 23 * a                  # onde fica a bola, ao comprido
        rec = self.state == "rec"
        if rec:
            self.beat = getattr(self, "beat", 0) + dt
            if self.beat > 0.045:
                self.beat = 0
                self.bars = self.bars[1:] + [min(1.0, self.level * 9)]

        def box(a0, a1, half):
            """Retângulo de a0 a a1 ao longo da barra, com half para cada lado."""
            p, r = sorted((zero + way * a0 * a, zero + way * a1 * a))
            return (q - half * a, p, q + half * a, r) if lay else (p, q - half * a, r, q + half * a)

        def paint(d):
            end, half = 17 + (LONG - 17) * k, 17 + 2 * k
            back = half
            d.rounded_rectangle(box(-back, end, half), half * a, fill=RED if self.filming else LINE)
            d.rounded_rectangle(box(-back + 1.1, end - 1.1, half - 1.1), half * a, fill=BG)
            if self.state in ("idle", "rec"):
                r = 9 + self.glow * (1 - k) * 1.6 - 4 * k
                d.ellipse(box(-r, r, r), fill=RED)
            if rec and k > 0.5:
                for n, b in enumerate(self.bars):
                    x, t = 21 + n * 7.6, (1.6 + b * 11) * min(1, (k - 0.5) * 2)
                    d.rounded_rectangle(box(x - 1.5, x + 1.5, t + 1.5), 1.5 * a, fill="#ffffff")
            if self.state not in ("idle", "rec") and k > 0.6:
                txt, col = {"busy": ("Writing…", "#ffffff"), "saved": ("Note saved", "#f7d774"), "error": ("Didn't work", "#ff7875")}[self.state]
                d.text((zero + way * (LONG - 19) / 2 * a, q), txt, font=font(round(14 * a)), fill=col, anchor="mm")
        mid = way * (size[0] / 2 - 23 * S)
        put(im, shape(size[::-1] if lay else size, paint), mx + (0 if lay else mid), my + (mid if lay else 0))

    def draw_dock(self, im, mx, my):
        S, px, k, n = self.S, self.px, self.dock, len(self.icons)
        sign = -1 if self.up else 1
        w, full = px(40), n * STEP * S
        tall = max(w, round(full * k))
        bar = shape((w, tall), lambda d: (
            d.rounded_rectangle((0, 0, w * 4 - 1, tall * 4 - 1), w * 2, fill=LINE),
            d.rounded_rectangle((4 * S, 4 * S, w * 4 - 1 - 4 * S, tall * 4 - 1 - 4 * S), w * 2, fill=BG)))
        put(im, bar, mx, my + sign * (24 * S + tall / 2), min(1, k * 2.5))
        for i, (char, name, _) in enumerate(self.icons):
            show = max(0.0, min(1.0, k * (n + 1.5) - i - 0.8))         # um a seguir ao outro
            y = my + sign * (24 + STEP * (i + 0.5) - 8 * (1 - show)) * S
            active = self.panel and self.panel.win and self.panel.view == name
            if (i == self.hot or active) and show > 0.9:
                r = px(32)
                put(im, self.sprite("hot", (r, r), lambda d: d.ellipse((0, 0, r * 4 - 1, r * 4 - 1), fill="#33363f")), mx, y)
            put(im, self.glyph(char, 15, RED if self.filming and i == n - 1 else "#ffffff" if i == self.hot or active else "#c9cbd2"), mx, y, show)
            if i == self.hot and show > 0.9 and not (self.panel and self.panel.win):
                f = font(px(13) * 4)
                tw, th = round(f.getlength(name) / 4) + px(18), px(26)
                tag = self.sprite(("tag", name), (tw, th), lambda d: (
                    d.rounded_rectangle((0, 0, tw * 4 - 1, th * 4 - 1), th * 2, fill=BG),
                    d.text((tw * 2, th * 2), name, font=f, fill="#ffffff", anchor="mm")))
                side = -1 if self.cx > self.sw / 2 else 1
                put(im, tag, mx + side * (px(26) + tw / 2), y)
