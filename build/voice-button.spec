# Monta a app sem precisar de Python: pyinstaller build/voice-button.spec
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

root = Path(SPECPATH).parent
sys.path.insert(0, str(root / "app"))
VERSION = next(l.split('"')[1] for l in (root / "app" / "pastas.py").read_text(encoding="utf-8").splitlines() if l.startswith("VERSION"))
MAC = sys.platform == "darwin"
a = Analysis(
    [str(root / "app" / "ditado.py")], pathex=[str(root / "app")],
    binaries=collect_dynamic_libs("ctranslate2"),
    datas=collect_data_files("faster_whisper") + [(str(root / "LICENSE"), "."), (str(root / "build" / "LICENSES.txt"), "."), (str(root / "app" / "icones"), "icones")],
    hiddenimports=["ditado", "bloco", "quadro", "local", "faster_whisper"] + (["keyring.backends.macOS"] if MAC else ["ecra", "notepad", "bandeja", "sempre"]),
    excludes=["av", "torch", "transformers", "huggingface_hub", "hf_xet", "scipy", "pandas", "matplotlib", "sympy", "IPython", "pytest"],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Voice Button", console=False, upx=False,
          icon=str(root / "build" / ("icon.icns" if MAC else "icon.ico")))
# No Windows as notas são outro programa, com o seu nome e o seu ícone; o conteúdo é o mesmo, por isso não ocupa a dobrar.
more = [] if MAC else [EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Notes", console=False, upx=False, icon=str(root / "app" / "icones" / "notes.ico"))]
coll = COLLECT(exe, *more, a.binaries, a.datas, name="Voice Button", upx=False)
if MAC:
    BUNDLE(coll, name="Voice Button.app", icon=str(root / "build" / "icon.icns"), bundle_identifier="pt.jaimesilva.voice-button", version=VERSION,
           info_plist={"LSUIElement": True, "NSHighResolutionCapable": True,
                       "NSMicrophoneUsageDescription": "Voice Button listens only while you record, to turn your voice into text."})
