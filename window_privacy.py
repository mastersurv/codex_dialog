"""Windows presentation controls for Tk top-level windows."""
import ctypes
import threading
from ctypes import wintypes

user = ctypes.WinDLL("user32", use_last_error=True)
user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user.GetAncestor.restype = wintypes.HWND
user.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
user.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
EXCLUDE = 0x11


def exclude(widget_id):
    hwnd = user.GetAncestor(widget_id, 2)  # GA_ROOT selects the native Tk wrapper.
    mode = wintypes.DWORD()
    return bool(hwnd and user.SetWindowDisplayAffinity(hwnd, EXCLUDE)
                and user.GetWindowDisplayAffinity(hwnd, ctypes.byref(mode))
                and mode.value == EXCLUDE)


class Presentation:
    def __init__(self, root, events, label):
        self.root = root
        self.events = events
        self.label = label
        self.closed = threading.Event()
        root.attributes("-toolwindow", True)
        root.bind_all("<Map>", self.on_map, add="+")
        self.refresh()
        threading.Thread(target=self.hotkey, daemon=True).start()

    def on_map(self, event):
        # Includes Tk's native popdown windows for device/model choices.
        name = str(event.widget)
        if self.root.tk.call("winfo", "toplevel", name) != name:
            return
        if name == ".":
            self.refresh()
        else:
            exclude(int(self.root.tk.call("winfo", "id", name), 0))

    def refresh(self):
        if exclude(self.root.winfo_id()):
            self.label.config(text="Windows · исключено из захвата")
        else:
            self.label.config(text="Внимание: окно может попасть в захват", foreground="#b3261e")

    def hotkey(self):
        # Register on a dedicated thread so Tk cannot consume WM_HOTKEY.
        shortcuts = {1: (0x4003, ord("D"), "shortcut", "toggle_window"),
                     2: (0x4000, 0x77, "f8_status", "global_hint")}
        registered = set()
        try:
            msg = wintypes.MSG()
            ticks = 0
            while not self.closed.is_set():
                if ticks % 60 == 0:
                    for ident, (mods, key, status, action) in shortcuts.items():
                        if ident not in registered:
                            if user.RegisterHotKey(None, ident, mods, key):
                                registered.add(ident)
                            self.events.put((status, ident in registered))
                while user.PeekMessageW(ctypes.byref(msg), None, 0x312, 0x312, 1):
                    if msg.wParam in registered:
                        self.events.put((shortcuts[msg.wParam][3], None))
                ticks += 1
                self.closed.wait(.04)
        finally:
            for ident in registered:
                user.UnregisterHotKey(None, ident)

    def toggle(self):
        if self.root.state() != "normal":
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        else:
            self.root.withdraw()
