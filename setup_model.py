import shutil
import hashlib
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent / "runtime"
root.mkdir(exist_ok=True)
name = "vosk-model-small-ru-0.22"
if not (root / name / "am/final.mdl").is_file():
    with tempfile.TemporaryDirectory(dir=root) as staging:
        archive = Path(staging) / "model.zip"
        urllib.request.urlretrieve(f"https://alphacephei.com/vosk/models/{name}.zip", archive)
        with zipfile.ZipFile(archive) as package:
            package.extractall(staging)
        shutil.move(Path(staging) / name, root / name)


def download(url, destination, checksum):
    subprocess.run(["curl.exe", "-fsSL", "--retry", "3", "-o", str(destination), url], check=True)
    with destination.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {destination.name}")


engine = root / "whisper"
engine.mkdir(exist_ok=True)
# Explorer launches do not inherit the Codex runtime's DLL search path.
runtime_dir = Path(sys.base_prefix).parent / "native/jxrlib/jxrlib/bin"
libraries = ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "vcomp140.dll")
if all((runtime_dir / name).is_file() for name in libraries):
    for library in libraries:
        if not (engine / library).exists():
            shutil.copyfile(runtime_dir / library, engine / library)
with tempfile.TemporaryDirectory(dir=root) as staging:
    archive = Path(staging) / "whisper.zip"
    if not (engine / "whisper-cli.exe").exists():
        download("https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip",
                 archive, "ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b")
        with zipfile.ZipFile(archive) as package:
            for entry in package.namelist():
                filename = Path(entry).name
                if filename.endswith(".dll") or filename == "whisper-cli.exe":
                    (engine / filename).write_bytes(package.read(entry))
    if not (engine / "small.bin").exists():
        model = Path(staging) / "small.bin"
        download("https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin",
                 model, "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb")
        model.replace(engine / model.name)
