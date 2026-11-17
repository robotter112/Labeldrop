"""Bildschirmfotos der Web-Oberflaeche (Testinstanz mit eigener Konfiguration, druckt nichts).
  .venv\\Scripts\\python.exe tests\\webui_snapshot.py <ausgabeordner> [pdf ...]
"""
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
tmp = tempfile.mkdtemp(prefix="etikettomat_web_")
os.environ["APPDATA"] = tmp
os.environ["LOCALAPPDATA"] = tmp

import win32gui  # noqa: E402
import win32process  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from etikettomat import service, webui  # noqa: E402

service.printer.print_images = lambda *a, **k: {"cut_applied": True}   # sicher: kein echter Druck
out = sys.argv[1]
files = [os.path.abspath(f) for f in sys.argv[2:]]
os.makedirs(out, exist_ok=True)
ui = webui.WebUI(files=files, show=True)


def hwnd():
    res = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) == "Etikettomat":
            if win32process.GetWindowThreadProcessId(h)[1] == os.getpid():
                res.append(h)
    win32gui.EnumWindows(cb, None)
    return res[0] if res else None


def shot(name, wait=1.2):
    time.sleep(wait)
    h = hwnd()
    if h:
        ImageGrab.grab(bbox=win32gui.GetWindowRect(h), all_screens=True).save(os.path.join(out, name))
        print("Bild:", name)


def js(code):
    return ui.window.evaluate_js(code)


def click(sel, wait=1.0):
    time.sleep(wait)
    return js(f"(function(){{var e=document.querySelector({sel!r}); if(e){{e.click(); return true}} return false}})()")


def scenario():
    end = time.time() + 60
    while time.time() < end and not (ui.ready and ui.service.pending == 0 and len(ui.service.items) >= len(files)):
        time.sleep(0.3)
    time.sleep(2.5)
    try:
        shot("1_liste_dunkel.png")
        click(".thumb [data-act=zoom]")
        shot("2_lupe.png", 2.0)
        click("[data-act=modal-close]")
        js("window.etk.openSettings()")
        shot("3_einstellungen.png", 2.0)
        click("[data-act=back]")
        print("Thema umgeschaltet:", click("[data-act=theme]", 1.5))
        shot("4_liste_hell.png", 2.0)
        print("Drucken geklickt:", click("[data-act=print]", 0.5))
        shot("5_rollenwechsel.png", 2.5)
        print("Rolle ok geklickt:", click("[data-act=swap-ok]", 0.5))
        shot("6_nach_druck.png", 2.5)
        print("JS-Fehler-Check:", js("document.querySelectorAll('.card').length"), "Karten")
    finally:
        ui.quit()


orig = ui.started


def started():
    orig()
    threading.Thread(target=scenario, daemon=True).start()


ui.started = started
ui.run()
print("fertig")
