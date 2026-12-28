"""A app já montada, sem Python: abre, e o modelo local responde. python tests/pacote.py <executável> <fala.wav> <pasta com o modelo tiny>"""
import base64, json, os, subprocess, sys, tempfile, time
from pathlib import Path

exe, wav, model = sys.argv[1:4]
home = Path(tempfile.mkdtemp())
t = time.time()
p = subprocess.Popen([exe, "--local", model], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
out, err = p.communicate(json.dumps({"audio": base64.b64encode(Path(wav).read_bytes()).decode(), "language": None, "beam": 1}).encode() + b"\n", timeout=90)
print("engine", round(time.time() - t, 1), "s", out.decode("utf-8", "replace"), err.decode("utf-8", "replace")[-1500:])
assert "dentist" in json.loads(out)["text"].lower()
if "--engine-only" not in sys.argv:
    p = subprocess.Popen([exe], env={**os.environ, "VOICE_BUTTON_HOME": str(home)})
    log = home / "Settings" / "log.txt"
    end = time.time() + 30
    while time.time() < end and not log.exists():
        time.sleep(.2)
    time.sleep(3)
    print("app log:", log.read_text("utf-8") if log.exists() else "none", "running:", p.poll() is None)
    ok = log.exists() and "arrancou" in log.read_text("utf-8") and p.poll() is None and (home / "Notes").is_dir()
    p.kill()
    assert ok
print("package ok")
