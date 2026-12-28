"""O motor local em separado, com o que ele diz à vista. python tests/motor.py <fala.wav> <pasta do modelo>"""
import base64, json, subprocess, sys, time
from pathlib import Path

app = Path(__file__).resolve().parent.parent / "app" / "ditado.py"
job = json.dumps({"audio": base64.b64encode(Path(sys.argv[1]).read_bytes()).decode(), "language": None, "beam": 1}).encode() + b"\n"
t = time.time()
p = subprocess.Popen([sys.executable, "-X", "faulthandler", "-X", "importtime" if "--imports" in sys.argv else "utf8", str(app), "--local", sys.argv[2]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
for n in range(2):
    p.stdin.write(job); p.stdin.flush()
    said = p.stdout.readline().decode("utf-8", "replace").strip()
    print(f"{time.time() - t:.1f}s", said, flush=True); t = time.time()
    if not said:
        sys.exit(f"stopped, exit code {p.wait(20):#x}")
p.stdin.close(); print("exit", p.wait(20))
