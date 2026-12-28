"""Sem janelas: ordem das notas, lixo, nomes, arrumação, teclas e horas. python tests/logic.py"""
import json, os, sys, tempfile, time
from pathlib import Path

d = Path(tempfile.mkdtemp())
os.environ["VOICE_BUTTON_HOME"] = str(d)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import arrumar, avisos, modelos, notas, sistema, teclas

# notas
f = d / "Notes"; f.mkdir()
N = ["Quick notes", "Ideas", "To do", "Done"]
for n in "abcd":
    (f / f"{n}.md").write_text(n)
s = notas.Columns(d / "c.json", N); b = notas.Book(f, s)
b.move(["a.md", "b.md", "c.md"], 2); assert s.order(b.names()) == ["a.md", "b.md", "c.md", "d.md"] or s.order(b.names())[-1] != "a.md"
b.move(["c.md"], 2, before="a.md"); assert s.order(["a.md", "b.md", "c.md"]) == ["c.md", "a.md", "b.md"]
b.move(["c.md"], 2, after="b.md"); assert s.order(["a.md", "b.md", "c.md"]) == ["a.md", "b.md", "c.md"]
assert notas.Columns(d / "c.json", N).where == s.where
before = dict(s.where)
done = b.trash([f / "b.md", f / "a.md"]); assert not (f / "b.md").exists() and len(list((d / "Trash").iterdir())) == 2 and len(b.binned()) == 2
b.restore(done); assert (f / "b.md").read_text() == "b" and s.where == before
p = b.rename(f / "a.md", "New: name?"); assert p.name == "New name.md" and s.get(p.name) == 2
q, r = notas.save(f, "Call Ana. Tomorrow"), notas.save(f, "Call Ana. Tomorrow"); assert q != r and notas.title(q) == "Call Ana"
(d / "c.json").write_text("{broken"); s.seen = None; s.sync(); assert (d / "c.broken.json").exists()
print("notes ok")

# arrumar: desligado não sai nada daqui
jobs = []; ib = arrumar.Inbox(b, d / "Names.txt", lambda: "x", lambda: None, lambda *a: None); ib.show = jobs.append
arrumar.ask = lambda *a: 1 / 0
ib.on = lambda: False
p = notas.save(f, "stays here"); ib.sent(p); time.sleep(.05); assert ib.job.state == "saved" and not ib.done
ib.on = lambda: True
arrumar.ask = lambda t, n, k: arrumar.check(json.dumps({"kind": "todo", "title": "Call Ana Silva", "text": "Call Ana Silva tomorrow"}), t)


def go(text, mid=None):
    ib.sent(notas.save(f, text))
    while not ib.done:
        time.sleep(.005)
    if mid:
        mid(ib.job.path)
    ib.drain()
    return ib.job


j = go("call ana tomorrow"); assert j.state == "tidied" and s.get(j.path.name) == 2 and "Ana Silva" in j.path.read_text("utf-8")
ib.undo(j); assert j.path.read_text("utf-8").strip() == "call ana tomorrow"
j = go("call ana tomorrow", lambda p: p.write_text("changed")); assert j.path.read_text() == "changed" and j.state == "saved"
assert arrumar.expand("ana and Ana Silva, ANA!", ["Ana = Ana Silva"]) == "Ana Silva and Ana Silva, Ana Silva!"
print("tidy ok")

# teclas
code = {n: c for c, n in sistema.NAMES.items()}
Z, Y, C, CT = code["z"], code["y"], sistema.CODE["ctrl"], ("ctrl",)
sent, fired = [], []; teclas.send = sent.append
K = teclas.Keys(lambda fn: fn()); K.hook = lambda: None
K.set([("ctrl+z z", lambda: fired.append("zz")), ("f8", lambda: fired.append("f8")), ("nope+?", None)]); assert len(K.binds) == 2
tap = lambda c, m: (K.key(c, True, m), K.key(c, False, m))
K.key(C, True, ()); assert tap(Z, CT) == (True, True) and tap(Z, CT) == (True, True) and fired == ["zz"] and not sent; K.key(C, False, ())
K.key(C, True, ()); tap(Z, CT); K.key(C, False, CT); assert sent.pop()[1:3] == [(Z, 0), (Z, 2)] and not sent           # um toque: desfaz na mesma
assert tap(Z, ()) == (False, False) and tap(Y, CT) == (False, False) and tap(code["f8"], ()) == (True, True) and fired == ["zz", "f8"]
for t in ("ctrl+z z", "f8", "ctrl+shift+1", "ctrl+shift+a"):
    assert teclas.write(*teclas.parse(t)) == t
assert teclas.problem(CT, Z, False) and not teclas.problem(CT, Z, True)
print("keys ok")

# horas, modelos, cofre
assert avisos.minutes("1h30") == 90 and avisos.minutes("45") == 45 and avisos.clock("25:00", 0) is None and avisos.clock("6pm", 1)
assert modelos.recommended() in modelos.LOCAL and modelos.is_local("server/http://localhost:1/v1|x") and not modelos.is_local("server/https://example.com/v1|x")
modelos.SPEED["local/small"] = 3; assert modelos.lighter("local/small") == "local/base" and modelos.lighter("local/tiny") is None
if "--no-vault" not in sys.argv:
    sistema.save_key("test-only", "abc"); assert sistema.saved_key("test-only") == "abc"; sistema.drop_key("test-only"); assert sistema.saved_key("test-only") == ""
print("rest ok")
