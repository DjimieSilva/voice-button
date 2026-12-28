"""Modelo de voz neste computador, num processo à parte. Recebe uma linha JSON por áudio e devolve uma linha com o texto.
Fecha-se sozinho quando o botão se fecha. Só usa o processador: não precisa de placa gráfica."""
import base64, io, json, os, sys, types


def run(folder):
    # a biblioteca pede-os ao arrancar, mas aqui nunca são usados: o áudio já vem pronto e o modelo já está em disco
    sys.modules["torch"] = sys.modules["transformers"] = None                 # carregá-los custava mais de 25 s
    for name in ("av", "huggingface_hub"):
        sys.modules[name] = types.ModuleType(name)
    import soundfile as sf
    from faster_whisper import WhisperModel

    source, out = open(0, "rb", closefd=False), open(1, "wb", closefd=False)
    model = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4) // 2))
    for line in source:
        try:
            job = json.loads(line)
            sound, _ = sf.read(io.BytesIO(base64.b64decode(job["audio"])), dtype="float32")
            parts, _ = model.transcribe(sound, language=job["language"], beam_size=job["beam"], vad_filter=True)
            got = {"text": " ".join(p.text.strip() for p in parts)}
        except Exception as e:
            got = {"error": str(e)}
        out.write(json.dumps(got).encode() + b"\n")
        out.flush()
