"""Bildschirmfotos des Fensters (Testinstanz mit eigener Konfiguration), z.B. nach UI-Aenderungen.
  .venv\\Scripts\\python.exe tests\\ui_snapshot.py <ausgabeordner> [pdf ...]
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="etikettomat_ui_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

from PIL import ImageGrab  # noqa: E402

from etikettomat import app as appmod  # noqa: E402

out = sys.argv[1]
files = sys.argv[2:]
os.makedirs(out, exist_ok=True)
a = appmod.App(files=[], show=True)
a.worker.start()
for f in files:
    a.add_file(os.path.abspath(f), "manuell")


def pump(sec, until=None):
    end = time.time() + sec
    while time.time() < end:
        try:
            while True:
                a.handle(a.q.get_nowait())
        except Exception:
            pass
        a.root.update()
        time.sleep(0.05)
        if until and until():
            break


def shot(win, name):
    win.update()
    time.sleep(0.4)
    win.update()
    x, y = win.winfo_rootx(), win.winfo_rooty()
    ImageGrab.grab(bbox=(x - 8, y - 32, x + win.winfo_width() + 8, y + win.winfo_height() + 8),
                   all_screens=True).save(os.path.join(out, name))


pump(40, lambda: not a.pending and len(a.items) > 0)
pump(1)
shot(a.root, "fenster.png")
if a.items:
    a.zoom(a.items[0])
    pump(1)
    tops = [w for w in a.root.winfo_children() if w.winfo_class() == "Toplevel"]
    if tops:
        shot(tops[-1], "lupe.png")
print("ok", len(a.items))
a.root.destroy()
