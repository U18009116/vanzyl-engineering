"""Find, read and dismiss modal dialogs that Inventor opens (they block COM calls).

Usage from the command line:  py dialogs.py            -> list dialogs
                               py dialogs.py click "OK"  -> press that button in every dialog
"""
import sys

import win32con
import win32gui
import win32process

MAIN_CLASS = "AfxMDIFrame140u"


def inventor_pids():
    import subprocess
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Inventor.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, encoding="oem", errors="replace",
                         creationflags=0x08000000).stdout  # CREATE_NO_WINDOW
    pids = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[1].isdigit():
            pids.append(int(parts[1]))
    return pids


def list_dialogs(pid=None):
    """Visible top-level windows of Inventor other than the main frame, with their child texts and buttons."""
    pids = [pid] if pid else inventor_pids()
    found = []

    def cb(h, _):
        _, p = win32process.GetWindowThreadProcessId(h)
        if p not in pids or not win32gui.IsWindowVisible(h):
            return True
        cls = win32gui.GetClassName(h)
        title = win32gui.GetWindowText(h)
        if cls == MAIN_CLASS or not title:
            return True
        texts, buttons = [], {}

        def ccb(c, _):
            t = win32gui.GetWindowText(c)
            if not t:
                return True
            ccls = win32gui.GetClassName(c)
            if "Button" in ccls or ".b." in ccls:
                buttons[t] = c
            else:
                texts.append(t)
            return True

        win32gui.EnumChildWindows(h, ccb, None)
        found.append({"hwnd": h, "title": title, "class": cls, "texts": texts, "buttons": buttons})
        return True

    win32gui.EnumWindows(cb, None)
    return found


def press(dialog, button):
    """Press a button by caption (case-insensitive, '&' ignored). Falls back to WM_CLOSE.
    WinForms dialogs ignore BM_CLICK, so for those OK/Cancel/Close is done with WM_CLOSE."""
    if dialog["class"].startswith("WindowsForms") and button.lower() in ("ok", "cancel", "close"):
        win32gui.PostMessage(dialog["hwnd"], win32con.WM_CLOSE, 0, 0)
        return True
    for cap, h in dialog["buttons"].items():
        if cap.replace("&", "").lower() == button.lower():
            win32gui.PostMessage(h, win32con.BM_CLICK, 0, 0)
            return True
    win32gui.PostMessage(dialog["hwnd"], win32con.WM_CLOSE, 0, 0)
    return False


if __name__ == "__main__":
    ds = list_dialogs()
    for d in ds:
        print(d["hwnd"], repr(d["title"]), list(d["buttons"]), [t[:300] for t in d["texts"]])
    if len(sys.argv) > 2 and sys.argv[1] == "click":
        for d in ds:
            print("pressed" if press(d, sys.argv[2]) else "closed", d["title"])
