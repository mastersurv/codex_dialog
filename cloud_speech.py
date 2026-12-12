import audioop
import json
import threading
import time
from collections import deque
from contextlib import contextmanager

import win32cred
from websockets.sync.client import connect

URL = ("wss://api.deepgram.com/v1/listen?model=nova-3&language=ru"
       "&encoding=linear16&sample_rate=16000&channels=1&smart_format=true"
       "&interim_results=true&endpointing=500")


def save_key(key):
    win32cred.CredWrite(dict(Type=1, TargetName="Dialog/Deepgram", UserName="Dialog",
                             CredentialBlob=key.strip(), Persist=2), 0)


class Channel:
    def __init__(self, socket, label, events, stop):
        self.socket = socket
        self.label = label
        self.events = events
        self.stop = stop
        self.preroll = deque(maxlen=4)
        self.until = 0
        self.last_sent = time.monotonic()
        self.closing = False
        self.reader = threading.Thread(target=self.receive, daemon=True)

    def receive(self):
        try:
            for raw in self.socket:
                msg = json.loads(raw)
                if msg.get("type") == "Error":
                    break
                if msg.get("type") != "Results":
                    continue
                text = msg["channel"]["alternatives"][0]["transcript"].strip()
                if text or msg["is_final"]:
                    self.events.put(("speech", (self.label, text, msg["is_final"])))
        except Exception:
            pass
        finally:
            if not self.closing and not self.stop.is_set():
                self.stop.set()
                self.events.put(("error", f"Deepgram · {self.label}: соединение прервано. Возобновите запись."))

    def feed(self, block):
        now = time.monotonic()
        self.preroll.append(block)
        if audioop.rms(block, 2) > 100:
            self.until = now + 1.0
        if now < self.until:
            self.socket.send(b"".join(self.preroll))
            self.preroll.clear()
            self.last_sent = now

    def tick(self):
        now = time.monotonic()
        if self.until and now - self.last_sent > .5:
            # Some WASAPI outputs stop producing frames at the end of playback.
            if now < self.until + .6:
                self.socket.send(bytes(24000))
                self.last_sent = now
            self.until = 0
        if now - self.last_sent > 3:
            self.socket.send('{"type":"KeepAlive"}')
            self.last_sent = now


@contextmanager
def open_channel(label, events, stop):
    try:
        key = win32cred.CredRead("Dialog/Deepgram", 1)["CredentialBlob"].decode("utf-16-le")
    except win32cred.error:
        raise ValueError("Сохраните ключ Deepgram перед записью.") from None
    with connect(URL, additional_headers={"Authorization": "Token " + key},
                 open_timeout=10, close_timeout=2) as socket:
        channel = Channel(socket, label, events, stop)
        channel.reader.start()
        try:
            yield channel
        finally:
            channel.closing = True
            if channel.reader.is_alive():
                socket.send('{"type":"CloseStream"}')
                channel.reader.join(timeout=4)
