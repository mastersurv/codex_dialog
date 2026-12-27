"""Offline tests. Run with python -m unittest in a desktop session or under Xvfb."""
import queue
import json
import tempfile
from pathlib import Path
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

    def test_profile(self):
        root = assistant.tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with tempfile.TemporaryDirectory() as folder, patch.object(
                assistant, "PROFILE_PATH", Path(folder) / "profile.txt"), patch.object(
                assistant, "MODEL_SETTINGS", Path(folder) / "models.json"), patch.object(
                assistant, "CodexSession"), patch.object(assistant, "Presentation"), patch.object(
                assistant, "audio_devices", return_value=({}, {}, None, None)), patch.object(
                assistant, "windows", return_value={"Test": "test"}), patch.object(
                assistant, "capture_window", return_value=object()):
            app = assistant.App(root)
            app.overlay.switch()
            app.profile_button.invoke()
            panel = app.overlay.body.place_slaves()[0]
            buttons = {b.cget("text"): b for b in panel.winfo_children()[-1].winfo_children()}
            editor = next(w for w in panel.winfo_children() if isinstance(w, assistant.tk.Frame))
            field = editor.winfo_children()[-1]
            field.insert("1.0", "Черновик")
            upload = buttons["Загрузить резюме"]
            with patch.object(assistant.filedialog, "askopenfilename", return_value="cv.pdf"), \
                    patch.object(assistant, "read_resume", return_value="Полное резюме"), \
                    patch.object(assistant, "analyze_resume", return_value="Разработчик") as analyze, \
                    patch.object(assistant.messagebox, "askyesno", side_effect=[False, True]):
                for expected in ("Черновик", "Разработчик"):
                    upload.invoke()
                    for _ in range(50):
                        root.after(10)
                        root.update()
                        if not upload.instate(["disabled"]):
                            break
                    self.assertEqual(field.get("1.0", "end-1c"), expected)
                    self.assertEqual(analyze.call_args.args[:2], ("Полное резюме", app.selected["text"]))
                    self.assertFalse(assistant.PROFILE_PATH.exists())
            buttons["Сохранить"].invoke()
            self.assertEqual(assistant.PROFILE_PATH.read_text(encoding="utf-8"), "Разработчик")
            app.question.insert(0, "test")
            app.manual_hint()
            app.win.set("Test")
            app.answer()
            app.cancel_answer()
            app.auto.set(True)
            app.workers.append(True)
            app.rows.append(("other", "question"))
            app.pending.append(((0,), 1))
            app.auto_tick()
            token = app.auto_token
            app.show_reply(token, "Смотрю блокировки.\n\n```sql\nSELECT pid", False)
            self.assertEqual(app.hints.get("1.0", "end-1c"), "Смотрю блокировки.")
            app.show_reply(token, "Смотрю блокировки.\n\n```sql\nSELECT pid\n```", True)
            self.assertEqual(app.hints.get("1.0", "end-1c"), "Смотрю блокировки.")
            for call in app.server.submit.call_args_list:
                self.assertIn(assistant.STYLES["Разговорный"], call.args[0])
            self.assertEqual([call.kwargs["profile"] for call in app.server.submit.call_args_list],
                             ["Разработчик"] * 3)
            app.profile_button.invoke()
            panel = app.overlay.body.place_slaves()[0]
            buttons = {b.cget("text"): b for b in panel.winfo_children()[-1].winfo_children()}
            buttons["Очистить"].invoke()
            buttons["Сохранить"].invoke()
            self.assertFalse(assistant.PROFILE_PATH.exists())
            self.assertEqual(app.profile, "")

    def test_auto_format(self):
        clean = assistant.compact_hint
        self.assertEqual(clean("**Проверю план.**\n\n- Сравню оценки. Ещё текст."),
                         "Проверю план. Сравню оценки. Ещё текст.")
        self.assertEqual(clean("Сначала проверю блокировки. Вот запрос:\nSELECT * FROM locks"),
                         "Сначала проверю блокировки.")
        self.assertEqual(clean("def test():\n    pass"), "")
        self.assertEqual(clean("NO_HINT"), "")
        self.assertEqual(clean("NO_H"), "")
        self.assertLessEqual(len(clean("слово " * 120)), 450)
        four = "Первое. Второе. Третье. Четвёртое."
        self.assertEqual(clean(four + " Пятое."), four)
        three = " ".join(["Слово " * 24 + "раз."] * 3)
        self.assertEqual(clean(three + " Слишком длинное продолжение."), three)
        self.assertEqual(clean("а" * 449 + "."), "а" * 449 + ".")
        self.assertIn(assistant.RULES, assistant.make_prompt("", "SQL", style=assistant.CUSTOM_STYLE,
                                                          custom="Приводи код"))
        self.assertNotIn(assistant.RULES, assistant.make_prompt("", "SQL", manual=True))
        self.assertNotIn(assistant.RULES, assistant.make_prompt("", "SQL", image=object()))

    def test_paste(self):
        root = assistant.tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        for field in (assistant.ttk.Entry(root), assistant.ttk.Entry(root, show="*"),
                      assistant.ScrolledText(root, undo=True)):
            multi = isinstance(field, assistant.tk.Text)
            button = assistant.enable_paste(field, root)
            if multi:
                field.insert("1.0", "aXXXb")
                field.tag_add("sel", "1.1", "1.4")
            else:
                field.insert(0, "aXXXb")
                field.selection_range(1, 4)
            with patch.object(field, "clipboard_get", return_value="Привет\r\nмир"):
                field.event_generate("<<Paste>>")
            value = field.get("1.0", "end-1c") if multi else field.get()
            self.assertEqual(value, "aПривет\nмирb" if multi else "aПривет мирb")
            with patch.object(field, "clipboard_get", return_value=""):
                button.invoke()
            self.assertEqual(field.get("1.0", "end-1c") if multi else field.get(), value)

    def test_custom_style(self):
        root = assistant.tk.Tk()
        self.addCleanup(root.destroy)
        self.addCleanup(root.update_idletasks)
        root.withdraw()
        with tempfile.TemporaryDirectory() as folder, patch.object(
                assistant, "MODEL_SETTINGS", Path(folder) / "models.json"), patch.object(
                assistant, "PROFILE_PATH", Path(folder) / "profile.txt"), patch.object(
                assistant, "CodexSession"), patch.object(assistant, "Presentation"), patch.object(
                assistant, "audio_devices", return_value=({}, {}, None, None)), patch.object(
                assistant, "windows", return_value={}):
            app = assistant.App(root)
            self.addCleanup(lambda: root.after_cancel(app.poll_timer))
            app.overlay.switch()
            app.style.set(assistant.CUSTOM_STYLE)
            app.style.event_generate("<<ComboboxSelected>>")

            def controls():
                panel = app.overlay.body.place_slaves()[0]
                buttons = {b.cget("text"): b for b in panel.winfo_children()[-1].winfo_children()}
                frame = next(w for w in panel.winfo_children() if isinstance(w, assistant.tk.Frame))
                return frame.winfo_children()[-1], buttons

            field, buttons = controls()
            text = "Отвечай кратко.\nДобавь пример."
            with patch.object(field, "clipboard_get", return_value=text):
                buttons["Вставить"].invoke()
            self.assertEqual(field.get("1.0", "end-1c"), text)
            buttons["Сохранить"].invoke()
            self.assertEqual(app.active_prompt(), text)
            self.assertEqual(json.loads(assistant.MODEL_SETTINGS.read_text())["custom_style"], text)
            app.question.insert(0, "Test")
            app.manual_hint()
            self.assertIn(json.dumps(text, ensure_ascii=False), app.server.submit.call_args.args[0])
            app.style.set(assistant.DEFAULT_STYLE)
            app.style.event_generate("<<ComboboxSelected>>")
            app.manual_hint()
            self.assertNotIn("Добавь пример", app.server.submit.call_args.args[0])
            app.prompt_button.invoke()
            field, buttons = controls()
            self.assertEqual(field.get("1.0", "end-1c"), text)
            buttons["Очистить"].invoke()
            buttons["Отмена"].invoke()
            self.assertEqual(app.selected["custom_style"], text)
            app.style.set(assistant.CUSTOM_STYLE)
            app.style.event_generate("<<ComboboxSelected>>")
            app.prompt_button.invoke()
            field, buttons = controls()
            buttons["Очистить"].invoke()
            buttons["Сохранить"].invoke()
            self.assertEqual(app.style.get(), assistant.DEFAULT_STYLE)
            self.assertEqual(app.selected["custom_style"], "")

    def test_reasoning(self):
        root = assistant.tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        with tempfile.TemporaryDirectory() as folder, patch.object(
                assistant, "MODEL_SETTINGS", Path(folder) / "models.json"), patch.object(
                assistant, "CodexSession"), patch.object(assistant, "Presentation"), patch.object(
                assistant, "audio_devices", return_value=({}, {}, None, None)), patch.object(
                assistant, "windows", return_value={}):
            app = assistant.App(root)
            self.assertEqual(app.style.get(), "Разговорный")
            app.style.set("Деловой")
            app.style.event_generate("<<ComboboxSelected>>")
            self.assertEqual(json.loads(assistant.MODEL_SETTINGS.read_text())["style"], "Деловой")
            catalog = {name: dict(displayName=name, defaultReasoningEffort=levels[0],
                       supportedReasoningEfforts=[dict(reasoningEffort=l) for l in levels])
                       for name, levels in [("A", ["low", "medium"]), ("B", ["low", "high"])]}
            app.populate_models(catalog)
            app.effort.current(1)
            app.effort.event_generate("<<ComboboxSelected>>")
            app.question.insert(0, "Test")
            app.manual_hint()
            self.assertIn(assistant.STYLES["Деловой"], app.server.submit.call_args.args[0])
            self.assertEqual(app.server.submit.call_args.kwargs["effort"], "medium")
            self.assertIn("medium", assistant.MODEL_SETTINGS.read_text())
            app.pickers["text"].current(1)
            app.pickers["text"].event_generate("<<ComboboxSelected>>")
            self.assertEqual(app.effort.get(), "low")
            self.assertEqual(tuple(app.effort["values"]), ("low", "high"))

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
