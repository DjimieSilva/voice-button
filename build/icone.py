"""Desenha o ícone da app: a bola vermelha e a barra da voz. python build/icone.py"""
from pathlib import Path
from PIL import Image, ImageDraw

n = 1024
im = Image.new("RGBA", (n, n)); d = ImageDraw.Draw(im)
d.rounded_rectangle((60, 60, 964, 964), 210, fill="#17181c")
d.ellipse((170, 392, 410, 632), fill="#ff4d4f")
for i, h in enumerate((90, 210, 330, 180, 270, 110)):
    x = 480 + i * 70
    d.rounded_rectangle((x, 512 - h / 2, x + 34, 512 + h / 2), 17, fill="white")
here = Path(__file__).parent
im = im.resize((512, 512), Image.LANCZOS)
im.save(here / "icon.png"); im.save(here / "icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]); im.save(here / "icon.icns")
