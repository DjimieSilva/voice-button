"""Modelos que passam voz a texto: na internet (API) ou neste computador (local).
As chaves ficam no cofre do sistema (Gestor de Credenciais ou Porta-chaves), nunca em ficheiros."""
import base64, hashlib, importlib.util, ipaddress, json, os, ssl, subprocess, threading, time, urllib.error, urllib.request
from urllib.parse import urlsplit

import pastas, sistema
from sistema import drop_key, save_key, saved_key

TIMEOUT_S = 9
IDLE_S = 300            # o modelo local sai da memória ao fim de 5 min sem uso
AGENT = {"User-Agent": "voice-button"}

# id: (nome, endereço, variável de ambiente, onde se cria a chave)
PROVIDERS = {
    "groq": ("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "https://console.groq.com/keys"),
    "openai": ("OpenAI", "https://api.openai.com/v1", "OPENAI_API_KEY", "https://platform.openai.com/api-keys"),
    "gemini": ("Google Gemini", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY", "https://aistudio.google.com/apikey"),
}
# "serviço/modelo": (nome, explicação)
API = {
    "groq/whisper-large-v3": ("Whisper large v3", "Accurate. Best with accents"),
    "groq/whisper-large-v3-turbo": ("Whisper large v3 turbo", "A little quicker, a few more mistakes"),
    "openai/gpt-transcribe": ("GPT Transcribe", "OpenAI's own model"),
    "gemini/gemini-flash-latest": ("Gemini Flash", "Also cleans up hesitations"),
}
# "local/nome": (nome, explicação, MB, onde está, versão exata, impressão digital do modelo). Do mais leve para o mais pesado.
LOCAL = {
    "local/tiny": ("Whisper tiny", "80 MB. For old computers, many mistakes", 78, "Systran/faster-whisper-tiny",
                   "d90ca5fe260221311c53c58e660288d3deb8d356", "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1"),
    "local/base": ("Whisper base", "150 MB. Light, some mistakes", 148, "Systran/faster-whisper-base",
                   "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66", "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
    "local/small": ("Whisper small", "490 MB. Good balance", 486, "Systran/faster-whisper-small",
                    "536b0662742c02347bc0e980a01041f333bce120", "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
    "local/large-v3-turbo": ("Whisper turbo", "1.6 GB. Best, needs a strong computer", 1622, "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
                             "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da"),
}
SPEED = {}              # segundos de espera por segundo de fala, medidos neste computador


def recommended():
    """O modelo local que este computador aguenta bem, pelos núcleos e pela memória.
    Medido com 2 núcleos e 8 GB, para 6,6 s de fala: tiny 0,9 s, base 2,1 s, small 6,1 s."""
    cores, gb = os.cpu_count() or 2, sistema.memory_gb()
    if gb < 3.5 or cores < 2:
        return "local/tiny"
    if cores <= 4 or gb < 7:
        return "local/base"
    return "local/large-v3-turbo" if cores >= 16 and gb > 15 else "local/small"


def lighter(model):
    """O modelo abaixo deste, se este se mostrou lento aqui (mais espera do que fala)."""
    every = list(LOCAL)
    n = every.index(model) if model in every else 0
    return every[n - 1] if n and SPEED.get(model, 0) > 1 else None


def web(req, timeout):
    """Abre um endereço. No Mac, os certificados vêm com a app."""
    if web.safe is None:
        if sistema.NAME == "mac":
            import certifi
            web.safe = ssl.create_default_context(cafile=certifi.where())
        else:
            web.safe = ssl.create_default_context()
    return urllib.request.urlopen(req, timeout=timeout, context=web.safe)


web.safe = None
PROMPT = (
    "Transcribe this audio in the language it is spoken in (for Portuguese, European Portuguese); do not translate. "
    "Write exactly what is said, with correct punctuation and capitals. "
    "Drop only hesitations (um, uh, ãã, hum) and accidental repetitions. "
    "Keep names of apps and brands as they were said. "
    "Return only the transcribed text, with no quotes or comments. If there is no speech, return nothing."
)


# -- chaves
def key(name):
    """A chave guardada aqui ou, se não houver, a da variável de ambiente. Lida a cada uso: trocar não obriga a reiniciar."""
    got = saved_key(name)
    return got if got or name not in PROVIDERS else sistema.env_key(PROVIDERS[name][2])


def works(name, value):
    """Pergunta ao serviço se a chave serve, sem gastar nada."""
    head = {"x-goog-api-key": value} if name == "gemini" else {"Authorization": "Bearer " + value}
    try:
        web(urllib.request.Request(PROVIDERS[name][1] + "/models", headers={**head, **AGENT}), 8).close()
        return True
    except (OSError, ValueError):
        return False


# -- o que existe
def servers(cfg):
    return {"server/" + s["url"] + "|" + s["model"]: s for s in cfg["servers"]}


def near(url):
    """O endereço é deste computador ou da rede de casa?"""
    host = urlsplit(url).hostname or ""
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return host == "localhost" or host.endswith(".local")


def is_local(model):
    return model.startswith("local/") or model.startswith("server/") and near(model[7:].split("|")[0])


def name(model):
    """O nome, sempre com (local) ou (API)."""
    known = (API.get(model) or LOCAL.get(model) or (model.split("|")[-1].split("/", 1)[-1],))[0]
    return f"{known} ({'local' if is_local(model) else 'API'})"


def folder(model):
    return pastas.MODELS / model.split("/", 1)[1]


def ready(model, cfg):
    kind = model.split("/")[0]
    if kind == "local":
        return model in LOCAL and importlib.util.find_spec("faster_whisper") is not None and (folder(model) / "ready").exists()
    return model in servers(cfg) if kind == "server" else kind in PROVIDERS and bool(key(kind))


# -- transcrever
def transcribe(flac, cfg, log):
    """Usa o modelo escolhido. Se for API e falhar, tenta os outros recentes que também sejam API.
    Um modelo local nunca passa para a internet: quem o escolhe pode querer que a voz não saia daqui."""
    first = cfg["model"]
    line = [first] + ([] if is_local(first) else [m for m in cfg["recent"] if m != first and not is_local(m) and ready(m, cfg)])
    last = None
    for m in line:
        t = time.time()
        try:
            text = one(m, flac, cfg).strip()
            log(f"{m} {time.time() - t:.1f}s")
            return text
        except Exception as e:
            last = e
            log(f"{m} falhou: {getattr(e, 'read', lambda: b'')()[:300] or e}")
    raise last


def one(model, flac, cfg):
    kind, _, rest = model.partition("/")
    lang = None if cfg["language"] == "auto" else cfg["language"]
    if kind == "local":
        return LOCAL_ENGINE.ask(rest, flac, lang)
    if kind == "gemini":
        return gemini(rest, flac, lang)
    if kind == "server":
        s = servers(cfg)[model]
        return openai_like(s["url"], key("server:" + s["url"]), s["model"], flac, lang)
    return openai_like(PROVIDERS[kind][1], key(kind), rest, flac, lang)


def openai_like(base, secret, model, flac, lang):
    """Groq, OpenAI e quase todos os servidores próprios falam este formato."""
    extra = {"response_format": "json"}
    if "whisper" in model:
        extra["temperature"] = "0"
    if lang:
        extra["language"] = lang
    try:
        return post(base, secret, {"model": model, **extra}, flac)
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        return post(base, secret, {"model": model}, flac)          # não gostou de um dos extras


def post(base, secret, fields, flac):
    b, nl = "----voice" + str(time.time_ns()), "\r\n"
    body = b"".join(f'--{b}{nl}Content-Disposition: form-data; name="{k}"{nl}{nl}{v}{nl}'.encode() for k, v in fields.items())
    body += (f'--{b}{nl}Content-Disposition: form-data; name="file"; filename="a.flac"{nl}'
             f"Content-Type: audio/flac{nl}{nl}").encode() + flac + f"{nl}--{b}--{nl}".encode()
    head = {"Content-Type": f"multipart/form-data; boundary={b}", **AGENT}
    if secret:
        head["Authorization"] = "Bearer " + secret
    wait = (60 if near(base) else TIMEOUT_S) + len(flac) / 100_000
    with web(urllib.request.Request(base.rstrip("/") + "/audio/transcriptions", body, head), wait) as r:
        return json.load(r)["text"]


def gemini(model, flac, lang):
    said = PROMPT + (f" The language is: {lang}." if lang else "")
    body = {"contents": [{"parts": [{"text": said}, {"inline_data": {"mime_type": "audio/flac", "data": base64.b64encode(flac).decode()}}]}],
            "generationConfig": {"temperature": 0}}
    req = urllib.request.Request(f"{PROVIDERS['gemini'][1]}/models/{model}:generateContent", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": key("gemini")})
    with web(req, 20 + len(flac) / 100_000) as r:
        parts = json.load(r)["candidates"][0]["content"].get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


# -- neste computador
class Engine:
    """O modelo local corre num processo à parte (local.py): só ocupa memória enquanto se usa.
    Com prioridade normal: abaixo disso, num computador ocupado, a pessoa ficava minutos à espera."""
    def __init__(self):
        self.proc, self.model, self.timer, self.lock = None, "", None, threading.Lock()

    def start(self, model):
        if self.proc and self.proc.poll() is None and self.model == model:
            return
        self.stop()
        self.model = model
        self.proc = subprocess.Popen(pastas.command("--local", str(folder("local/" + model))), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **sistema.HIDDEN)

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            p.kill(); p.wait()
            p.stdin.close(); p.stdout.close()

    def rest(self):
        if self.lock.acquire(blocking=False):            # ocupado: o pedido em curso volta a marcar a hora
            try:
                self.stop()
            finally:
                self.lock.release()

    def later(self):
        if self.timer:
            self.timer.cancel()
        self.timer = threading.Timer(IDLE_S, self.rest)
        self.timer.daemon = True
        self.timer.start()

    def warm(self, model):
        """Carrega o modelo enquanto a pessoa ainda está a falar."""
        with self.lock:
            self.start(model)
        self.later()

    def ask(self, model, flac, lang):
        with self.lock:
            try:
                out = self.once(model, flac, lang)
            except OSError:                               # o processo caiu: abre outro, uma vez
                out = self.once(model, flac, lang)
        self.later()
        if "error" in out:
            raise RuntimeError(out["error"])
        return out["text"]

    def once(self, model, flac, lang):
        self.start(model)
        guard = threading.Timer(120 + len(flac) / 4000, self.proc.kill)           # nunca fica preso para sempre
        guard.start()
        try:
            job = {"audio": base64.b64encode(flac).decode(), "language": lang, "beam": 1 if (os.cpu_count() or 2) <= 4 else 5}
            self.proc.stdin.write(json.dumps(job).encode() + b"\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        finally:
            guard.cancel()
        if not line:
            code = self.proc.wait(10)
            self.stop()
            raise OSError(f"the local model stopped ({code})")
        return json.loads(line)


LOCAL_ENGINE = Engine()


def warm(cfg):
    if cfg["model"].startswith("local/"):
        threading.Thread(target=LOCAL_ENGINE.warm, args=(cfg["model"][6:],), daemon=True).start()


def install(model, say, log):
    """Descarrega o modelo do Hugging Face, sempre a mesma versão, e confirma que chegou inteiro. Só corre a pedido.
    say(percentagem). Se falhar a meio, a próxima vez continua de onde ficou."""
    _, _, size, repo, version, seal = LOCAL[model]
    to = folder(model)
    to.mkdir(parents=True, exist_ok=True)
    names = ["config.json", "tokenizer.json", "vocabulary.json" if "turbo" in model else "vocabulary.txt", "model.bin"]
    if "turbo" in model:
        names.insert(0, "preprocessor_config.json")
    try:
        for name in names:
            if not (to / name).exists():
                fetch(f"https://huggingface.co/{repo}/resolve/{version}/{name}", to / name, seal if name == "model.bin" else "",
                      lambda done: say(min(99, round(done / 10_000 / size))))
        (to / "ready").touch()
        return True
    except (OSError, ValueError) as e:
        log(f"{model}: não descarregou: {e}")
        return False


def fetch(url, path, seal, say):
    part = path.with_name(path.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={**AGENT, **({"Range": f"bytes={have}-"} if have else {})})
    try:
        r = web(req, 30)
    except urllib.error.HTTPError as e:
        if e.code != 416:                                 # 416: já estava tudo, faltava só confirmar
            raise
        r = None
    if r:
        with r, open(part, "ab" if r.status == 206 else "wb") as f:
            left, last = int(r.headers.get("Content-Length") or 0), 0
            while block := r.read(1 << 18):
                f.write(block)
                left -= len(block)
                if time.time() - last > 0.5:
                    last = time.time()
                    say(f.tell())
            if left > 0:
                raise ValueError("a ligação caiu a meio")
    if seal:
        with open(part, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != seal:
                part.unlink()
                raise ValueError("o ficheiro não chegou inteiro")
    part.replace(path)
