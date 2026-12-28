"""Desenho: formas lisas, letra, transparência. As janelas em si são do sistema (sistema/)."""
import functools, math

from PIL import Image, ImageDraw, ImageFont

import sistema

AA = 4


def inside(frame):
    """O rato ainda está dentro (passar para um filho também conta como sair, para o Tk)."""
    x, y = sistema.cursor()
    return (0 <= x - frame.winfo_rootx() < frame.winfo_width()) and (0 <= y - frame.winfo_rooty() < frame.winfo_height())


def ease(value, target, dt, speed=14):
    """Aproxima-se do alvo depressa e abranda no fim."""
    v = target + (value - target) * math.exp(-dt * speed)
    return target if abs(v - target) < 0.004 else v


@functools.lru_cache(64)
def font(px, kind="text"):
    return ImageFont.truetype(sistema.FILES[kind], px)


def shape(size, draw):
    """Desenha a 4x e reduz: contornos lisos."""
    im = Image.new("RGBA", (size[0] * AA, size[1] * AA))
    draw(ImageDraw.Draw(im))
    return im.convert("RGBa").reduce(AA).convert("RGBA")        # cor pré-multiplicada: sem halos


def faded(im, k):
    if k >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, k))))
    return im


def put(base, im, cx, cy, k=1.0):
    """Cola centrado em (cx, cy) com opacidade k."""
    if k > 0.01:
        x, y = round(cx - im.width / 2), round(cy - im.height / 2)
        cut = (max(0, -x), max(0, -y), min(im.width, base.width - x), min(im.height, base.height - y))
        if cut[2] > cut[0] and cut[3] > cut[1]:
            base.alpha_composite(faded(im, k), (max(0, x), max(0, y)), cut)
