# Parts made by others

The full licence texts travel inside the app, in `LICENSES.txt`, made by [build/licencas.py](build/licencas.py).

| Part | What for | Licence |
|---|---|---|
| [Python](https://www.python.org), Tcl/Tk | The language and the windows | PSF, Tcl/Tk (BSD style) |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Voice to text on your computer | MIT |
| [ONNX Runtime](https://onnxruntime.ai), Silero VAD | Skips silence | MIT |
| [tokenizers](https://github.com/huggingface/tokenizers) | Text pieces for the model | Apache 2.0 |
| [NumPy](https://numpy.org) | Numbers | BSD |
| [tqdm](https://github.com/tqdm/tqdm) | Used by faster-whisper | MPL 2.0 and MIT |
| [Pillow](https://python-pillow.github.io) | Drawing | MIT-CMU |
| [pyperclip](https://github.com/asweigart/pyperclip) | Clipboard | BSD |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice), PortAudio | Microphone | MIT |
| [soundfile](https://github.com/bastibe/python-soundfile), [libsndfile](https://github.com/libsndfile/libsndfile) | Audio files | BSD, LGPL 2.1 (a separate file you can replace) |
| [PyObjC](https://github.com/ronaldoussoren/pyobjc), [keyring](https://github.com/jaraco/keyring), certifi | Mac only | MIT, MIT, MPL 2.0 |
| [PyInstaller](https://pyinstaller.org) | Builds the app | GPL with an exception that lets the built app have any licence |

## Models

Not included. The app downloads the one you pick, always the same version, and checks it arrived whole.

| Model | From | Licence |
|---|---|---|
| Whisper tiny, base, small | [Systran](https://huggingface.co/Systran) (OpenAI's Whisper, converted) | MIT |
| Whisper turbo | [mobiuslabsgmbh](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) (OpenAI's Whisper, converted) | MIT |

Groq, OpenAI and Google Gemini are optional services with their own terms.
