"""First launch of Dialog on Windows x64."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BASE = Path(sys.prefix).parent
VERSION = "0.177.3-win32-x64"
SHA512 = ("83f675d7433e34eec9374c5b4251a64795a74d62034a6cd179445f49e27a4fb4"
          "96f7a0cb41fbd81781962fc061e9ab07ae7008954607ba0cf8e16f4016cc087e")


def dependencies():
    requirements = Path("requirements.txt")
    marker = Path(sys.prefix) / "dialog.sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if marker.exists() and marker.read_text() == digest:
        return
    print("Installing Dialog dependencies...", flush=True)
    args = ["install", "--only-binary=:all:", "-r", str(requirements)]
    uv = Path(os.environ["UV"])
    if uv.exists():
        subprocess.run([uv, "--quiet", "--native-tls", "pip", *args, "--python", sys.executable], check=True)
    else:
        subprocess.run([sys.executable, "-m", "pip", *args], check=True)
    subprocess.run([sys.executable, "-c",
                    "import assistant; assistant.tk.Tk().destroy()"], check=True)
    marker.write_text(digest)


def codex():
    existing = shutil.which("codex.exe")
    if existing:
        return Path(existing)
    desktop = Path(os.environ["LOCALAPPDATA"]) / "OpenAI/Codex/bin"
    found = list(desktop.glob("*/codex.exe"))
    if found:
        return max(found, key=lambda p: p.stat().st_mtime)
    folder = BASE / VERSION
    if not folder.exists():
        print("Downloading Codex CLI...", flush=True)
        with tempfile.TemporaryDirectory(dir=BASE) as scratch:
            archive = Path(scratch) / "codex.tgz"
            subprocess.run(["curl.exe", "-fL", "--retry", "2", "--connect-timeout", "15",
                            "-o", archive, "https://registry.npmjs.org/@openai/codex/-/"
                            f"codex-{VERSION}.tgz"], check=True)
            with archive.open("rb") as source:
                if hashlib.file_digest(source, "sha512").hexdigest() != SHA512:
                    raise ValueError("Codex download failed integrity check")
            subprocess.run(["tar.exe", "-xf", archive, "-C", scratch], check=True)
            (Path(scratch) / "package").rename(folder)
    return next(folder.rglob("codex.exe"))


def main():
    dependencies()
    cli = codex()
    if "--setup" in sys.argv:
        return
    os.environ["PATH"] = str(cli.parent) + os.pathsep + os.environ["PATH"]
    for name in ("OPENAI_API_KEY", "CODEX_API_KEY"):
        os.environ.pop(name, None)
    status = subprocess.run([cli, "login", "status"], capture_output=True, timeout=30)
    if status.returncode or b"chatgpt" not in (status.stdout + status.stderr).lower():
        print("Sign in with ChatGPT in your browser.", flush=True)
        subprocess.run([cli, "login"], check=True)
    subprocess.Popen([Path(sys.executable).with_name("pythonw.exe"), "assistant.py"])


if __name__ == "__main__":
    main()
