"""Ubuntu desktop integration for PulseAudio and PipeWire-Pulse."""
import os
import selectors
import socket
import struct
import subprocess
import threading
from contextlib import ExitStack
from pathlib import Path
from tkinter import filedialog

from PIL import Image
from cloud_speech import open_channel

MODEL_SETTINGS = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "dialog/models.json"


def pactl(*args):
    return subprocess.check_output(["pactl", *args], text=True, timeout=4).strip()


def audio_devices():
    mics, loops = {}, {}
    try:
        for line in pactl("list", "short", "sources").splitlines():
            name = line.split()[1]
            group = loops if name.endswith(".monitor") else mics
            group[name] = {"index": name}
        return mics, loops, pactl("get-default-source"), pactl("get-default-sink") + ".monitor"
    except (OSError, subprocess.SubprocessError):
        return mics, loops, None, None


def stop_recorder(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    proc.stdout.close()


def capture_session(devices, stop, events):
    with ExitStack() as stack:
        selector = stack.enter_context(selectors.DefaultSelector())
        channels = []
        for device, label in devices:
            if stop.is_set():
                return
            channel = stack.enter_context(open_channel(label, events, stop))
            channels.append((device["index"], label, channel))
        for name, label, channel in channels:
            if stop.is_set():
                return
            proc = subprocess.Popen(
                ["parec", "--raw", "--format=s16le", "--channels=1", "--rate=16000",
                 "--latency-msec=80", "--device=" + name],
                stdout=subprocess.PIPE, bufsize=0)
            stack.callback(stop_recorder, proc)
            selector.register(proc.stdout, selectors.EVENT_READ, (label, channel, bytearray()))
            events.put(("ready", label))
        while not stop.is_set():
            for key, _ in selector.select(.05):
                label, channel, pending = key.data
                data = key.fileobj.read(3200)
                if not data:
                    raise RuntimeError(f"{label} · проверьте устройство в настройках звука.")
                pending.extend(data)
                if len(pending) >= 3200:
                    channel.feed(bytes(pending[:3200]))
                    del pending[:3200]
            for _, _, channel in channels:
                channel.tick()


def windows():
    return {"Выбрать при захвате": "portal", "Открыть файл снимка": "file"}


def capture_window(target, root):
    if target == "file":
        path = filedialog.askopenfilename(title="Выберите снимок для Codex",
                                          filetypes=[("Снимки", "*.png *.jpg *.jpeg")])
        if not path:
            return None
    else:
        from screenshot_portal import select_screenshot
        return select_screenshot(root)
    with Image.open(path) as image:
        image.thumbnail((2560, 1600))
        return image.convert("RGB")


class Presentation:
    def __init__(self, root, events, label):
        self.root = root
        self.closed = threading.Event()
        label.config(text="Linux · панель видна при показе экрана")
        root.bind_all("<F8>", lambda e: events.put(("global_hint", None)))
        events.put(("f8_status", True))
        if os.getenv("XDG_RUNTIME_DIR"):
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            # Linux abstract sockets disappear automatically when the process exits.
            try:
                self.sock.bind("\0codex-dialog-" + str(os.getuid()))
            except OSError:
                self.sock.close()
                return
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
            self.sock.setblocking(False)
            self.listen(events)

    def listen(self, events):
        if self.closed.is_set():
            self.sock.close()
            return
        try:
            data, credentials, _, _ = self.sock.recvmsg(32, socket.CMSG_SPACE(12))
            for level, kind, raw in credentials:
                if (level == socket.SOL_SOCKET and kind == socket.SCM_CREDENTIALS
                        and struct.unpack("3i", raw)[1] == os.getuid()
                        and data in (b"global_hint", b"toggle_window")):
                    events.put((data.decode(), None))
        except BlockingIOError:
            pass
        self.root.after(60, self.listen, events)

    def refresh(self):
        self.root.attributes("-topmost", True)

    def toggle(self):
        if self.root.state() == "withdrawn":
            self.root.deiconify()
            self.root.lift()
        else:
            self.root.withdraw()
