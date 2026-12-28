"""A app já montada, sem Python: abre, e o modelo local responde. python tests/pacote.py <executável> <fala.wav> <pasta com o modelo tiny>"""
import base64, json, os, subprocess, sys, tempfile, time
from pathlib import Path

exe, wav, model = sys.argv[1:4]
home = Path(tempfile.mkdtemp())
ask = json.dumps({"audio": base64.b64encode(Path(wav).read_bytes()).decode(), "language": None, "beam": 1}).encode() + b"\n"
stuck = 0
for turn in range(6):                                # várias vezes: uma falha rara também conta
    t = time.time()
    p = subprocess.Popen([exe, "--local", model], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = p.communicate(ask, timeout=40)
    except subprocess.TimeoutExpired:
        stuck += 1
        print("STUCK", turn, flush=True)
        if sys.platform == "darwin":                 # onde ficou parado
            subprocess.run("ps -Ao pid,ppid,stat,%cpu,etime,command | grep 'Voice Butto[n]'; sudo -n sample " + str(p.pid) + " 2 -file /tmp/s.txt; head -c 9000 /tmp/s.txt",
                           shell=True, timeout=60)
        subprocess.run(["kill", "-9", str(p.pid)]) if os.name != "nt" else p.kill()
        if stuck == 2:
            sys.exit("stuck twice")
        continue
    print("engine", round(time.time() - t, 1), "s", p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")[-1500:], flush=True)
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
    if os.name == "nt":                              # no Windows as notas são outro programa
        seen = subprocess.run(["tasklist", "/fi", "imagename eq Notes.exe"], capture_output=True, text=True).stdout
        print("notes app:", "Notes.exe" in seen)
        ok = ok and "Notes.exe" in seen
        subprocess.run(["taskkill", "/f", "/im", "Notes.exe"], capture_output=True)
    p.kill()
    assert ok
assert not stuck, f"{stuck} stuck"
print("package ok")
