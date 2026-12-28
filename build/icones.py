"""Desenha os ícones das duas apps: python build/icones.py (os ícones ao lado do relógio, no Windows)"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT, N = Path(__file__).parent.parent / "app" / "icones", 1024


def voice(d, small):
    d.ellipse((24, 24, N - 24, N - 24), fill="#ffffff")                    # o anel claro vê-se na barra escura; o disco escuro, na clara
    e = 100 if small else 76
    d.ellipse((e, e, N - e, N - e), fill="#17181c")
    r = 250 if small else 215
    d.ellipse((N / 2 - r, N / 2 - r, N / 2 + r, N / 2 + r), fill="#ff4d4f")


def notes(d, small):
    d.rounded_rectangle((40, 40, N - 40, N - 40), 190, fill="#e5bf4f")
    d.rounded_rectangle((70, 70, N - 70, N - 70), 165, fill="#f7d774")
    if small:                                                              # a 16 pontos o lápis é um borrão: três linhas leem-se melhor
        for y, x in ((300, 770), (510, 770), (720, 560)):
            d.rounded_rectangle((250, y - 46, x, y + 46), 46, fill="#2b2410")
    else:
        d.text((N / 2, N / 2), "\uE70B", font=ImageFont.truetype("C:/Windows/Fonts/segmdl2.ttf", 560), fill="#2b2410", anchor="mm")


OUT.mkdir(exist_ok=True)
for name, draw in (("voice", voice), ("notes", notes)):
    every = []
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        im = Image.new("RGBA", (N, N))
        draw(ImageDraw.Draw(im), size <= 32)
        every.append(im.resize((size, size), Image.LANCZOS))
    every[-1].save(OUT / f"{name}.ico", sizes=[i.size for i in every], append_images=every[:-1])
