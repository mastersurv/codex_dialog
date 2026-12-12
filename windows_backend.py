import audioop
import os
import queue
from contextlib import ExitStack
from pathlib import Path
from cloud_speech import open_channel
from window_privacy import Presentation
import pyaudiowpatch as pa
import win32gui
import win32process
from PIL import ImageGrab

MODEL_SETTINGS = Path(os.environ["LOCALAPPDATA"]) / "Dialog" / "models.json"


class AudioInput:
    def __init__(self, audio, device, label, cloud):
        self.label = label
        self.rate = int(device["defaultSampleRate"])
        self.channels = min(2, int(device["maxInputChannels"]))
        self.cloud = cloud
        self.state = None
        self.blocks = queue.Queue(maxsize=50)
        self.stream = audio.open(
            format=pa.paInt16, channels=self.channels, rate=self.rate,
            input=True, input_device_index=device["index"],
            frames_per_buffer=self.rate // 10, start=False,
            stream_callback=self.capture,
        )

    def capture(self, data, frame_count, timing, flags):
        try:
            self.blocks.put_nowait(data)
        except queue.Full:
            pass
        return None, pa.paContinue

    def process(self, data):
        if self.channels == 2:
            data = audioop.tomono(data, 2, .5, .5)
        data, self.state = audioop.ratecv(data, 2, 1, self.rate, 16000, self.state)
        self.cloud.feed(data)


def capture_session(devices, stop, events):
    # PortAudio initialisation, stream lifecycle and teardown share one owner.
    with ExitStack() as stack:
        audio = pa.PyAudio()
        stack.callback(audio.terminate)
        sources = []
        available = [audio.get_device_info_by_index(i) for i in range(audio.get_device_count())]
        for selected, label in devices:
            if stop.is_set():
                return
            matches = [d for d in available if d["name"] == selected["name"]
                       and d["isLoopbackDevice"] == selected["isLoopbackDevice"]
                       and d["hostApi"] == selected["hostApi"] and d["maxInputChannels"]]
            if not matches:
                raise RuntimeError(f"{label}: устройство недоступно. Проверьте подключение и перезапустите Диалог.")
            device = next((d for d in matches if d["index"] == selected["index"]), matches[0])
            cloud = stack.enter_context(open_channel(label, events, stop))
            try:
                source = AudioInput(audio, device, label, cloud)
            except OSError as exc:
                raise RuntimeError(f"{label}: {exc}") from exc
            stack.callback(source.stream.close)
            sources.append(source)
        for source in sources:
            if stop.is_set():
                return
            source.stream.start_stream()
            stack.callback(source.stream.stop_stream)
            events.put(("ready", source.label))
        while not stop.is_set():
            idle = True
            for source in sources:
                source.cloud.tick()
                try:
                    block = source.blocks.get_nowait()
                except queue.Empty:
                    continue
                idle = False
                source.process(block)
            if idle:
                stop.wait(.015)


def windows():
    found = {}
    def visit(hwnd, _):
        title = win32gui.GetWindowText(hwnd)
        if (title and win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd)
                and win32process.GetWindowThreadProcessId(hwnd)[1] != os.getpid()):
            found[f"{title}  ·  {hwnd:X}"] = hwnd
        return True
    win32gui.EnumWindows(visit, None)
    return found


def capture_window(hwnd, root):
    if not win32gui.IsWindow(hwnd) or win32gui.IsIconic(hwnd):
        raise ValueError("Выбранное окно закрыто или свёрнуто. Обновите список.")
    image = ImageGrab.grab(window=hwnd)
    if min(image.size) < 2 or all(lo == hi for lo, hi in image.convert("RGB").getextrema()):
        raise ValueError("Окно вернуло пустой кадр. Разверните окно или выберите другое.")
    image.thumbnail((2560, 1600))
    return image


def audio_devices():
    audio = pa.PyAudio()
    try:
        wasapi = audio.get_host_api_info_by_type(pa.paWASAPI)
        devs = [audio.get_device_info_by_index(i) for i in range(audio.get_device_count())]
        mics = {d["name"] + f' [{d["index"]}]': d for d in devs if d["hostApi"] == wasapi["index"] and d["maxInputChannels"] and not d["isLoopbackDevice"]}
        loops = {d["name"] + f' [{d["index"]}]': d for d in devs if d["isLoopbackDevice"]}
        default_mic = wasapi["defaultInputDevice"]
        default_out = next((d["name"] for d in devs if d["index"] == wasapi["defaultOutputDevice"]), None)
    finally:
        audio.terminate()
    return mics, loops, default_mic, default_out
