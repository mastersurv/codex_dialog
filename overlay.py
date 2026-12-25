"""Compact view sharing the main window's recording and answer controls."""
import tkinter as tk
import sys

BG = "#101c2e"
PANEL = "#20334b"
LIGHT = "#eef6ff"
MUTED = "#afc3d9"
ACCENT = "#78e4cd"


class Overlay:
    def __init__(self, app, body):
        self.app = app
        self.root = app.root
        self.body = body
        self.size = "440x390-22+45"
        self.full_size = "840x710+30+35"
        self.compact = False
        self.active = None
        self.f8 = False
        self.panel = tk.Frame(self.root, bg=BG, padx=12, pady=10)
        self.root.attributes("-topmost", True)
        self.root.title("Диалог · Codex Live")
        header = tk.Frame(self.panel, bg=BG)
        header.pack(fill="x")
        self.record = self.button(header, "▶ Старт", app.toggle.invoke)
        self.record.pack(side="left")
        self.info = tk.Label(header, bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.info.pack(side="left", padx=8)
        self.button(header, "Настройки", self.switch).pack(side="right")
        tabs = tk.Frame(self.panel, bg=BG)
        tabs.pack(fill="x", pady=(10, 6))
        self.tabs = {}
        self.sources = [app.tx, app.out, app.hints]
        for pos, title in enumerate(["Разговор", "Ответ", "Авто"]):
            tab = self.button(tabs, title, lambda i=pos: self.show(i))
            tab.pack(side="left", expand=True, fill="x", padx=1)
            self.tabs[pos] = tab
        footer = tk.Frame(self.panel, bg=BG)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        self.hint = self.button(footer, "Подсказать · F8", app.manual_hint)
        self.hint.pack(side="left")
        self.button(footer, "Снимок", app.answer).pack(side="left", padx=6)
        self.cancel = self.button(footer, "Отмена", app.cancel_answer)
        self.cancel.pack(side="right")
        self.status = tk.Label(self.panel, bg=BG, fg=MUTED, anchor="w",
                               font=("Segoe UI", 9), justify="left", wraplength=390)
        self.status.pack(side="bottom", fill="x")
        self.text = tk.Text(self.panel, bg=BG, fg=LIGHT, relief="flat", highlightthickness=0,
                            wrap="word", font=("Segoe UI", 11), spacing3=5, padx=3, pady=6,
                            width=1, height=1, state="disabled", selectbackground="#385776")
        self.text.tag_configure("previous", foreground=MUTED)
        self.text.pack(fill="both", expand=True)
        self.button(body, "Свернуть в панель", self.switch).grid(row=12, column=0, sticky="w")
        tk.Label(body, text="Непрозрачность панели, %").grid(row=12, column=1, sticky="e")
        self.opacity = tk.Scale(body, from_=60, to=100, orient="horizontal", length=145)
        self.opacity.set(89)
        self.opacity.grid(row=12, column=2)
        self.switch()

    @staticmethod
    def button(parent, title, command):
        return tk.Button(parent, text=title, command=command, bg=PANEL, fg=LIGHT,
                         activebackground="#344e6a", activeforeground=LIGHT, relief="flat",
                         bd=0, font=("Segoe UI", 10), padx=9, pady=4, cursor="hand2")

    def switch(self):
        if self.compact:
            self.size = self.root.geometry()
            self.panel.pack_forget()
            self.root.attributes("-alpha", 1.0)
            self.root.geometry(self.full_size)
            self.body.pack(fill="both", expand=True)
        else:
            if self.body.winfo_ismapped():
                self.full_size = self.root.geometry()
            self.body.pack_forget()
            self.root.geometry(self.size)
            self.root.attributes("-alpha", self.opacity.get() / 100)
            self.panel.pack(fill="both", expand=True)
        self.compact = not self.compact
        self.app.presentation.refresh()
        self.show(self.active if self.active is not None else 0)

    def show(self, index):
        self.active = index
        self.text.config(spacing3=2 if index == 2 else 5)
        for i, tab in self.tabs.items():
            tab.config(bg=ACCENT if i == index else PANEL, fg=BG if i == index else MUTED)
        self.render(reset=True)

    def render(self, reset=False):
        if not self.compact:
            return
        app = self.app
        self.record.config(text="■ Стоп" if app.workers else "▶ Старт",
                           fg="#ff9999" if app.workers else ACCENT,
                           state=str(app.toggle.cget("state")))
        self.info.config(text="Видно на экране" if sys.platform.startswith("linux") else "Deepgram · RU")
        self.cancel.config(state="normal" if app.manual_token else "disabled")
        self.hint.config(text="Подсказать · F8" if self.f8 else "Подсказать")
        status = [app.status, app.connection, app.hint_status][self.active].cget("text")
        if not self.f8:
            status = "F8 занята · " + status
        if app.privacy_label.cget("text").startswith("Внимание"):
            status = app.privacy_label.cget("text")
        self.status.config(text=status)
        value = self.sources[self.active].get("1.0", "end-1c")
        if not reset and value == self.text.get("1.0", "end-1c"):
            return
        old, bottom = self.text.yview()
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", value)
        if self.active == 2 and "\n" in value:
            self.text.tag_add("previous", "1.0", "end-1c linestart")
        self.text.config(state="disabled")
        if self.active != 1 and (reset or bottom >= .98):
            self.text.see("end")
        else:
            self.text.yview_moveto(0 if reset else old)
