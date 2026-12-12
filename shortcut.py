"""Run from a custom GNOME keyboard shortcut."""
import os
import socket
import sys

if __name__ == "__main__":
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
        action = b"toggle_window" if sys.argv[1:] == ["toggle"] else b"global_hint"
        sock.sendto(action, "\0codex-dialog-" + str(os.getuid()))
