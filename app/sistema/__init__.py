"""Tudo o que depende do sistema, com os mesmos nomes nos dois lados: windows.py e mac.py.
O resto da app não sabe em que computador está. Para outro sistema, basta um ficheiro novo com estes nomes."""
import sys

if sys.platform == "win32":
    from .windows import *
elif sys.platform == "darwin":
    from .mac import *
else:
    raise SystemExit("Voice Button runs on Windows and macOS.")
