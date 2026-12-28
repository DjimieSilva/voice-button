"""Gravar o ecrã, muito leve: 960 de largura, 15 imagens por segundo, sem som. Quem trabalha é a placa gráfica, pelo ffmpeg. Só em Windows.
Nada corre enquanto não se grava. O vídeo fica legível mesmo que o computador se desligue a meio."""
import ctypes, shutil, subprocess, threading, time
from ctypes import wintypes as w

WIDTH, FPS, MAX_H = 960, 15, 3          # pára sozinho ao fim de MAX_H horas, para nunca ficar esquecido
QUIET = 0x08000000                      # sem janela. Prioridade normal de propósito: abaixo disso perdia imagens com o PC ocupado
GRAB = f"ddagrab=framerate={FPS}"
WAYS = [                                # da mais leve para a que serve em qualquer computador
    ["-init_hw_device", "d3d11va=d", "-filter_complex",
     f"{GRAB},hwmap=derive_device=qsv,vpp_qsv=w={WIDTH}:h=trunc(ih*{WIDTH}/iw/2)*2:format=nv12:out_range=limited:async_depth=1",
     "-c:v", "h264_qsv", "-async_depth", "1", "-low_power", "1", "-preset", "veryfast", "-b:v", "900k", "-maxrate", "1800k"],
    ["-filter_complex", f"{GRAB},hwdownload,format=bgra,scale={WIDTH}:-2:out_range=limited,format=yuv420p",
     "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28"],
]

k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateJobObjectW.restype = w.HANDLE
k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]


class Limits(ctypes.Structure):         # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [("times", ctypes.c_int64 * 2), ("flags", w.DWORD), ("sets", ctypes.c_size_t * 2), ("active", w.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
                ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


def leash():
    """Se a app fechar, seja como for, a gravação pára com ela."""
    job, lim = k.CreateJobObjectW(None, None), Limits(flags=0x2000)
    k.SetInformationJobObject(job, 9, ctypes.byref(lim), ctypes.sizeof(lim))
    return job


class Screen:
    def __init__(self, folder, on_change, log):
        self.folder, self.on_change, self.log = folder, on_change, log      # on_change(a gravar?, correu mal?)
        self.proc, self.path, self.way, self.job = None, None, 0, None
        self.lock = threading.Lock()

    def toggle(self):
        with self.lock:
            self.stop() if self.proc else self.start()

    def start(self):
        exe = shutil.which("ffmpeg")
        if not exe:
            self.log("gravar ecrã: falta o ffmpeg")
            return self.on_change(False, True)
        day = self.folder / time.strftime("%Y-%m-%d")
        day.mkdir(parents=True, exist_ok=True)
        self.path = day / (time.strftime("%H-%M-%S") + ".mp4")
        self.job = self.job or leash()
        self.proc = subprocess.Popen(
            [exe, "-hide_banner", "-loglevel", "error", "-nostats", "-y", *WAYS[self.way], "-g", str(FPS * 2), "-t", str(MAX_H * 3600),
             "-movflags", "+hybrid_fragmented+frag_keyframe", "-flush_packets", "1", str(self.path)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=QUIET)
        k.AssignProcessToJobObject(self.job, int(self.proc._handle))
        threading.Thread(target=self.watch, args=(self.proc, self.path, time.time()), daemon=True).start()
        self.on_change(True, False)

    def stop(self):
        p, self.proc = self.proc, None
        try:
            p.stdin.write(b"q"); p.stdin.flush()
        except OSError:
            pass
        try:
            p.wait(8)
        except subprocess.TimeoutExpired:
            p.kill()
        self.on_change(False, False)

    def watch(self, p, path, began):
        """Espera pelo fim. Se esta forma de gravar não servir neste computador, passa à seguinte."""
        said = p.stderr.read().decode("utf-8", "replace").strip()
        code = p.wait()
        if said:
            self.log("gravar ecrã:", said[-400:])
        with self.lock:
            if path.exists() and not path.stat().st_size:
                path.unlink()
            if self.proc is not p:                       # parou porque lhe pediram
                return
            self.proc = None
            if code and time.time() - began < 5 and self.way + 1 < len(WAYS):
                self.way += 1
                return self.start()
            self.on_change(False, bool(code))
