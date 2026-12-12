"""Use the Ubuntu system Python for GIO without mixing apt and venv packages."""
import subprocess
import sys
from pathlib import Path


def portal():
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    service = "org.freedesktop.portal.Desktop"
    loop = GLib.MainLoop()
    result = []

    def response(connection, sender, path, interface, signal, params, user_data=None):
        if path != request:
            return
        code, fields = params.unpack()
        if code == 0:
            print(Gio.File.new_for_uri(fields["uri"]).get_path(), flush=True)
        result.append(code)
        loop.quit()

    bus.signal_subscribe(service, "org.freedesktop.portal.Request", "Response",
                         None, None, Gio.DBusSignalFlags.NONE, response, None)
    options = {"interactive": GLib.Variant("b", True)}
    request, = bus.call_sync(service, "/org/freedesktop/portal/desktop",
                             "org.freedesktop.portal.Screenshot", "Screenshot",
                             GLib.Variant("(sa{sv})", ("", options)), None,
                             Gio.DBusCallFlags.NONE, 10000, None).unpack()
    GLib.timeout_add_seconds(120, loop.quit)
    loop.run()
    return 0 if result and result[0] in (0, 1) else 1


def select_screenshot(root):
    import tkinter as tk
    from PIL import Image, ImageTk

    proc = subprocess.Popen(["/usr/bin/python3", __file__], stdout=subprocess.PIPE, text=True)
    done = tk.BooleanVar()

    def poll():
        if proc.poll() is None:
            root.after(80, poll)
        else:
            done.set(True)

    root.after(80, poll)
    root.wait_variable(done)
    output, _ = proc.communicate()
    if proc.returncode:
        raise RuntimeError("Портал снимков недоступен. Выберите «Открыть файл снимка» в настройках.")
    if not output.strip():
        return None
    path = Path(output.rstrip("\n"))
    with Image.open(path) as image:
        image.thumbnail((2560, 1600))
        frame = image.convert('RGB')
        image.thumbnail((700, 420))
        preview = ImageTk.PhotoImage(image)
    dialog = tk.Toplevel()
    dialog.title("Отправить этот снимок в Codex?")
    dialog.attributes("-topmost", True)
    tk.Label(dialog, image=preview).pack()
    accepted = []

    def accept():
        accepted.append(frame)
        dialog.destroy()

    tk.Button(dialog, text="Отмена", command=dialog.destroy).pack(side="left")
    tk.Button(dialog, text="Отправить в Codex", command=accept).pack(side="right")
    dialog.grab_set()
    dialog.wait_window()
    return accepted[0] if accepted else None


if __name__ == "__main__":
    sys.exit(portal())
