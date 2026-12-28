"""Onde fica cada coisa. Tudo o que é da pessoa está numa só pasta, «Voice Button», na pasta de utilizador."""
import os, sys
from pathlib import Path

VERSION = "1.1.0"
APP = Path(__file__).parent
FROZEN = getattr(sys, "frozen", False)             # aberta pelo instalador, sem Python à parte
HOME = Path(os.environ.get("VOICE_BUTTON_HOME") or Path.home() / "Voice Button")
SETTINGS, MODELS = HOME / "Settings", HOME / "Models"


def command(*args):
    """Como abrir a app outra vez (ou o modelo local, num processo à parte). No Windows, as notas têm o seu próprio programa."""
    if FROZEN and args[:1] == ("--notes",):
        return [str(Path(sys.executable).with_name("Notes.exe")), *args[1:]]
    return [sys.executable, *args] if FROZEN else [sys.executable, str(APP / "ditado.py"), *args]


def write(path, text):
    """Troca o ficheiro de uma vez: uma falha a meio nunca o deixa cortado."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)
