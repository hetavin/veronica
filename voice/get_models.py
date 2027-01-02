"""Downloads the models of the voice test into voice/models (about 420 MB, once). Each file is checked before it is opened.
    python voice/get_models.py                 all of them
    python voice/get_models.py sherpa voice    only these: vosk, sherpa, voice"""
import hashlib, shutil, sys, tarfile, urllib.request, zipfile
from pathlib import Path

MODELS = Path(__file__).resolve().parent / "models"
SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
# name: (the folder, where it comes from, its SHA-256)
ALL = {
    "vosk": ("vosk-model-small-en-us-0.15", "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip", "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"),
    "sherpa": ("sherpa-onnx-streaming-zipformer-en-2023-06-26", SHERPA + "asr-models/sherpa-onnx-streaming-zipformer-en-2023-06-26.tar.bz2", "639e25b578e9e997131402199419c13a941f8e4e198e2da1ce57dbf5cf401282"),
    "voice": ("vits-piper-en_US-amy-low", SHERPA + "tts-models/vits-piper-en_US-amy-low.tar.bz2", "c70f5284a09a7fd4ed203b39b2ff51cac1432b422b852eb647b481dade3cf639"),
}


def folder(name):
    """Where the model is. Says what to do if it is not there"""
    path = MODELS / ALL[name][0]
    if not path.is_dir():
        sys.exit(f"The model \"{name}\" is not here yet. Please run: python voice/get_models.py {name}")
    return path


def get(name):
    there, url, right = ALL[name]
    if (MODELS / there).is_dir():
        return print(f"{name}: already here")
    new = MODELS / f"new_{name}"                             # only a whole model gets the real name
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    packed = new / url.rsplit("/", 1)[1]
    print(f"{name}: downloading {packed.name} ...", flush=True)
    with urllib.request.urlopen(url, timeout=60) as r, open(packed, "wb") as f:
        shutil.copyfileobj(r, f)
    with open(packed, "rb") as f:
        found = hashlib.sha256()
        while block := f.read(1 << 20):
            found.update(block)
    if found.hexdigest() != right:
        shutil.rmtree(new)
        sys.exit(f"{name}: this is not the file I expected (SHA-256 {found.hexdigest()}). I did not open it.")
    if packed.suffix == ".zip":
        with zipfile.ZipFile(packed) as z:
            z.extractall(new)
    else:
        with tarfile.open(packed) as t:
            t.extractall(new, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    (new / there).rename(MODELS / there)
    shutil.rmtree(new)
    print(f"{name}: ready")


if __name__ == "__main__":
    names = sys.argv[1:] or list(ALL)
    if set(names) - set(ALL):
        sys.exit(f"Only these: {', '.join(ALL)}")
    for n in names:
        get(n)
