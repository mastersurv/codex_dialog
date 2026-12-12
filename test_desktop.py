"""Offline tests. Run with python -m unittest in a desktop session or under Xvfb."""
import queue
import socket
import threading
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import assistant
import linux_backend as linux


class DesktopTests(unittest.TestCase):
    def test_sources(self):
        with patch.object(linux, "pactl", side_effect=[
                "1 mic module\n2 speakers.monitor module", "mic", "speakers"]):
            microphones, outputs, mic, out = linux.audio_devices()
        self.assertEqual(list(microphones), [mic])
        self.assertEqual(list(outputs), [out])
        self.assertEqual(out, "speakers.monitor")

    def test_separate_audio(self):
        stop = threading.Event()
        received = {}
        processes = []

        @contextmanager
        def channel(label, events, stopping):
            def feed(block):
                received[label] = block
                if len(received) == 2:
                    stopping.set()
            yield MagicMock(feed=feed)

        def recorder(args, **kwargs):
            reader, writer = socket.socketpair()
            self.addCleanup(reader.close)
            self.addCleanup(writer.close)
            proc = MagicMock()
            proc.stdout = reader.makefile("rb", buffering=0)
            proc.poll.return_value = None
            processes.append(proc)
            writer.sendall((b"a" if "--device=mic" in args else b"b") * 3200)
            return proc

        timer = threading.Timer(3, stop.set)
        timer.start()
        try:
            with patch.object(linux, "open_channel", channel), patch.object(
                    linux.subprocess, "Popen", recorder):
                linux.capture_session([({"index": "mic"}, "me"),
                                       ({"index": "out.monitor"}, "other")], stop, queue.Queue())
        finally:
            timer.cancel()
        self.assertEqual(received, {"me": b"a" * 3200, "other": b"b" * 3200})
        for proc in processes:
            proc.terminate.assert_called_once()
            self.assertTrue(proc.stdout.closed)

    def test_ui(self):
        root = assistant.tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with patch.object(assistant, "CodexSession"), patch.object(assistant, "Presentation"), \
                patch.object(assistant, "audio_devices", return_value=({}, {}, None, None)), \
                patch.object(assistant, "windows", return_value={"Test": "test"}), \
                patch.object(assistant, "capture_window", return_value=None):
            app = assistant.App(root)
            app.win.set("Test")
            app.answer()
            app.server.submit.assert_not_called()
            for name in ("me", "other"):
                app.events.put(("speech", (name, "sample", True)))
            app.poll()
            self.assertEqual(app.transcript().count("sample"), 2)
            app.manual_hint()
            app.server.submit.assert_called_once()
