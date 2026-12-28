"""Junta as licenças de tudo o que vai dentro da app montada. python build/licencas.py <ficheiro>"""
import sys, sysconfig
from importlib.metadata import distributions
from pathlib import Path

SKIP = {"pip", "setuptools", "wheel", "av", "huggingface-hub", "hf-xet", "pyflakes"}          # não vão na app
out = ["Voice Button includes the open source software below. Each part keeps its own licence.\n"]
for d in sorted(distributions(), key=lambda d: d.metadata["Name"].lower()):
    name = d.metadata["Name"]
    if name.lower().replace("_", "-") in SKIP:
        continue
    texts = [f for f in d.files or () if f.name.lower().startswith(("licen", "copying", "notice", "thirdparty", "third-party"))]
    kind = d.metadata.get("License-Expression") or next((c.split("::")[-1].strip() for c in d.metadata.get_all("Classifier") or () if c.startswith("License")), "") or (d.metadata.get("License") or "see its page").splitlines()[0]
    out.append(f"\n{'=' * 78}\n{name} {d.version}  ·  {kind}\n{d.metadata.get('Home-page') or next(iter(d.metadata.get_all('Project-URL') or ['']), '')}\n")
    out += [f.locate().read_text("utf-8", "replace") for f in texts if f.locate().is_file()]
py = next((p for p in (Path(sysconfig.get_paths()["stdlib"]) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt") if p.exists()), None)
out.append(f"\n{'=' * 78}\nPython {sys.version.split()[0]} and Tcl/Tk\nhttps://www.python.org\n" + (py.read_text("utf-8", "replace") if py else ""))
Path(sys.argv[1]).write_text("\n".join(out), encoding="utf-8")
print(len(out), "parts")
