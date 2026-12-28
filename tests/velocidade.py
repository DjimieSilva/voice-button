"""Quanto demora cada modelo local neste computador. python tests/velocidade.py <fala.wav> (usa os que já estiverem descarregados)"""
import os, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import modelos
import soundfile as sf

raw, secs = Path(sys.argv[1]).read_bytes(), sf.info(sys.argv[1]).duration
print(f"{os.cpu_count()} cores, {modelos.sistema.memory_gb():.0f} GB, recommended {modelos.recommended()}, speech {secs:.1f}s")
for m in ["local/" + n for n in sys.argv[2:]] or modelos.LOCAL:
    if modelos.ready(m, {}):
        t = time.time(); modelos.LOCAL_ENGINE.ask(m[6:], raw, None); a = time.time()
        text = modelos.LOCAL_ENGINE.ask(m[6:], raw, None)
        print(f"{m}: first {a - t:.1f}s, then {time.time() - a:.1f}s  {text}", flush=True)
modelos.LOCAL_ENGINE.stop()
