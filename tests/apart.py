"""Windows: a voz e as notas como duas apps verdadeiras, numa pasta à parte. Abrem, voltam se morrerem, ficam fechadas a pedido.
Não mexe no rato nem no teclado. python tests/apart.py"""
import os, sys, tempfile, time
from pathlib import Path

HOME = Path(tempfile.mkdtemp()) / "Voice Button"
os.environ["VOICE_BUTTON_HOME"] = str(HOME)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import bandeja, pastas, sempre as S

pastas.SETTINGS.mkdir(parents=True)
bad = []
pid = lambda who: int((S.DIR / f"process-{who}.txt").read_text())
kill = lambda who: os.kill(pid(who), 9)
tray = lambda who: bandeja.u.FindWindowW(bandeja.window(who), None)


def check(name, ok):
    print("ok  " if ok else "FAIL", name, flush=True)
    ok or bad.append(name)


def until(fn, secs=20):
    end = time.time() + secs
    while time.time() < end:
        try:
            if fn():
                return True
        except (OSError, ValueError):               # ainda a escrever
            pass
        time.sleep(.05)
    return False


def back(who, old):
    return until(lambda: pid(who) != old and S.running(who) and (who == "guardian" or tray(who)))


try:
    S.launch("voice")
    check("the first time opens both", until(lambda: tray("voice") and tray("notes")))
    time.sleep(1)
    check("no guardian until asked", not S.running("guardian"))
    old = pid("notes"); kill("notes"); time.sleep(2.5)
    check("without Always on, it stays closed", not S.running("notes"))
    (S.DIR / "for-notes").mkdir(exist_ok=True); (S.DIR / "for-notes" / "1.txt").write_text("the spare key is with Ana", encoding="utf-8")
    kill("voice"); time.sleep(.5)
    for a in S.APPS:
        S.change(a, always=True)
    S.start(S.GUARD, "--login")
    check("at login both open", until(lambda: tray("voice") and tray("notes")))
    check("a note spoken while Notes was closed is there", until(lambda: list((HOME / "Notes").glob("*spare key*"))))
    time.sleep(1.5)
    for who in ("voice", "notes", "guardian"):
        old, t = pid(who), time.time(); kill(who)
        check(f"{who} comes back", back(who, old)); print("     ", round(time.time() - t, 1), "s"); time.sleep(1)
    S.change("notes", open=False); kill("notes"); time.sleep(2.5)
    check("closed on purpose, it stays closed", not S.running("notes") and S.running("voice"))
finally:
    for a in S.APPS:
        S.change(a, always=False)
    for _ in range(4):
        for who in ("guardian", "voice", "notes"):
            try:
                S.running(who) and kill(who)
            except (OSError, ValueError):
                pass
        time.sleep(.4)
for f in ("log.txt", "log-notes.txt"):
    text = (S.DIR / f).read_text("utf-8") if (S.DIR / f).exists() else "missing"
    print("----", f + "\n" + text[-1200:]); "erro" in text and bad.append("errors in " + f)
print("RESULT", "all ok" if not bad else "failed: " + ", ".join(bad))
sys.exit(bool(bad))
